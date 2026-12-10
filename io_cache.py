"""Extração HTTP segura, normalização de JSON aninhado, backup rotativo e cache local.

Autor:
    Marinaldo Laranjeira de Souza (https://github.com/marinaldols)
"""

from __future__ import annotations

from datetime import datetime
import json
import logging
from pathlib import Path
import re
import shutil
from typing import Any
from urllib.error import HTTPError, URLError
import urllib.request

import pandas as pd

from config import PASTA_BACKUP, USER_AGENT

logger = logging.getLogger("etl_central")


def fazer_backup(
    arquivo: Path,
    limite: int = 2,
    pasta_backup: Path | None = None,
) -> Path | None:
    """Mantém backup rotativo do arquivo antes de sobrescrevê-lo.

    Args:
        arquivo: Arquivo existente que será copiado para backup.
        limite: Quantidade máxima de cópias mantidas por arquivo.
        pasta_backup: Diretório destino dos backups (padrão: ``PASTA_BACKUP``).

    Returns:
        Caminho do arquivo de backup gerado, ou ``None`` se o arquivo não existir.
    """
    if not arquivo.exists():
        return None

    destino_dir = pasta_backup or PASTA_BACKUP
    destino_dir.mkdir(parents=True, exist_ok=True)
    carimbo = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    destino = destino_dir / f"{arquivo.stem}_{carimbo}{arquivo.suffix}"
    shutil.copy2(arquivo, destino)
    logger.info("Backup gerado: %s", destino.name)

    backups = sorted(destino_dir.glob(f"{arquivo.stem}_*{arquivo.suffix}"))
    if limite > 0:
        for antigo in backups[:-limite]:
            antigo.unlink(missing_ok=True)

    return destino


def baixar_json_seguro(url: str, timeout: int = 15) -> Any | None:
    """Baixa e decodifica JSON remoto com tratamento de falhas de rede."""
    requisicao = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        logger.info("Baixando dados de: %s", url)
        with urllib.request.urlopen(requisicao, timeout=timeout) as resposta:
            return json.loads(resposta.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError, OSError) as erro:
        logger.critical("Falha ao obter dados online: %s", erro)
        return None


def extrair_dataframe_aninhado(json_obj: Any) -> pd.DataFrame:
    """Normaliza JSON aninhado e explode colunas de listas sem gerar produto cartesiano."""
    if isinstance(json_obj, list):
        df = pd.json_normalize(json_obj)
    elif isinstance(json_obj, dict):
        lista_principal = next(
            (
                v
                for v in json_obj.values()
                if isinstance(v, list) and v and isinstance(v[0], dict)
            ),
            None,
        )
        df = pd.json_normalize(
            lista_principal if lista_principal is not None else json_obj
        )
    else:
        raise ValueError("Estrutura JSON não suportada.")

    colunas_lista = [
        col for col in df.columns if df[col].map(lambda x: isinstance(x, list)).any()
    ]
    if colunas_lista:
        try:
            df = df.explode(colunas_lista, ignore_index=True)
        except ValueError:
            for col in colunas_lista:
                df = df.explode(col, ignore_index=True)

    return df


def salvar_cache(df: pd.DataFrame, base_path: Path) -> Path:
    """Salva o DataFrame em Parquet (preferencial) com fallback automático para CSV."""
    base_path.parent.mkdir(parents=True, exist_ok=True)
    caminho_parquet = base_path.with_suffix(".parquet")
    try:
        df.to_parquet(caminho_parquet, index=False)
        return caminho_parquet
    except Exception as erro:
        logger.warning("Motor Parquet indisponível (%s). Salvando em CSV.", erro)
        caminho_csv = base_path.with_suffix(".csv")
        df.to_csv(caminho_csv, index=False, encoding="utf-8")
        return caminho_csv


def carregar_cache(base_path: Path) -> tuple[pd.DataFrame | None, Path | None]:
    """Localiza e carrega cache local (.parquet ou .csv), restaurando datas no CSV."""
    caminho_parquet = base_path.with_suffix(".parquet")
    if caminho_parquet.exists():
        try:
            return pd.read_parquet(caminho_parquet), caminho_parquet
        except Exception as erro:
            logger.warning("Parquet ilegível (%s): %s", caminho_parquet.name, erro)

    caminho_csv = base_path.with_suffix(".csv")
    if caminho_csv.exists():
        try:
            df = pd.read_csv(caminho_csv, encoding="utf-8")
            for col in df.columns:
                if re.search(r"data|date|dt", col, re.IGNORECASE):
                    df[col] = pd.to_datetime(df[col], errors="coerce")
            return df, caminho_csv
        except Exception as erro:
            logger.warning("CSV ilegível (%s): %s", caminho_csv.name, erro)

    return None, None
