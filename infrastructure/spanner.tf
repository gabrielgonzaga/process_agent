
variable "spanner_instance_id" {
  description = "The name of the Spanner instance."
  type        = string
  default     = "process-agent-instance"
}

variable "spanner_database_id" {
  description = "The name of the Spanner database."
  type        = string
  default     = "process-architecture"
}

resource "google_spanner_instance" "main" {
  name         = var.spanner_instance_id
  config       = "regional-${var.region}"
  display_name = "Process Agent Instance"
  num_nodes    = 1
  
  lifecycle {
    prevent_destroy = false
  }
}

resource "google_spanner_database" "database" {
  instance = google_spanner_instance.main.name
  name     = var.spanner_database_id
  deletion_protection = false # For easier cleanup in demo/dev
}
