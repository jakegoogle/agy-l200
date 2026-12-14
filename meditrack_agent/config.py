"""Configuration, model routing, and secure secret loading for MediTrack."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class ModelRoutingConfig:
  """Strategic model routing: Flash for fast intake/triage, Pro for complex care planning."""

  fast_model: str = "gemini-2.5-flash"
  planning_model: str = "gemini-2.5-pro"


MODEL_ROUTING = ModelRoutingConfig()


def load_secret_from_secret_manager(
    secret_name: str,
    project_id: str | None = None,
    version: str = "latest",
) -> str | None:
  """Fetch a secret from Google Cloud Secret Manager without hardcoding credentials.

    Returns None when running offline or without GCP project configuration so local
    development can fall back to environment variables injected at runtime.
    """
  resolved_project = project_id or os.getenv("GCP_PROJECT_ID")
  if not resolved_project:
    return None

  try:
    from google.cloud import secretmanager  # pylint: disable=import-outside-toplevel

    client = secretmanager.SecretManagerServiceClient()
    resource_name = (
        f"projects/{resolved_project}/secrets/{secret_name}/versions/{version}"
    )
    response = client.access_secret_version(request={"name": resource_name})
    return response.payload.data.decode("utf-8")
  except Exception:
    # Gracefully fall back to runtime environment variables in local dev/CI.
    return None


def resolve_api_key() -> str | None:
  """Resolve API key from Secret Manager first, then runtime environment."""
  secret_name = os.getenv("MEDITRACK_SECRET_NAME", "meditrack-gemini-api-key")
  secret_val = load_secret_from_secret_manager(secret_name=secret_name)
  if secret_val:
    return secret_val
  return os.getenv("GOOGLE_API_KEY")
