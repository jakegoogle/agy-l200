variable "project_id" {
  description = "GCP project ID for deploying MediTrack Care-Coordinator."
  type        = string
}

variable "region" {
  description = "GCP region for Cloud Run and Secret Manager."
  type        = string
  default     = "us-central1"
}

variable "container_image" {
  description = "Container image URI for the ADK service."
  type        = string
}
