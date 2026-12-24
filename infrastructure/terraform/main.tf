# Root module: wires the GCS, BigQuery and IAM modules.

terraform {
  required_version = ">= 1.6"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.0"
    }
  }

  # Dev keeps state in a local file.
  # For prod, enable this GCS backend.
  # backend "gcs" {
  #   bucket = "olist-terraform-state"
  #   prefix = "state/olist-platform"
  # }
}

provider "google" {
  project = var.project_id
  region  = var.region

  # Impersonate the service account, so no key file is needed
  impersonate_service_account = "sa-pipeline-dev@olist-platform.iam.gserviceaccount.com"
}

module "gcs" {
  source = "./modules/gcs"

  project_id            = var.project_id
  region                = var.region
  environment           = var.environment
  raw_bucket_name       = var.gcs_raw_bucket_name
  processed_bucket_name = var.gcs_processed_bucket_name
}

module "bigquery" {
  source = "./modules/bigquery"

  project_id  = var.project_id
  region      = var.region
  environment = var.environment
  dataset_ids = var.bq_datasets
}

# IAM waits for BigQuery so the datasets exist first
module "iam" {
  source = "./modules/iam"

  project_id      = var.project_id
  environment     = var.environment
  raw_bucket_name = var.gcs_raw_bucket_name
  bq_datasets     = module.bigquery.datasets

  depends_on = [module.bigquery]
}