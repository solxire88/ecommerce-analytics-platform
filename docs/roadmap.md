# Roadmap

## Built
- PostgreSQL → GCS → BigQuery batch pipeline
- Airflow master and child DAGs, daily schedule
- dbt: 7 staging, 3 intermediate, 8 core, 3 serving models, schema and singular tests, macros
- Terraform for buckets, datasets, IAM, plus `ops/` scripts for GCP setup and environment checks
- Docker Compose local environment
- Python and DAG tests, GitHub Actions CI
- Docs, ADRs, runbooks, MIT license

## Next
| Item | Why |
|---|---|
| Run end to end on a live GCP project and capture screenshots | Proof for the README; not done yet |
| Use or remove `int_olist` and the processed bucket | Provisioned, unused |
| Fix `dim_customer` grain (one row per `customer_unique_id`) | Currently one row per `customer_id` |
| Review mart (score by category, delivery vs score) | `fact_reviews` has no serving model |

## Later
- Great Expectations checkpoints
- Incremental loads for a growing source
- More Metabase dashboards: sellers, payments, reviews
- Airbyte as an ingestion option
- Production Terraform backend in GCS
- Alerting on DAG failure
