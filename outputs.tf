output "detector_job_name" {
  description = "Name of the Cloud Run Job, used to manually trigger a run for testing: gcloud run jobs execute <name> --region <region>"
  value       = google_cloud_run_v2_job.model_watcher_detector.name
}

output "scheduler_job_name" {
  value = google_cloud_scheduler_job.model_watcher_schedule.name
}
