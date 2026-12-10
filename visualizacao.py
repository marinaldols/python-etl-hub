"""Visualização HTML em tema escuro, relatórios analíticos e gráficos.

Autor:
    Marinaldo Laranjeira de Souza (https://github.com/marinaldols)
"""

from __future__ import annotations

import html
import logging
from pathlib import Path
import tempfile
import webbrowser

import pandas as pd

from transformacoes import formatar_moeda

logger = logging.getLogger("etl_central")


def gerar_html_tabela(
    df: pd.DataFrame,
    titulo: str,
    colunas_moeda: tuple[str, ...] = (),
    limite_linhas: int = 100,
) -> str:
    """Gera o documento HTML formatado em tema escuro para uma amostra do DataFrame."""
    amostra = df.head(limite_linhas).copy()

    for col in amostra.columns:
        if pd.api.types.is_datetime64_any_dtype(amostra[col]):
            amostra[col] = amostra[col].dt.strftime("%d/%m/%Y").fillna("Desconhecido")

    for col in colunas_moeda:
        if col in amostra.columns:
            amostra[col] = amostra[col].map(formatar_moeda)

    titulo_seguro = html.escape(titulo)
    tabela_html = amostra.to_html(index=False, classes="tabela-escura")
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>{titulo_seguro}</title><style>
    body {{ background:#121212; color:#f1f1f1; font-family:Segoe UI,sans-serif; padding:20px; }}
    h2 {{ color:#4db8ff; margin-bottom:12px; }}
    table.tabela-escura {{ border-collapse:collapse; width:100%; font-size:14px; }}
    th, td {{ border:1px solid #333; padding:8px 10px; text-align:left; }}
    th {{ background:#222; color:#4db8ff; position:sticky; top:0; }}
    tr:nth-child(even) {{ background:#1a1a1a; }}
    tr:hover {{ background:#2b2b2b; }}
</style></head><body><h2>{titulo_seguro} (Amostra: {len(amostra)} de {len(df)} linhas)</h2>{tabela_html}</body></html>"""


def exibir_html(
    df: pd.DataFrame,
    titulo: str,
    colunas_moeda: tuple[str, ...] = (),
    limite_linhas: int = 100,
) -> None:
    """Renderiza amostra formatada do DataFrame em tema escuro no navegador."""
    try:
        pagina = gerar_html_tabela(df, titulo, colunas_moeda, limite_linhas)
        caminho_temp = Path(tempfile.gettempdir()) / "etl_preview.html"
        caminho_temp.write_text(pagina, encoding="utf-8")
        webbrowser.open_new_tab(caminho_temp.as_uri())
        print("\n[Visualização] Tabela aberta no navegador (Tema Escuro).")
    except Exception as erro:
        logger.error("Erro ao gerar visualização HTML: %s", erro)


def exibir_resumo_tecnico(df: pd.DataFrame) -> None:
    """Exibe dimensões, consumo de memória e tipos de dados no terminal."""
    mem_kb = df.memory_usage(deep=True).sum() / 1024
    print(
        f"\nLinhas: {df.shape[0]} | Colunas: {df.shape[1]} | Memória: {mem_kb:.2f} KB\n"
    )
    df.info()


def relatorio_financeiro_locacao(df: pd.DataFrame) -> None:
    """Exibe indicadores consolidados de adimplência e inadimplência das locações."""
    print("\n--- VISÃO FINANCEIRA DE LOCAÇÕES ---")
    if not {"status_pagamento", "valor_aluguel"}.issubset(df.columns):
        print("[!] Colunas necessárias ausentes.")
        return

    valido = df.dropna(subset=["valor_aluguel"])
    valido = valido[valido["status_pagamento"] != "N/A"]
    total_apts = len(valido)
    total_valor = valido["valor_aluguel"].sum()

    for status in ("Em dia", "Atrasado"):
        sub = valido[valido["status_pagamento"] == status]
        qtd = len(sub)
        soma = sub["valor_aluguel"].sum()
        media = sub["valor_aluguel"].mean() if qtd else 0.0
        pct_qtd = (qtd / total_apts * 100) if total_apts else 0.0
        pct_val = (soma / total_valor * 100) if total_valor else 0.0
        print(f"\n** Pagamentos {status} **")
        print(f"Apartamentos: {qtd} ({pct_qtd:.2f}%)")
        print(
            f"Soma: {formatar_moeda(soma)} | Média: {formatar_moeda(media)} ({pct_val:.2f}% do total)"
        )


def calcular_ranking_clientes(df: pd.DataFrame) -> pd.DataFrame:
    """Calcula ranking de quantidade de compras, participação percentual e gasto total."""
    stats = (
        df.groupby("Cliente", observed=True, as_index=False)
        .agg(
            Qtd_Compras=("Valor da compra", "count"),
            Gasto_Total=("Valor da compra", "sum"),
        )
        .sort_values("Qtd_Compras", ascending=False)
        .reset_index(drop=True)
    )
    total = stats["Qtd_Compras"].sum()
    stats["%"] = (
        (stats["Qtd_Compras"] / total * 100).map(lambda x: f"{x:.2f}%")
        if total
        else "0.00%"
    )
    stats["Gasto_Total"] = stats["Gasto_Total"].map(formatar_moeda)
    return stats


def ranking_clientes_vendas(df: pd.DataFrame) -> None:
    """Imprime no terminal o ranking estatístico de compras por cliente."""
    print("\n--- RANKING ESTATÍSTICO POR CLIENTE ---")
    if not {"Cliente", "Valor da compra"}.issubset(df.columns):
        print("[!] Colunas essenciais ausentes.")
        return

    stats = calcular_ranking_clientes(df)
    print(stats.to_string(index=False))


def grafico_evolucao_vendas(df: pd.DataFrame) -> None:
    """Plota a evolução temporal do volume financeiro de vendas usando Seaborn/Matplotlib."""
    if not {"Data de Venda", "Valor da compra"}.issubset(df.columns):
        print("[!] Colunas necessárias não encontradas para o gráfico.")
        return
    try:
        import matplotlib.pyplot as plt
        import matplotlib.ticker as mticker
        import seaborn as sns
    except ImportError:
        print("[!] Instale 'matplotlib' e 'seaborn' para visualizar gráficos.")
        return

    agrupado = df.groupby("Data de Venda", as_index=False)["Valor da compra"].sum()
    plt.figure(figsize=(12, 6))
    sns.lineplot(
        data=agrupado,
        x="Data de Venda",
        y="Valor da compra",
        marker="o",
        color="#4db8ff",
    )
    plt.title("Evolução de Vendas ao Longo do Tempo")
    plt.gca().yaxis.set_major_formatter(
        mticker.FuncFormatter(lambda x, _: formatar_moeda(x))
    )
    plt.xticks(rotation=45)
    plt.tight_layout()
    plt.show()
