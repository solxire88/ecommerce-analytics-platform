# ADR-002: Parquet in GCS before BigQuery

Status: accepted

## Context
Postgres could load straight into BigQuery, but that skips a replayable copy of the data.

## Decision
Export each table to snappy Parquet in a Hive-partitioned path `raw/olist/<table>/ingestion_date=<date>/`, then run a BigQuery load job.

## Consequences
- Raw history is retained in object storage (versioned, tiered to NEARLINE).
- A failed load can be replayed without touching the source.
- Parquet preserves types, but timestamps arrive as epoch nanoseconds and need conversion in staging.
- One extra hop and one extra failure mode.
