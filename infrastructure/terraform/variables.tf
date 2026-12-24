# Inputs that change per environment. Defaults are for dev.

variable "project_id" {
  description = "GCP Project ID"
  type        = string
}

variable "region" {
  description = "GCP region for all resources"
  type        = string
  default     = "asia-southeast1"
}

variable "environment" {
  description = "Environment label: dev / prod"
  type        = string
  default     = "dev"
}

variable "gcs_raw_bucket_name" {
  description = "Raw bucket name (must be globally unique)"
  type        = string
}

variable "gcs_processed_bucket_name" {
  description = "Processed bucket name"
  type        = string
}

variable "bq_datasets" {
  description = "BigQuery dataset ids to create"
  type        = list(string)
  default     = ["raw_olist", "stg_olist", "int_olist", "mart_olist"]
}