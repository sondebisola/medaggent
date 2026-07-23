variable "gcp_project" {
  description = "GCP project ID hosting the Cloud Run job and BigQuery ledger."
  type        = string
}

variable "gcp_region" {
  description = "GCP region for the Cloud Run job."
  type        = string
  default     = "us-central1"
}

variable "existing_service_account_email" {
  description = "Existing GCP service account (provisioned by the platform team) that the Cloud Run job runs as. This module does not create or modify IAM."
  type        = string
}

variable "container_image" {
  description = "Full image path for the detector container, e.g. us-central1-docker.pkg.dev/PROJECT/model-watcher/detector:latest"
  type        = string
}

variable "schedule_cron" {
  description = "Cron schedule for how often detection runs."
  type        = string
  default     = "0 8 * * *" # daily at 8am
}

variable "azure_subscription_id" {
  type = string
}

variable "azure_resource_group" {
  type = string
}

variable "azure_openai_account_name" {
  type = string
}

variable "azure_client_id" {
  description = "Client ID of the existing Azure service principal (platform team managed)."
  type        = string
}

variable "azure_tenant_id" {
  type = string
}

variable "azure_client_secret_secret_id" {
  description = "Name of the GCP Secret Manager secret holding the Azure service principal's client secret. Referenced, not created, by this module -- the platform team owns secret rotation."
  type        = string
}
