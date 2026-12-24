# One dataset per name in dataset_ids (raw, staging, intermediate, mart).

resource "google_bigquery_dataset" "layers" {
  for_each   = toset(var.dataset_ids)

  project    = var.project_id
  dataset_id = each.key
  location   = var.region

  description = "Dataset ${each.key} — managed by Terraform | env: ${var.environment}"

  # Tables never expire
  default_table_expiration_ms = null

  labels = {
    environment = var.environment
    layer       = each.key
    managed_by  = "terraform"
  }

  # In dev, destroy also deletes the tables
  delete_contents_on_destroy = var.environment == "dev" ? true : false
}