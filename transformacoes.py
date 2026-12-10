"""Utilitários de limpeza, otimização de memória e transformações por domínio.

Domínios atendidos:
    - Cursos cadastrados
    - Hospedagem
    - Locação de imóveis
    - Vendas de clientes

Autor:
    Marinaldo Laranjeira de Souza (https://github.com/marinaldols)
"""

from __future__ import annotations

import re
from typing import Any
import unicodedata

import numpy as np
import pandas as pd

_NUMERAIS_PT: dict[str, int] = {
    "zero": 0,
    "um": 1,
    "uma": 1,
    "dois": 2,
    "duas": 2,
    "tres": 3,
    "quatro": 4,
    "cinco": 5,
    "seis": 6,
    "sete": 7,
    "oito": 8,
    "nove": 9,
    "dez": 10,
    "onze": 11,
    "doze": 12,
    "treze": 13,
    "quatorze": 14,
    "catorze": 14,
    "quinze": 15,
    "dezesseis": 16,
    "dezessete": 17,
    "dezoito": 18,
    "dezenove": 19,
    "vinte": 20,
    "trinta": 30,
    "quarenta": 40,
    "cinquenta": 50,
    "sessenta": 60,
    "setenta": 70,
    "oitenta": 80,
    "noventa": 90,
    "cem": 100,
    "cento": 100,
    "duzentos": 200,
    "trezentos": 300,
    "quatrocentos": 400,
    "quinhentos": 500,
    "seiscentos": 600,
    "setecentos": 700,
    "oitocentos": 800,
    "novecentos": 900,
    "mil": 1000,
}


# =====================================================================
# UTILITÁRIOS DE LIMPEZA, FORMATAÇÃO E OTIMIZAÇÃO DE MEMÓRIA
# =====================================================================
def formatar_moeda(valor: Any) -> str:
    """Formata número para o padrão monetário brasileiro (R$)."""
    if pd.isna(valor):
        return "Desconhecido"
    try:
        return (
            f"R$ {float(valor):,.2f}".replace(",", "X")
            .replace(".", ",")
            .replace("X", ".")
        )
    except (ValueError, TypeError):
        return "Desconhecido"


def extrair_numero_seguro(valor: Any) -> float:
    """Extrai float de strings sujas, tratando separadores BR e US.

    Exemplos:
        ``"R$ 1.250,50"`` -> ``1250.5``
        ``"$1,200"`` -> ``1200.0``
        ``"45,90"`` -> ``45.9``
    """
    if pd.isna(valor):
        return np.nan

    texto = re.sub(r"[^\d.,]", "", str(valor))
    if not texto:
        return np.nan

    if "," in texto and "." in texto:
        if texto.rfind(",") > texto.rfind("."):
            texto = texto.replace(".", "").replace(",", ".")
        else:
            texto = texto.replace(",", "")
    elif "," in texto:
        if re.fullmatch(r"\d{1,3}(,\d{3})+", texto):
            texto = texto.replace(",", "")
        else:
            texto = texto.replace(",", ".")

    try:
        return float(texto)
    except ValueError:
        return np.nan


def texto_extenso_para_numero(texto: Any) -> float:
    """Converte numerais por extenso em português para float."""
    if pd.isna(texto):
        return np.nan

    normalizado = unicodedata.normalize("NFKD", str(texto).lower())
    sem_acento = normalizado.encode("ascii", "ignore").decode("utf-8")
    palavras = re.findall(r"[a-z]+", sem_acento)

    total, atual = 0, 0
    encontrou = False
    for palavra in palavras:
        if palavra in _NUMERAIS_PT:
            encontrou = True
            valor = _NUMERAIS_PT[palavra]
            if valor == 1000:
                total += (atual or 1) * 1000
                atual = 0
            else:
                atual += valor

    if not encontrou:
        return np.nan
    return float(total + atual)


def _converter_valor_aluguel(valor: Any) -> float:
    """Tenta extrair número diretamente; faz fallback para texto por extenso."""
    numero = extrair_numero_seguro(valor)
    if pd.notna(numero):
        return numero
    return texto_extenso_para_numero(valor)


def _colunas_texto(df: pd.DataFrame) -> list[str]:
    """Retorna colunas textuais compatíveis com Pandas 2.x (object) e 3.x (string/str)."""
    return [
        col
        for col in df.columns
        if pd.api.types.is_string_dtype(df[col]) or df[col].dtype == "object"
    ]


def otimizar_memoria(df: pd.DataFrame) -> pd.DataFrame:
    """Remove duplicatas, aplica downcast numérico e converte colunas de baixa cardinalidade."""
    df_otim = df.drop_duplicates().reset_index(drop=True)

    for col in _colunas_texto(df_otim):
        if (
            len(df_otim) > 0
            and (df_otim[col].nunique(dropna=False) / len(df_otim)) < 0.5
        ):
            df_otim[col] = df_otim[col].astype("category")

    for col in df_otim.select_dtypes(include=["int64"]).columns:
        df_otim[col] = pd.to_numeric(df_otim[col], downcast="integer")

    for col in df_otim.select_dtypes(include=["float64"]).columns:
        df_otim[col] = pd.to_numeric(df_otim[col], downcast="float")

    return df_otim


# =====================================================================
# TRANSFORMAÇÕES POR DOMÍNIO
# =====================================================================
def tratar_cursos(df: pd.DataFrame) -> pd.DataFrame:
    """Limpa e padroniza o dataset de cursos cadastrados."""
    df_t = df.rename(
        columns={
            "tags": "tag",
            "instrutor.nome": "nome_instrutor",
            "instrutor.email": "email_instrutor",
            "instrutor.telefone": "telefone_instrutor",
        }
    )

    if "preco" in df_t.columns:
        df_t["preco"] = pd.to_numeric(df_t["preco"], errors="coerce")
    if "concluintes" in df_t.columns:
        df_t["concluintes"] = pd.to_numeric(
            df_t["concluintes"], errors="coerce", downcast="integer"
        )

    for col in ("data_inicio", "data_conclusao"):
        if col in df_t.columns:
            df_t[col] = pd.to_datetime(df_t[col], errors="coerce")

    for col in _colunas_texto(df_t):
        df_t[col] = df_t[col].fillna("Desconhecido")

    df_t.columns = [str(c).strip().lower().replace(" ", "_") for c in df_t.columns]
    return otimizar_memoria(df_t)


def tratar_hospedagem(df: pd.DataFrame) -> pd.DataFrame:
    """Limpa valores monetários, listas de comodidades e descrições de hospedagem."""
    df_t = df.copy()
    float_cols = {"avaliacao_geral", "taxa_deposito", "taxa_limpeza", "preco"}
    string_cols = {
        "experiencia_local",
        "descricao_local",
        "descricao_vizinhanca",
        "modelo_cama",
        "comodidades",
    }

    for col in df_t.columns:
        if col in float_cols:
            df_t[col] = df_t[col].map(extrair_numero_seguro)
        elif col in string_cols:
            df_t[col] = (
                df_t[col]
                .map(
                    lambda x: ", ".join(map(str, x)) if isinstance(x, list) else str(x)
                )
                .str.lower()
                .str.replace(r"[^\w\s',\-\.]", "", regex=True)
                .str.strip()
                .astype("string")
            )

    df_t.columns = [str(c).strip().lower().replace(" ", "_") for c in df_t.columns]
    return otimizar_memoria(df_t)


def tratar_locacao(df: pd.DataFrame) -> pd.DataFrame:
    """Normaliza datas, valores de aluguel (inclusive por extenso) e status de pagamento."""
    df_t = df.copy()
    col_pag = next(
        (c for c in df_t.columns if re.search(r"datas_de_pagamento", c, re.IGNORECASE)),
        None,
    )
    col_venc = next(
        (c for c in df_t.columns if re.search(r"datas_combinadas", c, re.IGNORECASE)),
        None,
    )

    for col in df_t.columns:
        if re.search(r"data|date|dt", col, re.IGNORECASE):
            df_t[col] = pd.to_datetime(df_t[col], errors="coerce", dayfirst=True)
        elif col == "valor_aluguel":
            df_t[col] = df_t[col].map(_converter_valor_aluguel)
        elif pd.api.types.is_string_dtype(df_t[col]) or df_t[col].dtype == "object":
            df_t[col] = (
                df_t[col]
                .astype(str)
                .str.replace(r"[()]", "", regex=True)
                .str.strip()
                .str.title()
            )

    if col_pag and col_venc:
        df_t["status_pagamento"] = "N/A"
        validas = df_t[col_pag].notna() & df_t[col_venc].notna()
        df_t.loc[validas, "status_pagamento"] = np.where(
            df_t.loc[validas, col_pag] <= df_t.loc[validas, col_venc],
            "Em dia",
            "Atrasado",
        )

    return otimizar_memoria(df_t)


def tratar_vendas(df: pd.DataFrame) -> pd.DataFrame:
    """Padroniza datas de venda, valores monetários e nomes de clientes."""
    df_t = df.copy()
    for col in list(df_t.columns):
        if (
            re.search(r"data|date|dt|venda", col, re.IGNORECASE)
            and "Data de Venda" not in df_t.columns
        ):
            df_t[col] = pd.to_datetime(df_t[col], errors="coerce", dayfirst=True)
            df_t = df_t.rename(columns={col: "Data de Venda"})
        elif re.search(r"valor", col, re.IGNORECASE):
            df_t[col] = df_t[col].map(extrair_numero_seguro)
        elif col == "Cliente":
            df_t[col] = (
                df_t[col]
                .astype(str)
                .str.normalize("NFKD")
                .str.encode("ascii", errors="ignore")
                .str.decode("utf-8")
                .str.replace(r"[^a-zA-Z\s]", "", regex=True)
                .str.title()
                .str.strip()
            )
    return otimizar_memoria(df_t)
