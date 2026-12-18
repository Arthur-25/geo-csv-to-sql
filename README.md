# geo-csv-to-sql

Utilitário de linha de comando (CLI) em Python para converter arquivos CSV com coordenadas geográficas (`lat`/`lon`) em instruções SQL (`INSERT` ou `COPY`) prontas para carga no PostgreSQL/PostGIS — com validação de faixa, tratamento de separadores decimais e quarentena de linhas inválidas.

## Por que existe?

Importar planilhas com coordenadas para bancos espaciais costuma quebrar por motivos simples: inversão de eixos (o CSV geralmente traz `lat` e `lon`, enquanto o PostGIS exige `(lon, lat)` em `ST_MakePoint`), vírgula decimal no padrão brasileiro, aspas sem *escaping* ou uma única linha corrompida abortando o lote inteiro.

O objetivo deste projeto é fornecer uma ponte determinística, leve e auditável entre texto plano e geometrias tipadas (`SRID 4326`), sem depender de interfaces gráficas pesadas.

## Funcionalidades planejadas

- **Leitura em streaming:** processa o CSV linha a linha sem carregar o arquivo inteiro em memória.
- **Colunas configuráveis:** mapeamento flexível dos nomes das colunas de latitude e longitude via CLI (`--lat-col` e `--lon-col`).
- **Dois modos de saída:**
  - `insert`: gera instruções `INSERT` com `ST_SetSRID(ST_MakePoint(lon, lat), 4326)` e suporte opcional a `ON CONFLICT`.
  - `copy`: gera um bloco completo com cabeçalho `COPY <tabela> (...) FROM STDIN;` seguido pelos dados tabulares normalizados e terminador `\.`, pronto para execução direta via `psql`.
- **Validação e quarentena:** checa valores ausentes e faixas válidas (`lat` em `[-90, 90]`, `lon` em `[-180, 180]`), enviando linhas problemáticas para um arquivo `rejects.csv` sem abortar o lote.
- **Normalização:** suporte a delimitador configurável (`,` ou `;`) e conversão de vírgula decimal.
- **Modo `--dry-run`:** exibe o resumo da conversão e contagem de rejeições no terminal sem gravar o arquivo final.

## Estrutura do projeto

```text
geo-csv-to-sql/
├── src/
│   └── main.py            # Ponto de entrada da CLI e pipeline de conversão
├── tests/
│   └── test_converter.py  # Testes unitários (casos de borda e escaping)
├── examples/
│   └── sample.csv         # Amostra com linhas válidas e inválidas
├── README.md
└── requirements.txt
