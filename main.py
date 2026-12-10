"""Ponto de entrada e orquestração CLI do Python ETL Hub.

Domínios:
    1. Cursos Cadastrados
    2. Hospedagem
    3. Locação de Imóveis
    4. Vendas de Clientes

Autor:
    Marinaldo Laranjeira de Souza (https://github.com/marinaldols)
"""

from __future__ import annotations

import pandas as pd

from config import DIRETORIO_TRABALHO, PipelineConfig, configurar_logging
from io_cache import (
    baixar_json_seguro,
    carregar_cache,
    extrair_dataframe_aninhado,
    fazer_backup,
    salvar_cache,
)
from transformacoes import (
    tratar_cursos,
    tratar_hospedagem,
    tratar_locacao,
    tratar_vendas,
)
from visualizacao import (
    exibir_html,
    exibir_resumo_tecnico,
    grafico_evolucao_vendas,
    ranking_clientes_vendas,
    relatorio_financeiro_locacao,
)

logger = configurar_logging()

PIPELINES: dict[str, PipelineConfig] = {
    "1": PipelineConfig(
        chave="cursos",
        titulo="Cursos Cadastrados",
        url="https://cdn3.gnarususercontent.com.br/2929-pandas/cursos_cadastrados.json",
        transformador=tratar_cursos,
        colunas_moeda=("preco",),
    ),
    "2": PipelineConfig(
        chave="hospedagem",
        titulo="Hospedagem",
        url="https://cdn3.gnarususercontent.com.br/2928-transformacao-manipulacao-dados/dados_hospedagem.json",
        transformador=tratar_hospedagem,
        colunas_moeda=("preco", "taxa_deposito", "taxa_limpeza"),
    ),
    "3": PipelineConfig(
        chave="locacao",
        titulo="Locação de Imóveis",
        url="https://cdn3.gnarususercontent.com.br/2928-transformacao-manipulacao-dados/dados_locacao_imoveis.json",
        transformador=tratar_locacao,
        colunas_moeda=("valor_aluguel",),
    ),
    "4": PipelineConfig(
        chave="vendas",
        titulo="Vendas de Clientes",
        url="https://cdn3.gnarususercontent.com.br/2928-transformacao-manipulacao-dados/dados_vendas_clientes.json",
        transformador=tratar_vendas,
        colunas_moeda=("Valor da compra",),
    ),
}


def processar_pipeline(cfg: PipelineConfig) -> pd.DataFrame | None:
    """Orquestra cache local, backup, download e transformação de um domínio."""
    DIRETORIO_TRABALHO.mkdir(parents=True, exist_ok=True)
    base_path = DIRETORIO_TRABALHO / f"df_processado_{cfg.chave}"
    df_cache, caminho_cache = carregar_cache(base_path)

    if df_cache is not None and caminho_cache is not None:
        resp = (
            input(
                f"Cache local ({caminho_cache.name}) encontrado. Atualizar online? (s/n): "
            )
            .strip()
            .lower()
        )
        if resp != "s":
            print(f"[OK] Dados carregados do disco ({len(df_cache)} linhas).")
            return df_cache
        fazer_backup(caminho_cache)

    dados_json = baixar_json_seguro(cfg.url)
    if dados_json is None:
        return None

    try:
        df_bruto = extrair_dataframe_aninhado(dados_json)
        df_final = cfg.transformador(df_bruto)
        salvo = salvar_cache(df_final, base_path)
        print(f"[OK] Processado e salvo em: {salvo.name} ({len(df_final)} linhas).")
        return df_final
    except Exception as erro:
        logger.critical("Erro ao transformar dados de %s: %s", cfg.chave, erro)
        return None


def menu_dominio(cfg: PipelineConfig, df: pd.DataFrame) -> None:
    """Menu interativo contextualizado para análise de cada domínio."""
    while True:
        print(f"\n--- ANÁLISE: {cfg.titulo.upper()} ---")
        print("1 - Visualizar Tabela Completa (Navegador HTML)")
        print("2 - Resumo Técnico (Tipos e Memória)")

        if cfg.chave == "cursos":
            print("3 - Visualizar Apenas Dados Válidos (Sem Nulos)")
        elif cfg.chave == "locacao":
            print("3 - Relatório Financeiro de Pagamentos")
        elif cfg.chave == "vendas":
            print("3 - Ranking de Gasto por Cliente")
            print("4 - Gráfico de Evolução de Vendas")

        print("0 - Voltar ao Menu Principal")
        opc = input("Escolha: ").strip()

        if opc == "0":
            break
        if opc == "1":
            exibir_html(df, cfg.titulo, cfg.colunas_moeda)
        elif opc == "2":
            exibir_resumo_tecnico(df)
        elif opc == "3" and cfg.chave == "cursos":
            cols = [
                c
                for c in ("concluintes", "preco", "data_inicio", "data_conclusao")
                if c in df.columns
            ]
            filtrado = df.dropna(subset=cols).reset_index(drop=True)
            print(f"Linhas válidas encontradas: {len(filtrado)}")
            exibir_html(filtrado, f"{cfg.titulo} (Apenas Válidos)", cfg.colunas_moeda)
        elif opc == "3" and cfg.chave == "locacao":
            relatorio_financeiro_locacao(df)
        elif opc == "3" and cfg.chave == "vendas":
            ranking_clientes_vendas(df)
        elif opc == "4" and cfg.chave == "vendas":
            grafico_evolucao_vendas(df)
        else:
            print("Opção inválida.")


def main() -> None:
    """Executa o loop principal da interface de linha de comando."""
    try:
        while True:
            print("\n" + "=" * 45)
            print("  PYTHON ETL HUB - PIPELINES DE DADOS")
            print("=" * 45)
            for num, cfg in PIPELINES.items():
                print(f"{num} - {cfg.titulo}")
            print("0 - Sair")

            escolha = input("\nSelecione o pipeline: ").strip()
            if escolha == "0":
                print("Encerrando operações. Até a próxima!")
                break

            if cfg := PIPELINES.get(escolha):
                df = processar_pipeline(cfg)
                if df is not None:
                    menu_dominio(cfg, df)
            else:
                print("Opção inválida.")
    except (KeyboardInterrupt, EOFError):
        print("\nEncerramento solicitado pelo usuário.")


if __name__ == "__main__":
    main()
