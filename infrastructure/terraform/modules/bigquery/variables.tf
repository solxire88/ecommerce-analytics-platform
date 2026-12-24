variable "project_id"   { type = string }
variable "region"       { type = string }
variable "environment"  { type = string }
variable "dataset_ids"  {
  type        = list(string)
  description = "BigQuery dataset ids"
}