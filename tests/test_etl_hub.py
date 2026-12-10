"""Suíte de testes unitários do Python ETL Hub.

Valida normalização de JSON aninhado, cache Parquet/CSV, backup rotativo,
limpeza numérica/textual, otimização de memória, transformações dos 4 domínios
e geração de saídas analíticas.
"""

from __future__ import annotations

from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from io_cache import (
    carregar_cache,
    extrair_dataframe_aninhado,
    fazer_backup,
    salvar_cache,
)
from transformacoes import (
    extrair_numero_seguro,
    formatar_moeda,
    otimizar_memoria,
    texto_extenso_para_numero,
    tratar_cursos,
    tratar_hospedagem,
    tratar_locacao,
    tratar_vendas,
)
from visualizacao import calcular_ranking_clientes, gerar_html_tabela


class TestIOCache(unittest.TestCase):
    """Testes do módulo io_cache (JSON aninhado, Parquet/CSV e backup rotativo)."""

    def test_extrair_dataframe_aninhado_explode_alinhado(self) -> None:
        payload = {
            "dados_vendas": [
                {
                    "Cliente": "Ana",
                    "Data": ["01/01/2026", "02/01/2026"],
                    "Valor": ["R$ 10,00", "R$ 20,00"],
                }
            ]
        }
        df = extrair_dataframe_aninhado(payload)
        self.assertEqual(len(df), 2)
        self.assertEqual(list(df["Valor"]), ["R$ 10,00", "R$ 20,00"])

    def test_extrair_dataframe_aninhado_rejeita_tipo_invalido(self) -> None:
        with self.assertRaises(ValueError):
            extrair_dataframe_aninhado("invalido")

    def test_cache_parquet_roundtrip(self) -> None:
        df_orig = pd.DataFrame(
            {
                "nome": ["A", "B"],
                "data_venda": pd.to_datetime(["2026-01-10", "2026-01-11"]),
                "valor": [100.5, 250.0],
            }
        )
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "teste_cache"
            salvo = salvar_cache(df_orig, base)
            self.assertEqual(salvo.suffix, ".parquet")

            carregado, caminho = carregar_cache(base)
            self.assertIsNotNone(carregado)
            self.assertEqual(caminho, salvo)
            assert carregado is not None
            self.assertEqual(len(carregado), 2)
            self.assertTrue(
                pd.api.types.is_datetime64_any_dtype(carregado["data_venda"])
            )

    def test_cache_fallback_csv_restaura_datas(self) -> None:
        df_orig = pd.DataFrame(
            {
                "cliente": ["João"],
                "data_pagamento": pd.to_datetime(["2026-03-15"]),
                "valor": [500.0],
            }
        )
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "teste_csv"
            with patch.object(
                pd.DataFrame, "to_parquet", side_effect=ImportError("sem pyarrow")
            ):
                salvo = salvar_cache(df_orig, base)
            self.assertEqual(salvo.suffix, ".csv")

            carregado, caminho = carregar_cache(base)
            self.assertIsNotNone(carregado)
            self.assertEqual(caminho, salvo)
            assert carregado is not None
            self.assertTrue(
                pd.api.types.is_datetime64_any_dtype(carregado["data_pagamento"])
            )

    def test_fazer_backup_respeita_limite_rotativo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            arquivo = tmp_path / "df_vendas.parquet"
            pasta_bkp = tmp_path / "backups"
            arquivo.write_bytes(b"dados")

            for _ in range(4):
                fazer_backup(arquivo, limite=2, pasta_backup=pasta_bkp)
                time.sleep(0.01)

            backups = list(pasta_bkp.glob("df_vendas_*.parquet"))
            self.assertEqual(len(backups), 2)


class TestUtilitariosLimpeza(unittest.TestCase):
    """Testes de formatação monetária, parsing numérico, extenso e otimização."""

    def test_formatar_moeda(self) -> None:
        self.assertEqual(formatar_moeda(1250.5), "R$ 1.250,50")
        self.assertEqual(formatar_moeda(0), "R$ 0,00")
        self.assertEqual(formatar_moeda(np.nan), "Desconhecido")
        self.assertEqual(formatar_moeda("invalido"), "Desconhecido")

    def test_extrair_numero_seguro_br_e_us(self) -> None:
        self.assertAlmostEqual(extrair_numero_seguro("R$ 1.250,50"), 1250.5)
        self.assertAlmostEqual(extrair_numero_seguro("$1,200.75"), 1200.75)
        self.assertAlmostEqual(extrair_numero_seguro("$1,200"), 1200.0)
        self.assertAlmostEqual(extrair_numero_seguro("45,90"), 45.9)
        self.assertTrue(np.isnan(extrair_numero_seguro("sem numero")))
        self.assertTrue(np.isnan(extrair_numero_seguro(np.nan)))

    def test_texto_extenso_para_numero(self) -> None:
        self.assertEqual(texto_extenso_para_numero("mil duzentos e cinquenta"), 1250.0)
        self.assertEqual(texto_extenso_para_numero("dois mil e trezentos"), 2300.0)
        self.assertEqual(texto_extenso_para_numero("trinta e cinco"), 35.0)
        self.assertEqual(texto_extenso_para_numero("zero"), 0.0)
        self.assertTrue(np.isnan(texto_extenso_para_numero("valor indisponivel")))

    def test_otimizar_memoria_deduplica_e_categoriza(self) -> None:
        df = pd.DataFrame(
            {
                "status": ["Ativo", "Ativo", "Inativo", "Ativo", "Ativo", "Ativo"],
                "qtd": [1, 1, 2, 3, 4, 5],
            }
        )
        otim = otimizar_memoria(df)
        self.assertEqual(len(otim), 5)
        self.assertEqual(str(otim["status"].dtype), "category")
        self.assertNotEqual(str(otim["qtd"].dtype), "int64")


class TestTransformacoesDominio(unittest.TestCase):
    """Testes dos 4 pipelines de domínio (Cursos, Hospedagem, Locação e Vendas)."""

    def test_tratar_cursos(self) -> None:
        df = pd.DataFrame(
            {
                "tags": ["Python", None],
                "instrutor.nome": ["Ana", None],
                "preco": ["199.90", "erro"],
                "concluintes": ["50", "100"],
                "data_inicio": ["2026-01-01", "invalida"],
            }
        )
        res = tratar_cursos(df)
        self.assertIn("tag", res.columns)
        self.assertIn("nome_instrutor", res.columns)
        self.assertEqual(res.loc[1, "nome_instrutor"], "Desconhecido")
        self.assertAlmostEqual(float(res.loc[0, "preco"]), 199.9, places=2)
        self.assertTrue(pd.isna(res.loc[1, "data_inicio"]))

    def test_tratar_hospedagem(self) -> None:
        df = pd.DataFrame(
            {
                "preco": ["$1,200.00"],
                "taxa_limpeza": ["$85.50"],
                "comodidades": [["Wi-Fi!", "Ar-Condicionado@"]],
            }
        )
        res = tratar_hospedagem(df)
        self.assertAlmostEqual(float(res.loc[0, "preco"]), 1200.0, places=2)
        self.assertAlmostEqual(float(res.loc[0, "taxa_limpeza"]), 85.5, places=2)
        self.assertEqual(res.loc[0, "comodidades"], "wi-fi, ar-condicionado")

    def test_tratar_locacao_status_e_valor_extenso(self) -> None:
        df = pd.DataFrame(
            {
                "apartamento": ["(Apto 101)", "(Apto 102)", "(Apto 103)"],
                "datas_combinadas_pagamento": [
                    "10/05/2026",
                    "10/05/2026",
                    "10/05/2026",
                ],
                "datas_de_pagamento": ["09/05/2026", "15/05/2026", None],
                "valor_aluguel": ["R$ 1.500,00", "mil e duzentos reais", "R$ 900,00"],
            }
        )
        res = tratar_locacao(df)
        self.assertEqual(list(res["apartamento"]), ["Apto 101", "Apto 102", "Apto 103"])
        self.assertEqual(
            list(res["status_pagamento"]), ["Em dia", "Atrasado", "N/A"]
        )
        self.assertAlmostEqual(float(res.loc[0, "valor_aluguel"]), 1500.0, places=2)
        self.assertAlmostEqual(float(res.loc[1, "valor_aluguel"]), 1200.0, places=2)

    def test_tratar_vendas(self) -> None:
        df = pd.DataFrame(
            {
                "Data de venda": ["05/06/2026"],
                "Cliente": ["  @joão da silva!! 123 "],
                "Valor da compra": ["R$ 349,90"],
            }
        )
        res = tratar_vendas(df)
        self.assertIn("Data de Venda", res.columns)
        self.assertEqual(res.loc[0, "Cliente"], "Joao Da Silva")
        self.assertAlmostEqual(float(res.loc[0, "Valor da compra"]), 349.9, places=2)


class TestVisualizacao(unittest.TestCase):
    """Testes de renderização HTML e cálculo de ranking analítico."""

    def test_gerar_html_tabela_escapa_titulo_e_formata_moeda(self) -> None:
        df = pd.DataFrame(
            {
                "data": pd.to_datetime(["2026-04-01"]),
                "preco": [199.9],
            }
        )
        html_doc = gerar_html_tabela(df, "<Cursos & Testes>", colunas_moeda=("preco",))
        self.assertIn("&lt;Cursos &amp; Testes&gt;", html_doc)
        self.assertIn("01/04/2026", html_doc)
        self.assertIn("R$ 199,90", html_doc)

    def test_calcular_ranking_clientes(self) -> None:
        df = pd.DataFrame(
            {
                "Cliente": ["Ana", "Ana", "Bruno"],
                "Valor da compra": [100.0, 50.0, 200.0],
            }
        )
        ranking = calcular_ranking_clientes(df)
        self.assertEqual(ranking.loc[0, "Cliente"], "Ana")
        self.assertEqual(int(ranking.loc[0, "Qtd_Compras"]), 2)
        self.assertEqual(ranking.loc[0, "Gasto_Total"], "R$ 150,00")
        self.assertEqual(ranking.loc[0, "%"], "66.67%")


if __name__ == "__main__":
    unittest.main()
