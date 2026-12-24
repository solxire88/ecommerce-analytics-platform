# ADR-006: Python scripts over Airbyte

Status: accepted

## Context
The project first planned Airbyte for Postgres to GCS. For a small, static, single-source dataset it adds a heavy deployment.

## Decision
Ingestion is a ~200-line Python script. Airbyte placeholder files remain in the repo, empty.

## Consequences
- Fewer moving parts and simple local runs.
- Row-count validation is explicit in code.
- No connector catalog, CDC or UI. Revisit if more sources are added.
