variable "project_id"   { type = string }
variable "region"       { type = string }
variable "environment"  { type = string }

variable "raw_bucket_name" {
  description = "Raw bucket name"
  type        = string
}

variable "processed_bucket_name" {
  description = "Processed bucket name"
  type        = string
}