# Testing and quality

## Automated in CI (`.github/workflows/ci.yml`)

| Job | What it checks |
|---|---|
| `python` | `ruff` lint and `pytest tests` |
| `dags` | Installs Airflow 2.10.3 and runs `orchestration/airflow/tests`: every DAG imports, schedules and task order are right |
| `dbt` | `dbt deps` and `dbt parse`, so refs, sources, macros and YAML all resolve |
| `terraform` | `terraform fmt -check` and `terraform validate` |

Run locally: `make lint`, `make test`, `make dbt-parse`.

## Python tests (`tests/`)
- `test_assistant_*.py`: the text-to-SQL assistant (SQL guard, tools, agent, command line, browser page, evaluation) with a scripted model, so no LLM is needed. Skipped when its packages are not installed.
- `test_metabase_dashboard.py`: cards fit the grid, each query reads one existing mart, filters are declared and used.
- `test_table_lists.py`: the table list and expected row counts match between the two scripts, the SQL schema and the dbt sources.
- `test_postgres_to_gcs.py`: row-count tolerance (±2%), Parquet round trip, dry run does not touch GCS. Skipped when Google libraries are not installed.

## Runtime checks

| Check | Where | Behaviour |
|---|---|---|
| Source row count | `postgres_to_gcs.py` | ±2% of expected, else fail |
| Load row count | `load_gcs_to_bq.py` | ≥ 98% of expected, else exit 1 |
| GCS file presence | `olist_ingestion` task `validate_gcs_files` | all 8 files exist for the date |
| BQ non-empty | `olist_load_bq` task `validate_bq_tables` | fails on zero rows |
| Connectivity | `pipelines/check_connections.py --check postgres\|gcs` | retries 3×, used by DAG pre-checks |

## dbt tests
- Staging: `unique` / `not_null` on keys, `accepted_values` on order status and review score.
- Core: `unique` / `not_null` on keys, `relationships` from `fact_order_items`, `fact_payments` and `fact_reviews` to their parents.
- Serving: `accepted_values` on segments, seller status, payment type and order flags; `unique` / `not_null` on keys; `relationships` from items and payments to `mart_orders`.
- Singular tests in `transformation/dbt/tests`:
  - `assert_revenue_consistency`: order value equals price plus freight, and order totals equal the sum of their items.
  - `assert_orders_count_matches_raw`: order fact count equals raw order count.
  - `assert_payments_not_negative`.
  - `assert_dashboard_marts_reconcile`: the dashboard marts agree with the core facts and with each other.

Run: `make dbt-test`.

## Not covered
- No run against a live GCP project in CI (needs credentials).
- No data-quality framework beyond dbt tests (Great Expectations is on the roadmap).
- `dim_customer` is unique on `customer_id`, not on `customer_key` (`customer_unique_id`). `mart_customer_intelligence` is unique on `customer_key`.
- Expected row counts are hard-coded to the static Olist dataset.
