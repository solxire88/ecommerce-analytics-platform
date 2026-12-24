# Local setup

## Prerequisites
Docker + Compose, a GCP project, a service account key for the pipeline account, and the Olist CSVs from Kaggle placed under `data/raw_csv/` (gitignored).

## 1. Configure
```bash
cp .env.example .env      # fill GCP project, buckets, Postgres and Airflow values
mkdir -p credentials      # put the service-account key here (gitignored)
```
Set `GOOGLE_APPLICATION_CREDENTIALS` in `.env` to the container path of the key. `.env.example` lists every variable the stack reads, with commands to generate the Airflow keys.

```bash
cp transformation/dbt/profiles.yml.example transformation/dbt/profiles.yml   # gitignored; edit project and key path
```

## 2. Provision GCP
See [infrastructure.md](infrastructure.md). Run `GCP_PROJECT_ID=<project> ./ops/setup_gcp.sh` first to create the three service accounts; Terraform then creates buckets, datasets and IAM bindings.

## 3. Start the stack
```bash
docker compose up -d
```
Airflow UI: http://localhost:8080. The source database initialises from `database/init_schema.sql`.

## 4. Load CSVs into Postgres
```bash
python pipelines/load_csv_to_postgres.py
```
Expected counts are in `pipelines/postgres_to_gcs.py` (`EXPECTED_ROWS`).

## 5. Run
Trigger `olist_master` in the UI, or run stages by hand:
```bash
python pipelines/postgres_to_gcs.py --date 2024-01-01
python pipelines/load_gcs_to_bq.py  --date 2024-01-01
cd transformation/dbt && dbt deps && dbt run && dbt test
```
Add `--dry-run` to the Python scripts to preview.

Run `./ops/validate_environment.sh` to check tools, files and settings.

## Verify
- GCS has 8 `.parquet` files under `raw/olist/*/ingestion_date=<date>/`.
- `raw_olist` has 8 non-empty tables.
- `dbt test` passes.
- `mart_olist.mart_sales_summary` returns monthly rows.


> The end-to-end run has not been verified in a clean environment. Expect small fixes.
