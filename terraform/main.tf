terraform {
  required_version = ">= 1.5.0"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.30"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

resource "google_service_account" "meditrack_sa" {
  account_id   = "meditrack-agent-sa"
  display_name = "MediTrack Care-Coordinator Runtime Service Account"
}

resource "google_secret_manager_secret" "gemini_api_key" {
  secret_id = "meditrack-gemini-api-key"

  replication {
    auto {}
  }
}

resource "google_secret_manager_secret_iam_member" "sa_secret_accessor" {
  secret_id = google_secret_manager_secret.gemini_api_key.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.meditrack_sa.email}"
}

resource "google_cloud_run_v2_service" "meditrack_service" {
  name     = "meditrack-care-coordinator"
  location = var.region

  template {
    service_account = google_service_account.meditrack_sa.email

    containers {
      image = var.container_image

      env {
        name  = "GCP_PROJECT_ID"
        value = var.project_id
      }

      env {
        name  = "MEDITRACK_SECRET_NAME"
        value = google_secret_manager_secret.gemini_api_key.secret_id
      }
    }
  }
}
