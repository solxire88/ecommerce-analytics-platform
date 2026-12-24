# Architecture decision records

| ADR | Decision |
|---|---|
| [001](ADR-001-layered-warehouse.md) | Layered warehouse: raw → staging → intermediate → marts |
| [002](ADR-002-parquet-via-gcs.md) | Land data as Parquet in GCS before BigQuery |
| [003](ADR-003-truncate-raw-loads.md) | `WRITE_TRUNCATE` for raw loads |
| [004](ADR-004-thin-dags.md) | Thin DAGs, logic in scripts and dbt |
| [005](ADR-005-terraform-impersonation.md) | Terraform via service-account impersonation |
| [006](ADR-006-python-over-airbyte.md) | Python scripts instead of Airbyte for ingestion |
