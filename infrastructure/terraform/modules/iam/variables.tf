variable "project_id"   { type = string }
variable "environment"  { type = string }

variable "raw_bucket_name" {
  description = "Raw bucket name"
  type        = string
}

variable "bq_datasets" {
  description = "Map of dataset id to dataset resource"
  type        = map(any)
}