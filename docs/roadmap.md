# Roadmap

## Built
- PostgreSQL → GCS → BigQuery batch pipeline
- Airflow master/child DAGs, daily schedule
- dbt: 6 staging, 3 intermediate, 7 core, 3 serving models, schema tests on staging keys
- Terraform for buckets, datasets, IAM
- Docker Compose local environment

## Next
| Item | Why |
|---|---|
| `stg_order_reviews` + review mart | `order_reviews` is ingested but unused |
| `profiles.yml.example`, complete `.env.example` | first-run friction |
| Schema tests on marts (relationships, accepted values) | core models are untested |
| DAG import test, script unit tests | `tests/` is empty |
| `generate_date_spine.sql` or remove it | empty file |
| Remove or use `int_olist` and processed bucket | provisioned, unused |
| CI: lint, `dbt parse`, DAG import | no automation yet |
| Add LICENSE | none present |
| Fill empty files: singular tests, macros, `ops/setup_gcp.sh`, `ops/validate_environment.sh` | placeholders only |

## Later
- Great Expectations checkpoints
- Incremental loads for a growing source
- Metabase dashboards on `mart_olist`
- Production Terraform backend in GCS
