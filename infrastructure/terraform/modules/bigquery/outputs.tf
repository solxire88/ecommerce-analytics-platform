output "datasets"    { value = google_bigquery_dataset.layers }
output "dataset_ids" { value = keys(google_bigquery_dataset.layers) }