variable "project_id" {
  description = "Google Cloud Project ID backed by first-party GCP credits."
  type        = string
}

variable "region" {
  description = "Primary GCP region (single-region to keep intra-region egress at $0)."
  type        = string
  default     = "us-central1"
}

variable "github_repository" {
  description = "GitHub repository allowed to authenticate via Workload Identity Federation (owner/repo)."
  type        = string
  default     = "Drewks/nba-betting-intelligence"
}

variable "github_deploy_ref" {
  description = "Only GitHub Actions runs on this ref (the protected default branch) can obtain GCP credentials via Workload Identity Federation."
  type        = string
  default     = "refs/heads/main"
}

variable "github_deploy_workflow" {
  description = "Path of the only workflow allowed to obtain GCP credentials via Workload Identity Federation."
  type        = string
  default     = ".github/workflows/gcp_phase0_deploy.yml"
}

variable "cloud_sql_tier" {
  description = "Cloud SQL PostgreSQL 16 machine tier (e.g. db-g1-small ~$35/mo Zonal or db-custom-2-7680 for HA)."
  type        = string
  default     = "db-g1-small"
}

variable "cloud_sql_enable_ha" {
  description = "Set true for REGIONAL HA (~$180/mo) or false for ZONAL (~$35/mo)."
  type        = bool
  default     = false
}

variable "cloud_sql_disk_gb" {
  description = "Initial SSD disk size (GB) for Cloud SQL PostgreSQL 16 (auto-resize enabled)."
  type        = number
  default     = 20
}

variable "bronze_retention_days" {
  description = "Retention period in days for immutable GCS Bronze raw archive (default 10 years)."
  type        = number
  default     = 3650
}

variable "worker_image" {
  description = "Container image URI for Cloud Run worker and DB migration job."
  type        = string
  default     = "us-docker.pkg.dev/cloudrun/container/hello"
}

variable "billing_account_id" {
  description = "Optional GCP Billing Account ID (format XXXXXX-XXXXXX-XXXXXX) to attach budget alerts."
  type        = string
  default     = ""
}

variable "monthly_budget_usd" {
  description = "Monthly GCP credit burn ceiling (USD) for budget alert thresholds (50%, 80%, 100%)."
  type        = number
  default     = 300
}

variable "enable_cloud_scheduler_jobs" {
  description = "Keep false during initial bootstrap so Cloud Scheduler jobs stay paused until the real nba-worker image is deployed."
  type        = bool
  default     = false
}
