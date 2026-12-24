# ADR-005: Terraform impersonation

Status: accepted

## Context
Downloaded service-account keys are a leak risk.

## Decision
The Google provider impersonates the pipeline service account. Operators authenticate as themselves and need only the token-creator role.

## Consequences
- No long-lived key for infrastructure changes.
- Service accounts must exist before `terraform apply` (read via data sources, created manually).
- The pipeline itself still uses a key file in Docker for now.
