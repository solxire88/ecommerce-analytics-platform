# Dev values. Change the project id and bucket names to your own.

project_id                = "olist-platform"     
region                    = "asia-southeast1"
environment               = "dev"
gcs_raw_bucket_name       = "olist-raw-dev"         # must be globally unique
gcs_processed_bucket_name = "olist-processed-dev"   # must be globally unique
bq_datasets               = ["raw_olist", "stg_olist", "int_olist", "mart_olist"]