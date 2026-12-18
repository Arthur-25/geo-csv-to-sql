# geo-csv-to-sql

Utilitário de linha de comando (CLI) em Python para converter arquivos CSV com coordenadas geográficas (`lat`/`lon`) em instruções SQL (`INSERT` ou `COPY`) prontas para carga no PostgreSQL/PostGIS — com validação de faixa, tratamento de separadores decimais, sanitização de identificadores SQL e quarentena de linhas inválidas.

## Funcionalidades Implementadas

- **Leitura em Streaming:** processa o CSV linha a linha sem carregar o arquivo inteiro em memória (`csv.DictReader`).
- **Resiliência a Encoding:** leitura com `utf-8-sig` para tratamento automático de BOM (comum em arquivos gerados pelo Excel).
- **Colunas Configuráveis:** mapeamento flexível dos nomes das colunas de latitude e longitude via `--lat-col` e `--lon-col` (padrões: `lat` e `lon`).
- **Modos de Saída:**
  - `insert`: gera instruções `INSERT` com `ST_SetSRID(ST_MakePoint(lon, lat), 4326)` (garantindo ordem correta `(lon, lat)` para o PostGIS), escaping de aspas simples e suporte opcional a `--on-conflict`.
  - `copy`: gera um bloco completo com cabeçalho `COPY <table> (<colunas>) FROM STDIN;` seguido pelos dados tabulares normalizados e terminador `\.`.
- **Validação e Segurança:**
  - Validação de faixas geográficas (`lat` em `[-90, 90]`, `lon` em `[-180, 180]`).
  - Rejeição de valores ausentes, não numéricos, `NaN`, `Inf` e `-Inf`.
  - Validação e sanitização de identificadores de tabelas via `--table` (suporte a `schema.table` e prevenção contra SQL Injection).
- **Quarentena (`--rejects`):** envia linhas problemáticas para um CSV de quarentena com o motivo da rejeição, sem abortar o lote.
- **Modo `--dry-run`:** exibe o resumo da conversão e contagem de rejeições no terminal sem gravar o arquivo final.

## Exemplos de Uso

### 1. Modo Insert com Conflito e Quarentena
```bash
python3 src/main.py \
  --input examples/sample.csv \
  --table public.locations \
  --mode insert \
  --lat-col lat \
  --lon-col lon \
  --rejects rejects.csv \
  --output output.sql \
  --on-conflict "DO NOTHING"
```

### 2. Modo Copy
```bash
python3 src/main.py \
  --input examples/sample.csv \
  --table locations \
  --mode copy \
  --output output.sql
```

### 3. Modo Dry-Run (Apenas Resumo)
```bash
python3 src/main.py \
  --input examples/sample.csv \
  --dry-run
```

## Validação e Testes

O projeto conta com uma suíte completa de testes unitários e de integração desenvolvida com `pytest`.
Todos os 8 testes cobrindo ordem PostGIS `(lon, lat)`, vírgula decimal, escaping de aspas, rejeição de `NaN`/`Inf`, segurança de identificadores e quarentena estão passando com sucesso:

```text
tests/test_converter.py ........                                         [100%]
============================================= 8 passed in 0.14s ==============================================
```

Para rodar os testes:
```bash
PYTHONPATH=. pytest
```

## Limitações Conhecidas

- **Protocolo COPY avançado:** O escaping atual de campos para o modo `COPY` atende a cenários padrão de texto delimitado por tabulação, mas casos extremos com combinações complexas de barras invertidas seguidas de caracteres especiais podem exigir refinamentos adicionais dependendo do locale do PostgreSQL.

## Estrutura do Projeto

```text
geo-csv-to-sql/
├── src/
│   └── main.py            # Ponto de entrada da CLI, pipeline de streaming e segurança
├── tests/
│   └── test_converter.py  # Testes unitários com pytest
├── examples/
│   └── sample.csv         # Amostra com linhas válidas, vírgula decimal e inválidas
├── README.md
└── requirements.txt
