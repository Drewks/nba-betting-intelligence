# Artifact Registry, Least-Privilege Service Accounts, GitHub Actions OIDC (WIF),
# Secret Manager shells, Cloud Run v2 Worker & VPC Migration Job, and Billing Budget Alerts.

data "google_project" "current" {
  project_id = var.project_id
}

resource "google_artifact_registry_repository" "nba_intel" {
  location      = var.region
  repository_id = "nba-intel"
  description   = "Container images for NBA Betting Intelligence Cloud Run & Vertex AI jobs."
  format        = "DOCKER"

  cleanup_policies {
    id     = "keep-recent-images"
    action = "KEEP"
    most_recent_versions {
      keep_count = 10
    }
  }

  depends_on = [google_project_service.enabled]
}

# ----------------------------------------------------------------------------
# Service Accounts (strict separation of duties)
# ----------------------------------------------------------------------------

resource "google_service_account" "cloudrun_worker" {
  account_id   = "sa-cloudrun-worker"
  display_name = "NBA Cloud Run Worker (Ingestion, Inference, Settlement, Telegram)"
  depends_on   = [google_project_service.enabled]
}

resource "google_service_account" "cloudrun_migrate" {
  account_id   = "sa-cloudrun-migrate"
  display_name = "NBA Cloud Run DB Migration Job (VPC-attached Postgres 16 DDL & Parity)"
  depends_on   = [google_project_service.enabled]
}

resource "google_service_account" "vertex_trainer" {
  account_id   = "sa-vertex-trainer"
  display_name = "NBA Vertex AI GPU L4 Training & Pipeline Service Account"
  depends_on   = [google_project_service.enabled]
}

resource "google_service_account" "scheduler_invoker" {
  account_id   = "sa-scheduler-invoker"
  display_name = "Cloud Scheduler & Cloud Tasks OIDC Invoker for NBA Worker"
  depends_on   = [google_project_service.enabled]
}

resource "google_service_account" "github_oidc" {
  account_id   = "sa-github-oidc"
  display_name = "GitHub Actions OIDC Deployer & Bronze Relay"
  depends_on   = [google_project_service.enabled]
}

# ----------------------------------------------------------------------------
# Workload Identity Federation for GitHub Actions (zero static JSON keys)
# ----------------------------------------------------------------------------

resource "google_iam_workload_identity_pool" "github" {
  workload_identity_pool_id = "nba-github-pool"
  display_name              = "GitHub Actions OIDC Pool"
  depends_on                = [google_project_service.enabled]
}

resource "google_iam_workload_identity_pool_provider" "github" {
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id
  workload_identity_pool_provider_id = "github-oidc"
  display_name                       = "GitHub Actions OIDC Provider"

  attribute_mapping = {
    "google.subject"         = "assertion.sub"
    "attribute.repository"   = "assertion.repository"
    "attribute.ref"          = "assertion.ref"
    "attribute.workflow_ref" = "assertion.workflow_ref"
  }

  # Only the deploy workflow running on the protected default branch can exchange a GitHub OIDC token.
  # Checking the repository alone let a workflow_dispatch run from any feature branch (id-token: write)
  # obtain the deployer identity and change Cloud Run resources without the protected-branch review.
  attribute_condition = "assertion.repository == '${var.github_repository}' && assertion.ref == '${var.github_deploy_ref}' && assertion.workflow_ref == '${var.github_repository}/${var.github_deploy_workflow}@${var.github_deploy_ref}'"

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}

resource "google_service_account_iam_member" "github_wif_binding" {
  service_account_id = google_service_account.github_oidc.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.github.name}/attribute.repository/${var.github_repository}"
}

# ----------------------------------------------------------------------------
# Narrow IAM Roles
# ----------------------------------------------------------------------------

locals {
  worker_roles = toset([
    "roles/aiplatform.user",
    "roles/bigquery.dataEditor",
    "roles/bigquery.jobUser",
    "roles/cloudtasks.enqueuer",
    "roles/pubsub.publisher",
    "roles/logging.logWriter",
    "roles/monitoring.metricWriter",
  ])

  vertex_roles = toset([
    "roles/aiplatform.user",
    "roles/bigquery.dataEditor",
    "roles/bigquery.jobUser",
    "roles/logging.logWriter",
  ])

  github_roles = toset([
    "roles/artifactregistry.writer",
    "roles/run.developer",
    "roles/storage.objectCreator",
  ])
}

resource "google_project_iam_member" "worker_roles" {
  for_each = local.worker_roles
  project  = var.project_id
  role     = each.value
  member   = "serviceAccount:${google_service_account.cloudrun_worker.email}"
}

resource "google_project_iam_member" "vertex_roles" {
  for_each = local.vertex_roles
  project  = var.project_id
  role     = each.value
  member   = "serviceAccount:${google_service_account.vertex_trainer.email}"
}

resource "google_project_iam_member" "github_roles" {
  for_each = local.github_roles
  project  = var.project_id
  role     = each.value
  member   = "serviceAccount:${google_service_account.github_oidc.email}"
}

# Allow worker to enqueue OIDC Cloud Tasks acting as scheduler_invoker
resource "google_service_account_iam_member" "worker_acts_as_invoker" {
  service_account_id = google_service_account.scheduler_invoker.name
  role               = "roles/iam.serviceAccountUser"
  member             = "serviceAccount:${google_service_account.cloudrun_worker.email}"
}

# Allow GitHub Actions OIDC deployer to actAs Cloud Run worker & migration SAs during deploy
resource "google_service_account_iam_member" "github_acts_as_worker" {
  service_account_id = google_service_account.cloudrun_worker.name
  role               = "roles/iam.serviceAccountUser"
  member             = "serviceAccount:${google_service_account.github_oidc.email}"
}

resource "google_service_account_iam_member" "github_acts_as_migrate" {
  service_account_id = google_service_account.cloudrun_migrate.name
  role               = "roles/iam.serviceAccountUser"
  member             = "serviceAccount:${google_service_account.github_oidc.email}"
}

# Bucket-level IAM
resource "google_storage_bucket_iam_member" "worker_bronze_writer" {
  bucket = google_storage_bucket.bronze.name
  role   = "roles/storage.objectCreator"
  member = "serviceAccount:${google_service_account.cloudrun_worker.email}"
}

resource "google_storage_bucket_iam_member" "worker_bronze_reader" {
  bucket = google_storage_bucket.bronze.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${google_service_account.cloudrun_worker.email}"
}

resource "google_storage_bucket_iam_member" "worker_models_admin" {
  bucket = google_storage_bucket.models.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.cloudrun_worker.email}"
}

resource "google_storage_bucket_iam_member" "vertex_models_admin" {
  bucket = google_storage_bucket.models.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.vertex_trainer.email}"
}

resource "google_storage_bucket_iam_member" "migrate_bronze_reader" {
  bucket = google_storage_bucket.bronze.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${google_service_account.cloudrun_migrate.email}"
}

resource "google_project_iam_member" "migrate_log_writer" {
  project = var.project_id
  role    = "roles/logging.logWriter"
  member  = "serviceAccount:${google_service_account.cloudrun_migrate.email}"
}

# ----------------------------------------------------------------------------
# Secret Manager Shells (populated out-of-band; never committed to Git)
# ----------------------------------------------------------------------------

locals {
  external_secret_ids = toset([
    "the-odds-api-key",
    "telegram-bot-token",
    "telegram-chat-id",
  ])
}

resource "google_secret_manager_secret" "app_secrets" {
  for_each  = local.external_secret_ids
  secret_id = each.value

  replication {
    auto {}
  }

  depends_on = [google_project_service.enabled]
}

resource "google_secret_manager_secret_iam_member" "worker_secret_access" {
  for_each  = google_secret_manager_secret.app_secrets
  secret_id = each.value.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.cloudrun_worker.email}"
}

resource "google_secret_manager_secret_iam_member" "worker_pg_dsn_access" {
  secret_id = google_secret_manager_secret.postgres_dsn.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.cloudrun_worker.email}"
}

resource "google_secret_manager_secret_iam_member" "migrate_pg_dsn_access" {
  secret_id = google_secret_manager_secret.postgres_dsn.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.cloudrun_migrate.email}"
}

# ----------------------------------------------------------------------------
# Cloud Run v2 Worker Service & DB Migration Job (Direct VPC Egress = $0)
# ----------------------------------------------------------------------------

resource "google_cloud_run_v2_service" "nba_worker" {
  name                = "nba-worker"
  location            = var.region
  ingress             = "INGRESS_TRAFFIC_ALL"
  deletion_protection = false

  template {
    service_account = google_service_account.cloudrun_worker.email
    timeout         = "900s"

    scaling {
      min_instance_count = 0
      max_instance_count = 5
    }

    vpc_access {
      network_interfaces {
        network    = google_compute_network.vpc.id
        subnetwork = google_compute_subnetwork.run_subnet.id
      }
      egress = "PRIVATE_RANGES_ONLY"
    }

    containers {
      image = var.worker_image

      resources {
        limits = {
          cpu    = "2"
          memory = "2Gi"
        }
      }

      env {
        name  = "GCP_PROJECT_ID"
        value = var.project_id
      }
      env {
        name  = "GCP_REGION"
        value = var.region
      }
      env {
        name  = "GCS_BRONZE_BUCKET"
        value = google_storage_bucket.bronze.name
      }
      env {
        name  = "CLOUD_TASKS_QUEUE"
        value = google_cloud_tasks_queue.nba_game_windows.name
      }
      env {
        name  = "SIMULATION_ONLY"
        value = "true"
      }
      env {
        name = "POSTGRES_DSN"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.postgres_dsn.secret_id
            version = "latest"
          }
        }
      }
    }
  }

  depends_on = [
    google_project_service.enabled,
    google_secret_manager_secret_iam_member.worker_pg_dsn_access,
    google_secret_manager_secret_version.postgres_dsn_v1,
  ]
}

resource "google_cloud_run_v2_service_iam_member" "scheduler_can_invoke_worker" {
  name     = google_cloud_run_v2_service.nba_worker.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.scheduler_invoker.email}"
}

resource "google_cloud_run_v2_job" "nba_db_migrate" {
  name                = "nba-db-migrate"
  location            = var.region
  deletion_protection = false

  template {
    template {
      service_account = google_service_account.cloudrun_migrate.email
      timeout         = "1800s"
      max_retries     = 0

      vpc_access {
        network_interfaces {
          network    = google_compute_network.vpc.id
          subnetwork = google_compute_subnetwork.run_subnet.id
        }
        egress = "PRIVATE_RANGES_ONLY"
      }

      containers {
        image   = var.worker_image
        command = ["python", "scripts/migrate_sqlite_to_postgres.py"]

        resources {
          limits = {
            cpu    = "2"
            memory = "2Gi"
          }
        }

        env {
          name  = "GCS_BRONZE_BUCKET"
          value = google_storage_bucket.bronze.name
        }
        env {
          name = "POSTGRES_DSN"
          value_source {
            secret_key_ref {
              secret  = google_secret_manager_secret.postgres_dsn.secret_id
              version = "latest"
            }
          }
        }
      }
    }
  }

  depends_on = [
    google_project_service.enabled,
    google_secret_manager_secret_iam_member.migrate_pg_dsn_access,
    google_secret_manager_secret_version.postgres_dsn_v1,
  ]
}

# ----------------------------------------------------------------------------
# Optional Billing Credit Guardrail (50%, 80%, 100% monthly alerts)
# ----------------------------------------------------------------------------

resource "google_billing_budget" "nba_monthly_credits" {
  count           = var.billing_account_id != "" ? 1 : 0
  billing_account = var.billing_account_id
  display_name    = "NBA Betting Intelligence Monthly Credit Guardrail"

  budget_filter {
    projects = ["projects/${data.google_project.current.number}"]
  }

  amount {
    specified_amount {
      currency_code = "USD"
      units         = tostring(var.monthly_budget_usd)
    }
  }

  threshold_rules {
    threshold_percent = 0.50
  }
  threshold_rules {
    threshold_percent = 0.80
  }
  threshold_rules {
    threshold_percent = 1.00
  }

  depends_on = [google_project_service.enabled]
}
