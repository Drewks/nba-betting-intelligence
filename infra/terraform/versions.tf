terraform {
  required_version = ">= 1.8.0"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.10"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }

  # After bootstrapping the remote state bucket, uncomment and run `terraform init -migrate-state`:
  # backend "gcs" {
  #   bucket = "<PROJECT_ID>-nba-tfstate"
  #   prefix = "phase0/us-central1"
  # }
}

provider "google" {
  project = var.project_id
  region  = var.region
}
