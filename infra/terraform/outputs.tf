output "project_id" {
  value = var.project_id
}

output "region" {
  value = var.region
}

output "bronze_bucket_name" {
  value = google_storage_bucket.bronze.name
}

output "models_bucket_name" {
  value = google_storage_bucket.models.name
}

output "bigquery_silver_dataset" {
  value = google_bigquery_dataset.nba_silver.dataset_id
}

output "bigquery_gold_dataset" {
  value = google_bigquery_dataset.nba_gold.dataset_id
}

output "cloud_sql_instance_connection_name" {
  value = google_sql_database_instance.nba_postgres.connection_name
}

output "cloud_sql_private_ip" {
  value = google_sql_database_instance.nba_postgres.private_ip_address
}

output "cloud_tasks_queue_id" {
  value = google_cloud_tasks_queue.nba_game_windows.id
}

output "cloud_run_worker_url" {
  value = google_cloud_run_v2_service.nba_worker.uri
}

output "cloud_run_migrate_job_name" {
  value = google_cloud_run_v2_job.nba_db_migrate.name
}

output "artifact_registry_repo_url" {
  value = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.nba_intel.repository_id}"
}

output "github_wif_provider_name" {
  description = "Pass to google-github-actions/auth workload_identity_provider."
  value       = google_iam_workload_identity_pool_provider.github.name
}

output "github_oidc_service_account_email" {
  description = "Pass to google-github-actions/auth service_account."
  value       = google_service_account.github_oidc.email
}
