# ADR-003: WRITE_TRUNCATE for raw loads

Status: accepted

## Context
The source is a static dataset exported in full on every run. Appending would duplicate rows.

## Decision
Each load job replaces the raw table with the selected partition (`WRITE_TRUNCATE`). Reruns are idempotent.

## Consequences
- Safe to retry any run.
- BigQuery holds only the latest snapshot; history lives in GCS.
- Does not scale to large tables. A real incremental source would need merge or append with a watermark.
