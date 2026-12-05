# Cloud SQL PostgreSQL 16 (Private IP only — zero public IPv4 charges).
# DDL & migrations run via VPC-attached Cloud Run Job `nba-db-migrate`.

resource "random_password" "postgres_app_password" {
  length           = 32
  special          = true
  override_special = "-_."
}

resource "google_sql_database_instance" "nba_postgres" {
  name                = "nba-intel-pg16"
  database_version    = "POSTGRES_16"
  region              = var.region
  deletion_protection = true

  settings {
    tier              = var.cloud_sql_tier
    availability_type = var.cloud_sql_enable_ha ? "REGIONAL" : "ZONAL"
    disk_type         = "PD_SSD"
    disk_size         = var.cloud_sql_disk_gb
    disk_autoresize   = true

    ip_configuration {
      ipv4_enabled                                  = false
      private_network                               = google_compute_network.vpc.id
      enable_private_path_for_google_cloud_services = true
      ssl_mode                                      = "ENCRYPTED_ONLY"
    }

    backup_configuration {
      enabled                        = true
      start_time                     = "04:00"
      point_in_time_recovery_enabled = true
      transaction_log_retention_days = 7

      backup_retention_settings {
        retained_backups = 30
        retention_unit   = "COUNT"
      }
    }

    database_flags {
      name  = "log_min_duration_statement"
      value = "1000"
    }

    user_labels = {
      project = "nba-betting-intelligence"
      engine  = "postgres16"
    }
  }

  depends_on = [google_service_networking_connection.private_vpc_connection]
}

resource "google_sql_database" "nba_intelligence" {
  name     = "nba_intelligence"
  instance = google_sql_database_instance.nba_postgres.name
}

resource "google_sql_user" "nba_app" {
  name     = "nba_app"
  instance = google_sql_database_instance.nba_postgres.name
  password = random_password.postgres_app_password.result
}

resource "google_secret_manager_secret" "postgres_dsn" {
  secret_id = "nba-postgres-dsn"

  replication {
    auto {}
  }

  depends_on = [google_project_service.enabled]
}

resource "google_secret_manager_secret_version" "postgres_dsn_v1" {
  secret = google_secret_manager_secret.postgres_dsn.id
  secret_data = format(
    "postgresql://%s:%s@%s:5432/%s?sslmode=require",
    google_sql_user.nba_app.name,
    urlencode(random_password.postgres_app_password.result),
    google_sql_database_instance.nba_postgres.private_ip_address,
    google_sql_database.nba_intelligence.name,
  )
}
