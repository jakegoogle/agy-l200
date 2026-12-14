output "service_url" {
  description = "Deployed Cloud Run URL for MediTrack Care-Coordinator."
  value       = google_cloud_run_v2_service.meditrack_service.uri
}

output "secret_manager_secret_id" {
  description = "Secret Manager secret ID holding the Gemini API key."
  value       = google_secret_manager_secret.gemini_api_key.secret_id
}
