# Local setup

## Without GCP (DuckDB)
Runs the dbt models and tests on your machine. No cloud account, Docker or card needed. Airflow and the GCS/BigQuery load steps are not part of this path.

1. Download the [Olist dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) and unzip the CSVs into `data/raw_csv/`.
2. Run, inside a virtual environment:
```bash
make local-install                                                        # dbt + DuckDB
make local-load                                                           # CSVs -> data/olist.duckdb
cp transformation/dbt/profiles.yml.example transformation/dbt/profiles.yml
make local-build                                                          # build and test all models
```
Tables are in schemas `raw_olist`, `stg_olist` and `mart_olist` of `data/olist.duckdb`.

A few functions differ between BigQuery and DuckDB. They are wrapped in `transformation/dbt/macros/cross_db.sql`.

## BigQuery sandbox (no credit card)
Runs the warehouse part on real BigQuery without a billing account. Data goes straight from Postgres to BigQuery, so Cloud Storage, Airflow and Terraform are not part of this path.

1. Create a project in the [BigQuery console](https://console.cloud.google.com/bigquery) and do not add billing.
2. Install the [Google Cloud CLI](https://cloud.google.com/sdk/docs/install), then run `gcloud auth application-default login`.
3. Put the Olist CSVs in `data/raw_csv/` and fill `.env`. Delete the `GOOGLE_APPLICATION_CREDENTIALS` line so your `gcloud` login is used (its path only exists inside the Airflow container, and an empty value also fails). Then start Postgres and load it:
```bash
pip install -r requirements/base.txt -r requirements/dbt.txt
docker compose up -d olist-postgres
python pipelines/load_csv_to_postgres.py
```
4. Upload and build:
```bash
export GCP_PROJECT_ID=<your-project-id>
python pipelines/load_postgres_to_bq.py
cp transformation/dbt/profiles.yml.example transformation/dbt/profiles.yml
cd transformation/dbt && dbt build --profiles-dir . --target sandbox
```
Sandbox tables expire after 60 days. See the [sandbox limits](https://docs.cloud.google.com/bigquery/docs/sandbox).

# With GCP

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


> The dbt models and tests have run on BigQuery (sandbox path). The Cloud Storage steps, the Airflow DAGs and Terraform have not been run against a live project. Expect small fixes.
