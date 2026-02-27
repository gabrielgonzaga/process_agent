variable "google_redirect_uri" {
  description = "Google Redirect URI for OAuth. Usually https://<cloud-run-url>/"
  type        = string
  default     = ""
}

# Service Account for Cloud Run
resource "google_service_account" "cloudrun_sa" {
  account_id   = "process-visualizer-sa"
  display_name = "Process Visualizer Cloud Run SA"
}

# Grant Spanner access to the SA
resource "google_project_iam_member" "spanner_access" {
  project = var.project_id
  role    = "roles/spanner.databaseUser"
  member  = "serviceAccount:${google_service_account.cloudrun_sa.email}"
}

# Grant Secret Manager Secret Accessor to the SA
resource "google_project_iam_member" "secret_accessor" {
  project = var.project_id
  role    = "roles/secretmanager.secretAccessor"
  member  = "serviceAccount:${google_service_account.cloudrun_sa.email}"
}

resource "google_cloud_run_v2_service" "visualizer" {
  name     = "process-flow-visualizer"
  location = var.region

  template {
    service_account = google_service_account.cloudrun_sa.email

    containers {
      image = "us-docker.pkg.dev/cloudrun/container/hello" # Placeholder to be updated by CI/CD
      
      env {
        name  = "USE_LOCAL_DB"
        value = "false"
      }
      env {
        name  = "GOOGLE_CLOUD_PROJECT"
        value = var.project_id
      }
      env {
        name  = "SPANNER_INSTANCE"
        value = var.spanner_instance_id
      }
      env {
        name  = "SPANNER_DATABASE"
        value = var.spanner_database_id
      }
      env {
        name  = "GOOGLE_REDIRECT_URI"
        value = var.google_redirect_uri
      }

      ports {
        container_port = 8080
      }
    }
  }

  lifecycle {
    ignore_changes = [
      template[0].containers[0].image,
    ]
  }
}

output "visualizer_cloud_run_url" {
  value       = google_cloud_run_v2_service.visualizer.uri
  description = "The deployed URL of the Process Flow Visualizer."
}
