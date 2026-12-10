# Python ETL Hub

Hub centralizado e modular em **Python** e **Pandas** para extração, limpeza, otimização de memória, cache local e análise exploratória de múltiplos domínios de dados (**Cursos**, **Hospedagem**, **Locação de Imóveis** e **Vendas de Clientes**).

## A História do Projeto

Este projeto nasceu de **quatro desafios independentes de tratamento e manipulação de dados**, cada um inicialmente escrito como um script isolado para resolver problemas específicos de limpeza (JSONs aninhados, valores monetários misturando formatos BR/US, números escritos por extenso, datas inconsistentes e colunas de texto ruidosas).

Em vez de manter quatro scripts desconexos com código repetido, o projeto foi **refatorado em um hub central de ETL orientado por configuração (`PipelineConfig`)**:

- A lógica comum de **extração HTTP resiliente**, **desaninhamento de JSON**, **backup rotativo** e **cache Parquet/CSV** foi unificada em `io_cache.py`.
- As rotinas reutilizáveis de **parsing numérico, normalização textual e otimização de memória** foram centralizadas junto às regras de cada domínio em `transformacoes.py`.
- A camada de **visualização HTML (tema escuro), relatórios de terminal e gráficos** foi desacoplada em `visualizacao.py`.
- A orquestração ficou em `main.py`, facilitando adicionar novos pipelines de domínio com mínimo esforço e permitindo cobertura por **testes unitários automatizados**.

## Arquitetura Modular

```text
python-etl-hub/
├── main.py                # Ponto de entrada CLI, registro de pipelines e orquestração
├── config.py              # Diretórios multiplataforma, logging e dataclass PipelineConfig
├── io_cache.py            # Download seguro, explode de JSON aninhado, backup rotativo e cache Parquet/CSV
├── transformacoes.py      # Parsing monetário (BR/US), números por extenso, downcast de memória e 4 domínios
├── visualizacao.py        # Preview HTML (tema escuro), resumo técnico, relatórios financeiros e gráfico Seaborn
├── tests/
│   └── test_etl_hub.py    # Testes unitários (unittest) cobrindo I/O, cache, limpeza, domínios e relatórios
├── requirements.txt       # Dependências diretas do projeto
└── .gitignore             # Exclusões de ambiente virtual, IDE, caches e artefatos locais
```

## Principais Recursos Técnicos

- **Extração e Normalização de JSON Aninhado:** detecta automaticamente a lista principal de registros e aplica `explode` alinhado em múltiplas colunas de lista sem gerar produto cartesiano.
- **Cache Inteligente com Fallback e Backup Rotativo:** persiste datasets tratados em **Apache Parquet** (`pyarrow`), com fallback automático para **CSV** (restaurando colunas de data na leitura) e backup rotativo antes de sobrescrever caches locais.
- **Limpeza Resiliente de Dados Sujos:**
  - Parsing seguro de moedas nos padrões brasileiro (`R$ 1.250,50`) e americano (`$1,200.75`, `$1,200`).
  - Conversão de valores escritos por extenso em português (ex.: `"mil duzentos e cinquenta"` → `1250.0`).
  - Classificação automática de adimplência de aluguéis (`Em dia` / `Atrasado` / `N/A`).
- **Otimização de Memória:** deduplicação, conversão de colunas textuais de baixa cardinalidade para `category` e `downcast` automático de inteiros e floats (compatível com **Pandas 2.x e 3.x**).
- **Visualização e Relatórios:** geração de tabela HTML em tema escuro aberta direto no navegador, resumo de tipos/memória, relatório financeiro de locações, ranking estatístico de clientes e gráfico temporal de vendas (`matplotlib` + `seaborn`).

## Requisitos

- **Python 3.12+**
- Dependências listadas em `requirements.txt` (`pandas`, `numpy`, `pyarrow`, `matplotlib`, `seaborn`)

## Instalação e Execução

1. Clone o repositório e acesse a pasta do projeto:

```bash
git clone https://github.com/marinaldols/python-etl-hub.git
cd python-etl-hub
```

2. Crie e ative um ambiente virtual (recomendado):

```bash
python -m venv .venv
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
source .venv/bin/activate
```

3. Instale as dependências:

```bash
pip install -r requirements.txt
```

4. Execute o hub interativo:

```bash
python main.py
```

> **Diretório de cache:** por padrão, os arquivos processados e backups são salvos em `Desktop/Python_df`. Caso queira customizar o destino, defina a variável de ambiente `ETL_HUB_DIR`.

## Testes Unitários

A suíte utiliza `unittest` da biblioteca padrão e executa de forma 100% offline e isolada (usando diretórios temporários):

```bash
python -m unittest discover -s tests -v
```

## Autor

**Marinaldo Laranjeira de Souza** — [github.com/marinaldols](https://github.com/marinaldols)
