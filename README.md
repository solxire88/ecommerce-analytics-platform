# Feira

![Feira. Ask the market. Marketplace analytics on the public Olist dataset.](docs/images/feira-banner.svg)

**Ask the market.**

A feira is a Brazilian street market: many stalls, one place, and you can ask anyone behind a counter a straight question. Feira is a batch data platform on Google Cloud that takes Brazilian e-commerce orders (the public [Olist dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)) from a Postgres database to analytics-ready BigQuery tables. Airflow schedules the run, Python scripts move the data, dbt models it into a star schema, and Terraform provisions the cloud side. Built on the public Olist dataset; Olist does not make or endorse Feira.

![Architecture](docs/images/architecture.svg)

*Solid boxes are in the repo; dashed amber boxes are planned. A red triangle marks parts not yet run on a live GCP project (see [Status](#status)).*

## Contents

- [How a daily run works](#how-a-daily-run-works)
- [Tech stack](#tech-stack)
- [Data layers](#data-layers)
- [dbt lineage](#dbt-lineage)
- [Repository layout](#repository-layout)
- [Getting started](#getting-started)
- [Ask the data](#ask-the-data)
- [Design decisions](#design-decisions)
- [Status](#status)

## How a daily run works

`olist_master` fires at 02:00 and triggers three child DAGs in order. Each waits for the previous to succeed (`TriggerDagRunOperator` with `wait_for_completion`). The child DAGs have no schedule of their own, so you can also trigger any one by hand.

```mermaid
flowchart LR
  M(["olist_master<br/>0 2 * * *"]) --> I
  subgraph I["olist_ingestion"]
    direction LR
    i1[check_postgres] --> i2[check_gcs] --> i3[run_postgres_to_gcs]
  end
  I --> L
  subgraph L["olist_load_bq"]
    direction LR
    l1[run_gcs_to_bq] --> l2[validate_bq_tables]
  end
  L --> D
  subgraph D["olist_dbt"]
    direction LR
    d1[deps] --> d2[run staging] --> d3[test staging] --> d4[run marts] --> d5[test marts] --> d6[docs generate]
  end
```

```mermaid
sequenceDiagram
  autonumber
  participant AF as Airflow
  participant PG as PostgreSQL
  participant GCS as Cloud Storage
  participant BQ as BigQuery
  participant DBT as dbt
  AF->>PG: check connection
  AF->>GCS: check bucket access
  AF->>PG: postgres_to_gcs.py --date D (SELECT per table)
  PG-->>GCS: Parquet at raw/olist/table/ingestion_date=D/
  AF->>BQ: load_gcs_to_bq.py (load job per table, WRITE_TRUNCATE)
  GCS-->>BQ: raw_olist tables
  AF->>BQ: validate_bq_tables (fail on zero rows)
  AF->>DBT: dbt run + test staging, then marts
  DBT->>BQ: stg_olist views, mart_olist tables
```

Every step is idempotent. Rerunning a date overwrites the same GCS path, and the BigQuery load replaces tables instead of appending.

## Tech stack

| Layer | Tool | Role here |
|---|---|---|
| Source | PostgreSQL 15 | Stand-in OLTP database; the 8 Olist CSVs are loaded into schema `olist` |
| Extract and load | Python (psycopg2, pandas, pyarrow, google-cloud-*) | One script per hop, each runnable by hand with `--date` |
| Data lake | Google Cloud Storage | Daily Parquet snapshots, partitioned by `ingestion_date` |
| Warehouse | BigQuery | Three working datasets: raw, staging, marts |
| Transform | dbt Core 1.8 (dbt-bigquery) | Staging views, star schema, serving tables, tests |
| Orchestration | Apache Airflow 2.10 (LocalExecutor) | Schedules and sequences the run; DAGs are thin wrappers over `pipelines/` and `transformation/dbt/` |
| Local runtime | Docker Compose | Source DB, Airflow metadata DB, webserver, scheduler |
| Infrastructure | Terraform | GCS buckets, BigQuery datasets, IAM; impersonates a service account instead of using a key |

## Data layers

| Dataset | Built by | Contents |
|---|---|---|
| `raw_olist` | `load_gcs_to_bq.py` | 1:1 copy of the 8 source tables. Never edited. |
| `stg_olist` | dbt (views) | 7 models: renamed, typed, timestamps converted from epoch nanoseconds |
| *(intermediate)* | dbt (ephemeral) | 3 models compiled into the marts as CTEs. No `int_olist` tables are created. |
| `mart_olist` | dbt (tables) | 8 core dimension and fact tables, plus 8 serving tables for BI |

## dbt lineage

```mermaid
flowchart LR
  classDef src fill:#eef1f4,stroke:#8a93a0,color:#14181F
  classDef stg fill:#e3f3f4,stroke:#0e7c86,color:#14181F
  classDef int fill:#f3efe2,stroke:#a89a5b,color:#14181F,stroke-dasharray:4 3
  classDef core fill:#fff,stroke:#0e7c86,stroke-width:2px,color:#14181F
  classDef srv fill:#0e7c86,stroke:#0b6770,color:#fff

  s1[(orders)]:::src --> stg_orders:::stg
  s2[(customers)]:::src --> stg_customers:::stg
  s3[(order_items)]:::src --> stg_order_items:::stg
  s4[(order_payments)]:::src --> stg_payments:::stg
  s5[(products)]:::src --> stg_products:::stg
  s6[(product_category_translation)]:::src --> stg_products
  s7[(sellers)]:::src --> stg_sellers:::stg
  s8[(order_reviews)]:::src --> stg_order_reviews:::stg

  stg_orders --> int_order_enriched:::int
  stg_customers --> int_order_enriched
  stg_order_items --> int_order_enriched
  stg_payments --> int_payment_summary:::int
  int_order_enriched --> int_customer_metrics:::int

  int_order_enriched --> fact_orders:::core
  int_payment_summary --> fact_orders
  stg_order_items --> fact_order_items:::core
  stg_payments --> fact_payments:::core
  stg_order_reviews --> fact_reviews:::core
  int_customer_metrics --> dim_customer:::core
  stg_customers --> dim_customer
  stg_products --> dim_product:::core
  stg_sellers --> dim_seller:::core
  dim_date:::core

  fact_orders --> mart_sales_summary:::srv
  fact_orders --> mart_customer_intelligence:::srv
  dim_customer --> mart_customer_intelligence
  fact_orders --> mart_product_performance:::srv
  fact_order_items --> mart_product_performance
  dim_product --> mart_product_performance
  fact_orders --> mart_orders:::srv
  dim_customer --> mart_orders
  fact_order_items --> mart_orders
  fact_reviews --> mart_orders
  mart_orders --> mart_order_items:::srv
  fact_order_items --> mart_order_items
  dim_product --> mart_order_items
  dim_seller --> mart_order_items
  mart_orders --> mart_payments:::srv
  fact_payments --> mart_payments
  mart_order_items --> mart_seller_scorecard:::srv
  mart_orders --> mart_customer_cohorts:::srv
```

`dim_date` is generated from a date spine, not from source data. Four singular tests check the marts: `assert_revenue_consistency`, `assert_orders_count_matches_raw`, `assert_payments_not_negative` and `assert_dashboard_marts_reconcile`.

## Repository layout

```
ecommerce-analytics-platform/
├── infrastructure/
│   └── terraform/        modules/ (gcs, bigquery, iam) + environments/ (dev, prod)
├── orchestration/
│   └── airflow/          DAGs (master + 3 stages), shared constants, Dockerfile, plugins
├── pipelines/            extract and load hops: postgres_to_gcs, load_gcs_to_bq,
│                         load_csv_to_postgres, check_connections
├── transformation/
│   └── dbt/              models/ (staging, intermediate, marts), macros, tests, analyses
├── assistant/            text-to-SQL agent: command line, browser page, evaluation
├── bi/                   Metabase dashboards defined in code
├── database/             init_schema.sql for the source Postgres
├── requirements/         base, airflow and dbt pins kept apart so they do not collide
├── ops/                  GCP setup, environment validation, local environment setup
├── tests/                Python tests (table lists, row-count check, Parquet)
├── docs/                 architecture, guides, ADRs, runbooks, roadmap
├── .github/workflows/    CI: lint, tests, DAG import, dbt parse, terraform validate
└── docker-compose.yml    local runtime; wires the folders above together
```

Why it is laid out this way:

- **Folders named by job, not by tool.** `infrastructure/`, `orchestration/`, `transformation/`, and `pipelines/` each answer one question (where does it run, when, how is data shaped, how does it move, is it correct), so a tool can be swapped without renaming the layout.
- **Logic stays out of the scheduler.** DAGs only call `pipelines/` and `transformation/dbt/`, so every step also runs from a laptop with `--dry-run` or `--date`.
- **Folder equals dbt layer.** `dbt_project.yml` sets materialization and dataset per folder, so where a model lives decides how it is built.

## Getting started

**No GCP account?** Build and test all dbt models locally on DuckDB:

```bash
# Olist CSVs in data/raw_csv/, inside a virtual environment
make local-install && make local-load
cp transformation/dbt/profiles.yml.example transformation/dbt/profiles.yml
make local-build
```

To run the models on real BigQuery without a credit card, use the sandbox path. Both are in [docs/guides/setup.md](docs/guides/setup.md). The steps below are the full cloud path.

Prerequisites: Docker with Compose, Python 3.11, a GCP project, Terraform 1.6+, and the Olist CSVs from Kaggle in `data/raw_csv/`.

```bash
# 1. Cloud resources
cd infrastructure/terraform && terraform init && terraform apply -var-file=environments/dev.tfvars && cd ../..

# 2. Environment: copy and fill in both files
cp .env.example .env
cp transformation/dbt/profiles.yml.example transformation/dbt/profiles.yml
# Put the service-account keys in ./credentials/ (gitignored), then check the setup:
./ops/validate_environment.sh

# 3. Local services: Airflow UI on http://localhost:8080, source Postgres on :5433
docker compose up -d

# 4. Load the CSVs into Postgres
python pipelines/load_csv_to_postgres.py

# 5. Run the pipeline from the Airflow UI (unpause and trigger olist_master),
#    or run the hops by hand:
python pipelines/postgres_to_gcs.py --date 2025-01-15
python pipelines/load_gcs_to_bq.py  --date 2025-01-15
cd transformation/dbt && dbt deps && dbt run --profiles-dir . && dbt test --profiles-dir .
```

Run a single dbt test with `dbt test --select <test_name> --profiles-dir .`.

## Ask the data

A local assistant turns a question into one read-only SQL query over the `mart_olist` tables of `data/olist.duckdb`, then answers from the result. Build the database first (see above), install the extra packages, and pull a model with [Ollama](https://ollama.com):

```bash
pip install -r requirements/base.txt -r requirements/assistant.txt
ollama pull qwen2.5:3b
make ask Q="How many valid orders were placed in 2017?"    # command line
make ask-ui                                                # browser page on http://localhost:8501
```

The page shows the answer, the SQL that ran, the rows, a chart for a simple label and number result, and each tool call. A reply that is not an answer (refused, gave up, no query) is marked as such. It listens on this machine only, and it has no login.

The model is `ollama:<name>` or `claude:<name>`. Set the default with `ASSISTANT_MODEL` (else `ollama:qwen2.5:3b`), and use `make ask-ui DB=<file>` for another database. A Claude model needs `ANTHROPIC_API_KEY`, and sends the question, table descriptions and query results to Anthropic.

Model SQL is checked (one `SELECT` over `mart_olist` only) and runs in a separate process on a read-only connection, with limits on time, memory and rows.

**Accuracy is low with small local models.** Results on the 30 dev questions, which were also used to tune the prompt, from `assistant/eval/results/`:

| Model | Answerable questions right | Unanswerable questions refused | Median time |
|---|---|---|---|
| `ollama:qwen2.5:3b` | 3 of 24 | 6 of 6 | 49 s |
| `ollama:granite4:3b` | 12 of 24 | 1 of 6 | 137 s |

`qwen2.5:3b` refuses most questions, including ones the data can answer. `granite4:3b` answers more of them, but also answers questions the data cannot. Check the SQL either way. The test split has not been run.

## Design decisions

- **Parquet in a lake before the warehouse.** Daily snapshots can be replayed into BigQuery without touching the source.
- **Truncate-and-load for raw.** The dataset is small and static, so a full reload is simpler and safer than incremental logic.
- **Ephemeral intermediate models.** Business joins compile into the marts, which avoids extra tables to store and keep in sync.
- **Service-account impersonation in Terraform.** No long-lived key is needed for infrastructure changes.
- **Separate `olist_dbt` stages for staging and marts.** A failing staging test stops the run before marts are rebuilt.

## Screenshots

Seven Metabase dashboards, one per audience. This is the executive overview:

![Executive overview dashboard](docs/images/dashboard.png)

The other six, the Airflow DAGs and dbt lineage are in [docs/screenshots.md](docs/screenshots.md).

## Status

| Area | State |
|---|---|
| Postgres, extract, load, dbt, Airflow DAGs, Terraform, Compose | Implemented |
| dbt generic tests on staging keys, row-count check after load | Implemented |
| Staging, core and serving models for all 8 source tables, with schema and singular tests | Implemented |
| Python tests, DAG import tests, GitHub Actions CI | Implemented |
| Docs: architecture, data dictionary, ADRs, runbooks, setup guides | Implemented |
| Postgres → Parquet → BigQuery raw, then dbt models and tests (BigQuery sandbox) | Verified |
| Cloud Storage load, Airflow DAGs and Terraform against a live GCP project | Not verified yet |
| [Text-to-SQL assistant](#ask-the-data) on the local DuckDB file | Implemented; accuracy with small local models is low |
| [Metabase dashboards](bi/metabase/README.md) on the BigQuery marts, built from code | Implemented |
| Great Expectations, Airbyte | Planned. Not in the repo yet |
| Alerting, incremental models | Not started |

## Notes

- Released under the [MIT License](LICENSE).
- The Olist dataset is published by Olist on Kaggle; check its terms before redistributing the data.
