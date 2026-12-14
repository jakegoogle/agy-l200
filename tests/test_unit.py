"""Deterministic unit tests for MediTrack tools, PII redaction, memory, and HITL."""

from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path
from types import SimpleNamespace

import pytest

from meditrack_agent.memory import PatientMemoryStore, schedule_memory_consolidation
from meditrack_agent.observability import StructuredJsonFormatter, redact_pii
from meditrack_agent.plugins import ObservabilityAndSafetyPlugin
from meditrack_agent.tools import (
    book_patient_appointment,
    escalate_urgent_symptom_alert,
    lookup_synthetic_patient_profile,
    search_clinic_slot_availability,
)


def test_lookup_patient_success() -> None:
  result = lookup_synthetic_patient_profile("PAT-1001")
  assert result["status"] == "ok"
  assert result["preferred_clinic"] == "Northside Community Clinic"


def test_lookup_patient_guided_error_on_bad_format() -> None:
  result = lookup_synthetic_patient_profile("1001")
  assert result["status"] == "error"
  assert result["error_code"] == "INVALID_PATIENT_ID_FORMAT"
  assert "PAT-XXXX" in result["recovery_hint"]


def test_search_clinic_slots_success() -> None:
  result = search_clinic_slot_availability(
      clinic_name="Northside Community Clinic",
      specialty="primary_care",
      preferred_date="2026-12-16",
  )
  assert result["status"] == "ok"
  assert "2026-12-16T09:00" in result["available_slots"]


def test_book_appointment_requires_hitl_confirmation() -> None:
  unconfirmed = book_patient_appointment(
      patient_id="PAT-1001",
      clinic_name="Northside Community Clinic",
      specialty="primary_care",
      slot_iso="2026-12-16T09:00",
      reason="Annual wellness check",
      human_confirmed=False,
  )
  assert unconfirmed["status"] == "confirmation_required"
  assert unconfirmed["error_code"] == "HITL_CONFIRMATION_REQUIRED"

  confirmed = book_patient_appointment(
      patient_id="PAT-1001",
      clinic_name="Northside Community Clinic",
      specialty="primary_care",
      slot_iso="2026-12-16T09:00",
      reason="Annual wellness check",
      human_confirmed=True,
  )
  assert confirmed["status"] == "confirmed"
  assert confirmed["confirmation_id"].startswith("CONF-")


def test_escalate_symptom_requires_hitl_confirmation() -> None:
  unconfirmed = escalate_urgent_symptom_alert(
      patient_id="PAT-1002",
      symptom_summary="Persistent dizziness since morning",
      severity="urgent",
      human_confirmed=False,
  )
  assert unconfirmed["status"] == "confirmation_required"


def test_pii_redaction_in_structured_logs() -> None:
  raw = "Patient SSN 123-45-6789 phone 555-234-5678 email test@example.com"
  scrubbed = redact_pii(raw)
  assert "123-45-6789" not in scrubbed
  assert "555-234-5678" not in scrubbed
  assert "test@example.com" not in scrubbed
  assert "[REDACTED_SSN]" in scrubbed
  assert "[REDACTED_PHONE]" in scrubbed
  assert "[REDACTED_EMAIL]" in scrubbed

  formatter = StructuredJsonFormatter()
  record = logging.LogRecord(
      name="meditrack.test",
      level=logging.INFO,
      pathname=__file__,
      lineno=1,
      msg=raw,
      args=(),
      exc_info=None,
  )
  parsed = json.loads(formatter.format(record))
  assert "[REDACTED_SSN]" in parsed["message"]


@pytest.mark.asyncio
async def test_plugin_intent_outcome_and_hitl_gate() -> None:
  plugin = ObservabilityAndSafetyPlugin()
  fake_tool = SimpleNamespace(name="book_patient_appointment")

  blocked = await plugin.before_tool_callback(
      tool=fake_tool,
      tool_args={"patient_id": "PAT-1001", "human_confirmed": False},
      tool_context=None,
  )
  assert blocked is not None
  assert blocked["error_code"] == "HITL_PLUGIN_CONFIRMATION_REQUIRED"

  allowed = await plugin.before_tool_callback(
      tool=fake_tool,
      tool_args={"patient_id": "PAT-1001", "human_confirmed": True},
      tool_context=None,
  )
  assert allowed is None

  after = await plugin.after_tool_callback(
      tool=fake_tool,
      tool_args={"patient_id": "PAT-1001", "human_confirmed": True},
      tool_context=None,
      result={"status": "confirmed", "confirmation_id": "CONF-12345678"},
  )
  assert after is None


@pytest.mark.asyncio
async def test_persistent_memory_and_async_consolidation(tmp_path: Path) -> None:
  db_file = tmp_path / "test_memory.db"
  store = PatientMemoryStore(db_path=str(db_file))
  task = schedule_memory_consolidation(
      store=store,
      session_id="sess-001",
      raw_notes="Patient PAT-1001 prefers morning slots. Email: user@example.com",
      patient_id="PAT-1001",
  )
  await task

  saved = store.get_memory("sess-001")
  assert saved is not None
  assert saved["patient_id"] == "PAT-1001"
  assert "[REDACTED_EMAIL]" in saved["summary"]
