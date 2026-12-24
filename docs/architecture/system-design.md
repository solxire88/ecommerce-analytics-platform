# System design

Batch ELT platform for the Olist Brazilian e-commerce dataset. PostgreSQL is the source, BigQuery the warehouse, dbt the transform layer, Airflow the scheduler.

## Data flow

```
PostgreSQL (schema olist)
   │  pipelines/postgres_to_gcs.py   (pandas → Parquet, snappy)
   ▼
GCS  gs://<raw-bucket>/raw/olist/<table>/ingestion_date=YYYY-MM-DD/<table>.parquet
   │  pipelines/load_gcs_to_bq.py    (BigQuery load job, WRITE_TRUNCATE)
   ▼
BigQuery raw_olist ──dbt──▶ stg_olist (views) ──▶ mart_olist (tables)
```

Eight source tables are ingested: `orders`, `customers`, `order_items`, `order_payments`, `order_reviews`, `products`, `sellers`, `product_category_translation`. (`geolocation` exists in the source schema but is not ingested.)

## Stages

### 1. Ingestion — `pipelines/postgres_to_gcs.py`
- Reads each table with psycopg2 + pandas.
- Compares row count against a hard-coded expected value with 2% tolerance.
- Writes snappy Parquet to GCS using a Hive-style `ingestion_date=` partition path.
- Flags: `--table`, `--date`, `--dry-run`.

### 2. Load — `pipelines/load_gcs_to_bq.py`
- One BigQuery load job per table, schema autodetected from Parquet.
- `WRITE_TRUNCATE`: each run replaces the raw table with the chosen partition.
- Fails the run when the loaded row count is below 98% of expected.
- Flags: `--table`, `--date`, `--dry-run`.

### 3. Transform — dbt (`transformation/dbt`)
| Layer | Dataset | Materialization | Models |
|---|---|---|---|
| staging | `stg_olist` | view | 6 |
| intermediate | (none) | ephemeral | 3 |
| core | `mart_olist` | table | 3 dims + `dim_date`, 3 facts |
| serving | `mart_olist` | table | 3 marts |

Staging renames columns, casts types, converts epoch-nanosecond Parquet timestamps to `TIMESTAMP`, and joins the category translation into products. Intermediate models are inlined into downstream SQL. See the [data dictionary](data-dictionary.md).

## Orchestration

Airflow 2.10.3 with `LocalExecutor`, running in Docker Compose. DAGs are thin: each task is a `BashOperator` calling a script or dbt command.

```
olist_master  (0 2 * * *)
  └─ trigger + wait ─▶ olist_ingestion ─▶ olist_load_bq ─▶ olist_dbt
```

| DAG | Schedule | Tasks |
|---|---|---|
| `olist_master` | daily 02:00 | three `TriggerDagRunOperator`s with `wait_for_completion` |
| `olist_ingestion` | none | check Postgres, check GCS, run ingestion, validate files exist |
| `olist_load_bq` | none | run load, validate tables have rows |
| `olist_dbt` | none | deps, run+test staging, run+test marts, docs generate |

Defaults: 2 retries, 5 min delay, 2 h execution timeout. Child DAGs can be triggered by hand for partial re-runs.

## Environments

| Service | Host port | Purpose |
|---|---|---|
| `olist-postgres` | 5433 | source data |
| `airflow-postgres` | 5434 | Airflow metadata |
| `airflow-webserver` | 8080 | UI |
| `airflow-scheduler` | – | scheduling |

Scripts mount at `/opt/airflow/scripts`, dbt at `/opt/airflow/dbt`.

## Security model

- GCP access uses three service accounts: pipeline (writes GCS + `raw_olist`), dbt (reads raw, writes stg/int/mart), metabase (reads `mart_olist`).
- Terraform authenticates by impersonating the pipeline service account, so no key is needed for infra changes.
- Key files and `.env` are gitignored.

## Known limits
- Full-table reload every run; no incremental ingestion.
- Raw load keeps only the latest partition in BigQuery; history lives in GCS.
- `order_reviews` and `geolocation` have no downstream models.
- `ops/setup_gcp.sh` and `ops/validate_environment.sh` are empty; service accounts are created manually.
- See [roadmap](../roadmap.md).
