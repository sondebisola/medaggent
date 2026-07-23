terraform {
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
  }
}

provider "google" {
  project = var.gcp_project
  region  = var.gcp_region
}

# Cloud Run Job -- runs to completion on each trigger, does not serve HTTP traffic.
resource "google_cloud_run_v2_job" "model_watcher_detector" {
  name     = "model-watcher-detector"
  location = var.gcp_region

  template {
    template {
      service_account = var.existing_service_account_email # platform-team-managed SA, not created here

      containers {
        image = var.container_image

        env {
          name  = "AZURE_SUBSCRIPTION_ID"
          value = var.azure_subscription_id
        }
        env {
          name  = "AZURE_RESOURCE_GROUP"
          value = var.azure_resource_group
        }
        env {
          name  = "AZURE_OPENAI_ACCOUNT_NAME"
          value = var.azure_openai_account_name
        }
        env {
          name  = "AZURE_CLIENT_ID"
          value = var.azure_client_id
        }
        env {
          name  = "AZURE_TENANT_ID"
          value = var.azure_tenant_id
        }
        env {
          name = "AZURE_CLIENT_SECRET"
          value_source {
            secret_key_ref {
              secret  = var.azure_client_secret_secret_id
              version = "latest"
            }
          }
        }
        env {
          name  = "BQ_PROJECT"
          value = var.gcp_project
        }
        env {
          name  = "CANDIDATE_MODEL_NAMES"
          value = "gpt-4o,gpt-4.1,o3,text-embedding-3-large"
        }
      }

      max_retries = 1
      timeout     = "600s"
    }
  }
}

# Scheduler trigger -- calls the Cloud Run Jobs API to start an execution.
resource "google_cloud_scheduler_job" "model_watcher_schedule" {
  name      = "model-watcher-detector-trigger"
  region    = var.gcp_region
  schedule  = var.schedule_cron
  time_zone = "America/Chicago"

  http_target {
    http_method = "POST"
    uri         = "https://${var.gcp_region}-run.googleapis.com/apis/run.googleapis.com/v1/namespaces/${var.gcp_project}/jobs/${google_cloud_run_v2_job.model_watcher_detector.name}:run"

    oauth_token {
      service_account_email = var.existing_service_account_email
    }
  }
}
