# NBA Lakehouse: GCS Bronze WORM Archive + Models Bucket + BigQuery Silver & Gold

resource "google_storage_bucket" "bronze" {
  name                        = "${var.project_id}-nba-bronze"
  location                    = var.region
  storage_class               = "STANDARD"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = false

  versioning {
    enabled = true
  }

  retention_policy {
    is_locked        = false # Lock permanently only after Phase 0 cutover verification
    retention_period = var.bronze_retention_days * 86400
  }

  lifecycle_rule {
    condition {
      age = 365
    }
    action {
      type          = "SetStorageClass"
      storage_class = "NEARLINE"
    }
  }

  labels = {
    project = "nba-betting-intelligence"
    layer   = "bronze-worm"
  }

  depends_on = [google_project_service.enabled]
}

resource "google_storage_bucket" "models" {
  name                        = "${var.project_id}-nba-models"
  location                    = var.region
  storage_class               = "STANDARD"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = false

  versioning {
    enabled = true
  }

  labels = {
    project = "nba-betting-intelligence"
    layer   = "vertex-artifacts"
  }

  depends_on = [google_project_service.enabled]
}

resource "google_bigquery_dataset" "nba_silver" {
  dataset_id    = "nba_silver"
  friendly_name = "NBA Silver Lakehouse (Normalized PBP Stints, Boxscores, Referees, Shot Zones, Odds)"
  location      = var.region

  labels = {
    project = "nba-betting-intelligence"
    layer   = "silver"
  }

  depends_on = [google_project_service.enabled]
}

resource "google_bigquery_dataset" "nba_gold" {
  dataset_id    = "nba_gold"
  friendly_name = "NBA Gold Feature Store (Strict Point-in-Time asof < tipoff)"
  location      = var.region

  labels = {
    project = "nba-betting-intelligence"
    layer   = "gold-pit"
  }

  depends_on = [google_project_service.enabled]
}
