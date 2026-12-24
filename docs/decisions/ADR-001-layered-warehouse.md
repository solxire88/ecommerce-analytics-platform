# ADR-001: Layered warehouse

Status: accepted

## Context
Raw source data has typos, epoch timestamps and normalized shapes unsuited to analysts. Mixing cleanup and business logic makes models hard to test.

## Decision
Four BigQuery datasets: `raw_olist` (as loaded), `stg_olist` (views: rename, cast, clean), `int_olist` (reserved), `mart_olist` (dimensional core and serving tables). Intermediate dbt models are ephemeral.

## Consequences
- Each layer has one job and can be tested alone.
- Staging as views costs no storage and is always fresh.
- Ephemeral intermediates leave `int_olist` empty; the dataset is provisioned for future materialized models.
- Serving marts sit beside the star schema in one dataset to keep BI permissions simple.
