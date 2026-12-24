# ADR-004: Thin DAGs

Status: accepted

## Context
Heavy logic inside DAG files is hard to test and ties business code to Airflow.

## Decision
DAGs only orchestrate: `BashOperator` calls scripts in `pipelines/` and dbt commands. A master DAG triggers three child DAGs in sequence and waits for each.

## Consequences
- Scripts run identically from a shell, CI or Airflow.
- Child DAGs can be triggered alone for partial recovery.
- Task logs are bash output rather than structured task results.
- Airflow does not see per-table task granularity.
