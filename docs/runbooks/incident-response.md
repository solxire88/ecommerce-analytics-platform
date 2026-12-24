# Incident response

Triage by symptom.

| Symptom | Likely cause | Action |
|---|---|---|
| `check_postgres_connection` fails | Source container down, wrong host/port/credentials | `docker compose ps`; check `POSTGRES_*` in `.env`; inside Docker the host is the service name, outside use port 5433 |
| `check_gcs_connection` fails | Missing or wrong key, bucket name mismatch | Verify `GOOGLE_APPLICATION_CREDENTIALS` path in container and `GCS_BUCKET_RAW` |
| Ingestion: row count mismatch | Source partly loaded | Reload CSVs into Postgres, compare with `EXPECTED_ROWS` |
| `validate_gcs_files` lists missing files | Ingestion wrote a different date | Re-run ingestion with the same `--date` |
| Load: `403` or access denied | Service account lacks role | Re-apply Terraform IAM; check account used |
| Load: row count below 98% | Partial or wrong partition | Verify the partition in GCS, rerun load |
| `validate_bq_tables` fails | Empty raw table | Re-run load for that table |
| dbt: dataset not found | Terraform not applied | Apply infra, confirm datasets exist |
| dbt: timestamp values look like 1970 | Staging conversion bypassed | Check epoch conversion in the staging model |
| Duplicate keys in staging tests | Raw table loaded twice or source duplicates | Confirm `WRITE_TRUNCATE` ran; inspect source |

## Escalation checklist
1. Capture the failing task log and run date.
2. Note the last successful run.
3. Check whether the failure is in source, GCS, raw load or dbt.
4. Follow [pipeline recovery](pipeline-recovery.md).
