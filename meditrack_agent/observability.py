"""Structured JSON logging, PII redaction, and OpenTelemetry tracing."""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from typing import Any

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter

_PII_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[REDACTED_SSN]"),
    (
        re.compile(r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b"),
        "[REDACTED_PHONE]",
    ),
    (
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        "[REDACTED_EMAIL]",
    ),
    (
        re.compile(
            r"\b(?:DOB|dob|birth(?:date)?)\s*[:=]\s*\d{4}-\d{2}-\d{2}\b"
        ),
        "DOB:[REDACTED_DOB]",
    ),
)


def redact_pii(value: Any) -> Any:
  """Recursively scrub sensitive PII patterns from strings, dicts, and lists."""
  if isinstance(value, str):
    scrubbed = value
    for pattern, replacement in _PII_PATTERNS:
      scrubbed = pattern.sub(replacement, scrubbed)
    return scrubbed
  if isinstance(value, dict):
    return {k: redact_pii(v) for k, v in value.items()}
  if isinstance(value, list):
    return [redact_pii(item) for item in value]
  return value


class StructuredJsonFormatter(logging.Formatter):
  """Formats log records as single-line JSON with automatic PII redaction."""

  def format(self, record: logging.LogRecord) -> str:
    payload: dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "level": record.levelname,
        "logger": record.name,
        "message": redact_pii(record.getMessage()),
    }
    extra_fields = getattr(record, "extra_fields", None)
    if isinstance(extra_fields, dict):
      payload["fields"] = redact_pii(extra_fields)
    if record.exc_info:
      payload["exception"] = redact_pii(self.formatException(record.exc_info))
    return json.dumps(payload, default=str)


def get_structured_logger(name: str = "meditrack") -> logging.Logger:
  """Return a logger configured with StructuredJsonFormatter."""
  logger = logging.getLogger(name)
  if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(StructuredJsonFormatter())
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
  return logger


def configure_tracing(service_name: str = "meditrack-care-coordinator") -> trace.Tracer:
  """Initialize an OpenTelemetry TracerProvider and return a service tracer."""
  current_provider = trace.get_tracer_provider()
  if not isinstance(current_provider, TracerProvider):
    provider = TracerProvider(
        resource=Resource.create({"service.name": service_name})
    )
    provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
    trace.set_tracer_provider(provider)
  return trace.get_tracer(service_name)
