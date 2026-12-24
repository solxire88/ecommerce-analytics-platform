# Grants roles to three service accounts that already exist.
# Each account gets only the access it needs. None gets Editor or Owner.

data "google_service_account" "pipeline" {
  account_id = "sa-pipeline-dev"
  project    = var.project_id
}

data "google_service_account" "dbt" {
  account_id = "sa-dbt-dev"
  project    = var.project_id
}

data "google_service_account" "metabase" {
  account_id = "sa-metabase-dev"
  project    = var.project_id
}

# Pipeline (Airflow): writes GCS raw and BigQuery raw_olist

# Read and write objects in the raw bucket
resource "google_storage_bucket_iam_member" "pipeline_gcs_raw" {
  bucket = var.raw_bucket_name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${data.google_service_account.pipeline.email}"
}

# Edit tables in raw_olist
resource "google_bigquery_dataset_iam_member" "pipeline_bq_raw" {
  project    = var.project_id
  dataset_id = "raw_olist"
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${data.google_service_account.pipeline.email}"

  depends_on = [var.bq_datasets]
}

# Run BigQuery jobs (project level)
resource "google_project_iam_member" "pipeline_bq_job" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${data.google_service_account.pipeline.email}"
}

# dbt: reads raw, writes staging, intermediate and mart

# Read raw_olist
resource "google_bigquery_dataset_iam_member" "dbt_bq_raw_read" {
  project    = var.project_id
  dataset_id = "raw_olist"
  role       = "roles/bigquery.dataViewer"
  member     = "serviceAccount:${data.google_service_account.dbt.email}"

  depends_on = [var.bq_datasets]
}

# Create and replace tables and views in these datasets
resource "google_bigquery_dataset_iam_member" "dbt_bq_transform" {
  for_each = toset(["stg_olist", "int_olist", "mart_olist"])

  project    = var.project_id
  dataset_id = each.key
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${data.google_service_account.dbt.email}"

  depends_on = [var.bq_datasets]
}

# Run queries and read schemas (project level)
resource "google_project_iam_member" "dbt_bq_job" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${data.google_service_account.dbt.email}"
}

resource "google_project_iam_member" "dbt_bq_metadata" {
  project = var.project_id
  role    = "roles/bigquery.metadataViewer"
  member  = "serviceAccount:${data.google_service_account.dbt.email}"
}

# Metabase: reads mart only

# Read mart_olist only, never raw or staging
resource "google_bigquery_dataset_iam_member" "metabase_bq_mart" {
  project    = var.project_id
  dataset_id = "mart_olist"
  role       = "roles/bigquery.dataViewer"
  member     = "serviceAccount:${data.google_service_account.metabase.email}"

  depends_on = [var.bq_datasets]
}

# Run queries (project level)
resource "google_project_iam_member" "metabase_bq_job" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${data.google_service_account.metabase.email}"
}