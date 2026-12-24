# Two buckets: raw and processed.

# Raw bucket. Parquet files land at raw/olist/<table>/ingestion_date=<date>/<table>.parquet
resource "google_storage_bucket" "raw" {
  name          = var.raw_bucket_name
  project       = var.project_id
  location      = upper(var.region)   # GCS wants an uppercase region
  force_destroy = false               # cannot be deleted while it has objects

  # Access is controlled by IAM only
  uniform_bucket_level_access = true

  versioning {
    enabled = true   # keep old versions
  }

  # Move to cheaper NEARLINE storage after 90 days
  lifecycle_rule {
    action {
      type          = "SetStorageClass"
      storage_class = "NEARLINE"
    }
    condition {
      age = 90
    }
  }

  labels = {
    environment = var.environment
    zone        = "raw"
    managed_by  = "terraform"
  }
}

# Processed bucket. Not used by the pipeline code yet.
resource "google_storage_bucket" "processed" {
  name          = var.processed_bucket_name
  project       = var.project_id
  location      = upper(var.region)
  force_destroy = false

  uniform_bucket_level_access = true

  lifecycle_rule {
    action {
      type          = "SetStorageClass"
      storage_class = "NEARLINE"
    }
    condition {
      age = 30   # moves sooner than raw
    }
  }

  labels = {
    environment = var.environment
    zone        = "processed"
    managed_by  = "terraform"
  }
}