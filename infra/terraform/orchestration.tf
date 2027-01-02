# Exact per-game orchestration: Cloud Tasks + Pub/Sub (with DLQ) + Cloud Scheduler.
# Replaces GitHub Actions cron lag (1h-4h16m) and 5.4h closing_capture.yml polling loops.

resource "google_cloud_tasks_queue" "nba_game_windows" {
  name     = "nba-game-windows"
  location = var.region

  rate_limits {
    max_dispatches_per_second = 5
    max_concurrent_dispatches = 10
  }

  retry_config {
    max_attempts       = 5
    min_backoff        = "10s"
    max_backoff        = "300s"
    max_doublings      = 4
    max_retry_duration = "900s"
  }

  depends_on = [google_project_service.enabled]
}

resource "google_pubsub_topic" "ingestion_events" {
  name       = "nba-ingestion-events"
  depends_on = [google_project_service.enabled]
}

resource "google_pubsub_topic" "model_triggers" {
  name       = "nba-model-triggers"
  depends_on = [google_project_service.enabled]
}

resource "google_pubsub_topic" "alerts_dlq" {
  name       = "nba-alerts-dlq"
  depends_on = [google_project_service.enabled]
}

resource "google_pubsub_subscription" "alerts_dlq_pull" {
  name                       = "nba-alerts-dlq-sub"
  topic                      = google_pubsub_topic.alerts_dlq.id
  message_retention_duration = "604800s" # 7 days
}

resource "google_pubsub_topic_iam_member" "pubsub_sa_dlq_publisher" {
  topic  = google_pubsub_topic.alerts_dlq.id
  role   = "roles/pubsub.publisher"
  member = "serviceAccount:service-${data.google_project.current.number}@gcp-sa-pubsub.iam.gserviceaccount.com"
}

resource "google_pubsub_subscription" "ingestion_worker_sub" {
  name                 = "nba-ingestion-events-sub"
  topic                = google_pubsub_topic.ingestion_events.id
  ack_deadline_seconds = 60

  dead_letter_policy {
    dead_letter_topic     = google_pubsub_topic.alerts_dlq.id
    max_delivery_attempts = 5
  }

  retry_policy {
    minimum_backoff = "10s"
    maximum_backoff = "300s"
  }

  depends_on = [google_pubsub_topic_iam_member.pubsub_sa_dlq_publisher]
}

resource "google_pubsub_subscription_iam_member" "pubsub_sa_ingestion_subscriber" {
  subscription = google_pubsub_subscription.ingestion_worker_sub.id
  role         = "roles/pubsub.subscriber"
  member       = "serviceAccount:service-${data.google_project.current.number}@gcp-sa-pubsub.iam.gserviceaccount.com"
}

resource "google_cloud_scheduler_job" "daily_discovery" {
  name        = "nba-daily-discovery"
  description = "14:00 UTC (9:00 AM ET): discover NBA slate, fetch official referees, schedule per-game Cloud Tasks windows."
  region      = var.region
  schedule    = "0 14 * * *"
  time_zone   = "Etc/UTC"
  paused      = !var.enable_cloud_scheduler_jobs

  http_target {
    http_method = "POST"
    uri         = "${google_cloud_run_v2_service.nba_worker.uri}/tasks/daily-discovery"
    body        = base64encode(jsonencode({ cycle = "daily_discovery" }))
    headers = {
      "Content-Type" = "application/json"
    }
    oidc_token {
      service_account_email = google_service_account.scheduler_invoker.email
      audience              = google_cloud_run_v2_service.nba_worker.uri
    }
  }

  depends_on = [google_project_service.enabled, google_cloud_run_v2_service_iam_member.scheduler_can_invoke_worker]
}

resource "google_cloud_scheduler_job" "nightly_settlement" {
  name        = "nba-nightly-settlement"
  description = "09:00 UTC: settle completed NBA games, capture final boxscores, audit bankroll & CLV parity."
  region      = var.region
  schedule    = "0 9 * * *"
  time_zone   = "Etc/UTC"
  paused      = !var.enable_cloud_scheduler_jobs

  http_target {
    http_method = "POST"
    uri         = "${google_cloud_run_v2_service.nba_worker.uri}/tasks/nightly-settlement"
    body        = base64encode(jsonencode({ cycle = "nightly_settlement" }))
    headers = {
      "Content-Type" = "application/json"
    }
    oidc_token {
      service_account_email = google_service_account.scheduler_invoker.email
      audience              = google_cloud_run_v2_service.nba_worker.uri
    }
  }

  depends_on = [google_project_service.enabled, google_cloud_run_v2_service_iam_member.scheduler_can_invoke_worker]
}

resource "google_cloud_scheduler_job" "weekly_gpu_retrain" {
  name        = "nba-weekly-gpu-retrain"
  description = "Mondays 08:00 UTC: trigger Vertex AI GPU L4 Stint-RAPM & Props walk-forward training pipeline."
  region      = var.region
  schedule    = "0 8 * * 1"
  time_zone   = "Etc/UTC"
  paused      = !var.enable_cloud_scheduler_jobs

  http_target {
    http_method = "POST"
    uri         = "${google_cloud_run_v2_service.nba_worker.uri}/tasks/weekly-retrain"
    body        = base64encode(jsonencode({ cycle = "weekly_gpu_retrain" }))
    headers = {
      "Content-Type" = "application/json"
    }
    oidc_token {
      service_account_email = google_service_account.scheduler_invoker.email
      audience              = google_cloud_run_v2_service.nba_worker.uri
    }
  }

  depends_on = [google_project_service.enabled, google_cloud_run_v2_service_iam_member.scheduler_can_invoke_worker]
}
