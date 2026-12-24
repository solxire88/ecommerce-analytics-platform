# Values printed after apply.

output "gcs_raw_bucket" {
  description = "GCS raw bucket URI"
  value       = "gs://${module.gcs.raw_bucket_name}"
}

output "gcs_processed_bucket" {
  description = "GCS processed bucket URI"
  value       = "gs://${module.gcs.processed_bucket_name}"
}

output "bigquery_datasets" {
  description = "BigQuery dataset ids created"
  value       = module.bigquery.dataset_ids
}

output "service_accounts" {
  description = "Service account emails"
  value = {
    pipeline = "sa-pipeline-dev@${var.project_id}.iam.gserviceaccount.com"
    dbt      = "sa-dbt-dev@${var.project_id}.iam.gserviceaccount.com"
    metabase = "sa-metabase-dev@${var.project_id}.iam.gserviceaccount.com"
  }
}