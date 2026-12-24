# Infrastructure (Terraform)

Code in `infrastructure/terraform/`. Modules: `gcs`, `bigquery`, `iam`.

## Resources

| Module | Creates |
|---|---|
| `gcs` | Raw bucket (versioned, uniform access, → NEARLINE after 90 days) and processed bucket (→ NEARLINE after 30 days). `force_destroy = false` |
| `bigquery` | One dataset per entry in `bq_datasets`: `raw_olist`, `stg_olist`, `int_olist`, `mart_olist`. Contents deleted on destroy only when `environment = dev` |
| `iam` | Bindings for three pre-existing service accounts |

`int_olist` and the processed bucket are provisioned but unused by current code.

## IAM matrix

| Service account | Grants |
|---|---|
| `sa-pipeline-dev` | `storage.objectAdmin` on raw bucket; `bigquery.dataEditor` on `raw_olist`; project `bigquery.jobUser` |
| `sa-dbt-dev` | `dataViewer` on `raw_olist`; `dataEditor` on stg/int/mart; project `jobUser`, `metadataViewer` |
| `sa-metabase-dev` | `dataViewer` on `mart_olist`; project `jobUser` |

Service accounts are read with `data` sources, so create them first with `GCP_PROJECT_ID=<project> ./ops/setup_gcp.sh`. It also enables the APIs and lets your user impersonate the pipeline account.

## Usage
```bash
cd infrastructure/terraform
terraform init
terraform plan  -var-file=dev.tfvars
terraform apply -var-file=dev.tfvars
```
The provider impersonates the pipeline service account, so your user needs `roles/iam.serviceAccountTokenCreator` on it.

## State
Dev uses local state. The prod GCS backend block is commented out; enable it and migrate state before using `prod.tfvars`.

## Variables
`project_id`, `region` (default `asia-southeast1`), `environment`, `gcs_raw_bucket_name`, `gcs_processed_bucket_name`, `bq_datasets`.

## Outputs
Bucket URIs, dataset IDs, service account emails.
