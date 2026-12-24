# Testing and quality

## In place

| Check | Where | Behaviour |
|---|---|---|
| Source row count | `postgres_to_gcs.py` | ±2% of expected, else fail |
| Load row count | `load_gcs_to_bq.py` | ≥ 98% of expected, else exit 1 |
| GCS file presence | `olist_ingestion` task `validate_gcs_files` | all 8 files exist for the date |
| BQ non-empty | `olist_load_bq` task `validate_bq_tables` | fails on zero rows |
| Staging tests | `_staging__models.yml` | `unique` / `not_null` on keys, `not_null` on status |
| Connectivity | `pipelines/check_connections.py --check postgres|gcs` | retries 3×, used by DAG pre-checks |

Run dbt tests: `cd transformation/dbt && dbt test`.

## Not yet in place
- dbt singular tests `assert_revenue_consistency` and `assert_orders_count_matches_raw` exist as empty files.
- Macros `cents_to_dollars`, `safe_divide` and the cohort analysis are empty files.
- Great Expectations checkpoints (placeholder files are empty).
- Python tests: `tests/test_bq_schema.py`, `tests/test_pipeline_e2e.py` and the DAG import test are empty.
- `order_reviews` has no staging model or tests.
- Core and serving models have no schema tests (relationships, accepted values).
- Expected row counts are hard-coded to the static Olist dataset.
