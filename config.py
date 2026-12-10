"""Configurações globais, diretórios de trabalho e contrato de pipelines.

Autor:
    Marinaldo Laranjeira de Souza (https://github.com/marinaldols)
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import logging
import os
from pathlib import Path

import pandas as pd

__author__ = "github.com/marinaldols"

USER_AGENT: str = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)


def obter_area_trabalho() -> Path:
    """Resolve o caminho real da Área de Trabalho no Windows com fallback multiplataforma."""
    try:
        import winreg

        chave_path = (
            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
        )
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, chave_path) as chave:
            caminho_bruto, _ = winreg.QueryValueEx(chave, "Desktop")
        return Path(os.path.expandvars(caminho_bruto))
    except Exception:
        return Path.home() / "Desktop"


def obter_diretorio_trabalho() -> Path:
    """Retorna o diretório base de dados/cache (sobrescrevível via ``ETL_HUB_DIR``)."""
    if custom := os.environ.get("ETL_HUB_DIR"):
        return Path(custom).expanduser()
    return obter_area_trabalho() / "Python_df"


DIRETORIO_TRABALHO: Path = obter_diretorio_trabalho()
PASTA_BACKUP: Path = DIRETORIO_TRABALHO / "backups"


def configurar_logging(nivel: int = logging.INFO) -> logging.Logger:
    """Configura o logger padrão da aplicação CLI."""
    logging.basicConfig(
        level=nivel,
        format="[%(levelname)s] %(asctime)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    return logging.getLogger("etl_central")


@dataclass(frozen=True, slots=True)
class PipelineConfig:
    """Metadados e função transformadora de cada pipeline de domínio."""

    chave: str
    titulo: str
    url: str
    transformador: Callable[[pd.DataFrame], pd.DataFrame]
    colunas_moeda: tuple[str, ...] = ()
