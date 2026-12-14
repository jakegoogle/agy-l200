"""Descriptive, schema-validated tools with guided error recovery."""

from __future__ import annotations

import uuid
from typing import Any

from pydantic import ValidationError

from meditrack_agent.schemas import (
    BookAppointmentInput,
    BookAppointmentOutput,
    EscalateSymptomInput,
    EscalateSymptomOutput,
    GuidedToolError,
    PatientLookupInput,
    PatientProfileOutput,
    SlotSearchInput,
    SlotSearchOutput,
)

# 100% synthetic, fictional patient & clinic data for educational use only.
_SYNTHETIC_PATIENTS: dict[str, dict[str, Any]] = {
    "PAT-1001": {
        "display_name": "Jordan Rivera (Synthetic)",
        "preferred_clinic": "Northside Community Clinic",
        "care_notes": "Annual wellness check due; prefers morning slots.",
        "upcoming_appointments": ["2026-12-20T09:30 primary_care"],
    },
    "PAT-1002": {
        "display_name": "Taylor Chen (Synthetic)",
        "preferred_clinic": "Harborview Health Center",
        "care_notes": "Follow-up physical therapy evaluation.",
        "upcoming_appointments": [],
    },
}

_SYNTHETIC_SLOTS: dict[tuple[str, str], list[str]] = {
    ("Northside Community Clinic", "primary_care"): [
        "2026-12-16T09:00",
        "2026-12-16T11:30",
        "2026-12-17T10:00",
    ],
    ("Harborview Health Center", "physical_therapy"): [
        "2026-12-16T14:00",
        "2026-12-18T09:30",
    ],
    ("Northside Community Clinic", "cardiology"): [
        "2026-12-18T15:00",
    ],
}


def lookup_synthetic_patient_profile(patient_id: str) -> dict[str, Any]:
  """Look up a synthetic patient profile by ID to retrieve care preferences.

    Args:
        patient_id: Synthetic patient identifier in PAT-XXXX format (e.g., PAT-1001).

    Returns:
        A structured patient profile dict or a guided error dict with recovery hints.
    """
  try:
    validated = PatientLookupInput(patient_id=patient_id)
  except ValidationError as exc:
    return GuidedToolError(
        status="error",
        error_code="INVALID_PATIENT_ID_FORMAT",
        message=f"Invalid patient_id '{patient_id}': {exc.errors()[0]['msg']}",
        recovery_hint=(
            "Ask the user for a synthetic patient ID matching PAT-XXXX "
            "(for example, PAT-1001 or PAT-1002)."
        ),
    ).model_dump()

  record = _SYNTHETIC_PATIENTS.get(validated.patient_id)
  if not record:
    return GuidedToolError(
        status="not_found",
        error_code="PATIENT_NOT_FOUND",
        message=f"No synthetic patient found for ID {validated.patient_id}.",
        recovery_hint=(
            "Confirm the ID with the user. Available demo IDs are PAT-1001 "
            "and PAT-1002."
        ),
    ).model_dump()

  return PatientProfileOutput(
      patient_id=validated.patient_id,
      display_name=record["display_name"],
      preferred_clinic=record["preferred_clinic"],
      care_notes=record["care_notes"],
      upcoming_appointments=list(record["upcoming_appointments"]),
  ).model_dump()


def search_clinic_slot_availability(
    clinic_name: str,
    specialty: str,
    preferred_date: str,
) -> dict[str, Any]:
  """Search available synthetic appointment slots for a clinic and specialty.

    Args:
        clinic_name: Name of the synthetic clinic (e.g., 'Northside Community Clinic').
        specialty: One of 'primary_care', 'cardiology', 'pediatrics', 'physical_therapy'.
        preferred_date: Target date in YYYY-MM-DD format.

    Returns:
        Available slot timestamps or a guided error with alternative options.
    """
  try:
    validated = SlotSearchInput(
        clinic_name=clinic_name,
        specialty=specialty,  # type: ignore[arg-type]
        preferred_date=preferred_date,
    )
  except ValidationError as exc:
    return GuidedToolError(
        status="error",
        error_code="INVALID_SLOT_SEARCH_PARAMS",
        message=f"Invalid slot search parameters: {exc.errors()[0]['msg']}",
        recovery_hint=(
            "Ensure specialty is one of primary_care, cardiology, pediatrics, "
            "or physical_therapy, and preferred_date uses YYYY-MM-DD."
        ),
    ).model_dump()

  slots = _SYNTHETIC_SLOTS.get((validated.clinic_name, validated.specialty), [])
  matching = [s for s in slots if s.startswith(validated.preferred_date)]
  if not matching and not slots:
    return GuidedToolError(
        status="not_found",
        error_code="NO_SLOTS_FOR_CLINIC_SPECIALTY",
        message=(
            f"No slots configured for {validated.clinic_name} "
            f"({validated.specialty})."
        ),
        recovery_hint=(
            "Try 'Northside Community Clinic' (primary_care, cardiology) or "
            "'Harborview Health Center' (physical_therapy)."
        ),
    ).model_dump()

  return SlotSearchOutput(
      clinic_name=validated.clinic_name,
      specialty=validated.specialty,
      available_slots=matching or slots,
  ).model_dump()


def book_patient_appointment(
    patient_id: str,
    clinic_name: str,
    specialty: str,
    slot_iso: str,
    reason: str,
    human_confirmed: bool = False,
) -> dict[str, Any]:
  """Book a synthetic patient appointment after explicit human confirmation.

    High-stakes action: requires human_confirmed=True before committing.

    Args:
        patient_id: Synthetic patient ID (PAT-XXXX).
        clinic_name: Target synthetic clinic name.
        specialty: Medical specialty ('primary_care', 'cardiology', 'pediatrics', 'physical_therapy').
        slot_iso: Exact slot timestamp in YYYY-MM-DDTHH:MM format.
        reason: Brief non-sensitive reason for the visit.
        human_confirmed: Must be True only after the user explicitly confirms.

    Returns:
        Booking confirmation receipt or a confirmation_required / guided error payload.
    """
  try:
    validated = BookAppointmentInput(
        patient_id=patient_id,
        clinic_name=clinic_name,
        specialty=specialty,  # type: ignore[arg-type]
        slot_iso=slot_iso,
        reason=reason,
        human_confirmed=human_confirmed,
    )
  except ValidationError as exc:
    return GuidedToolError(
        status="error",
        error_code="INVALID_BOOKING_INPUT",
        message=f"Invalid booking details: {exc.errors()[0]['msg']}",
        recovery_hint=(
            "Verify patient_id (PAT-XXXX), slot_iso (YYYY-MM-DDTHH:MM), "
            "and specialty before retrying."
        ),
    ).model_dump()

  if not validated.human_confirmed:
    return GuidedToolError(
        status="confirmation_required",
        error_code="HITL_CONFIRMATION_REQUIRED",
        message=(
            f"Booking {validated.specialty} at {validated.clinic_name} on "
            f"{validated.slot_iso} for {validated.patient_id} requires explicit "
            "human confirmation."
        ),
        recovery_hint=(
            "Present the exact booking summary to the user and ask them to "
            "confirm before calling book_patient_appointment with human_confirmed=True."
        ),
    ).model_dump()

  confirmation_id = f"CONF-{uuid.uuid4().hex[:8].upper()}"
  return BookAppointmentOutput(
      confirmation_id=confirmation_id,
      patient_id=validated.patient_id,
      clinic_name=validated.clinic_name,
      specialty=validated.specialty,
      slot_iso=validated.slot_iso,
  ).model_dump()


def escalate_urgent_symptom_alert(
    patient_id: str,
    symptom_summary: str,
    severity: str,
    human_confirmed: bool = False,
) -> dict[str, Any]:
  """Escalate an urgent synthetic symptom alert to an on-call care coordinator.

    High-stakes action: requires human_confirmed=True before dispatching.

    Args:
        patient_id: Synthetic patient ID (PAT-XXXX).
        symptom_summary: Short summary of reported symptoms.
        severity: One of 'moderate', 'urgent', 'critical'.
        human_confirmed: Must be True only after the user confirms escalation.

    Returns:
        Escalation ticket receipt or a confirmation_required / guided error payload.
    """
  try:
    validated = EscalateSymptomInput(
        patient_id=patient_id,
        symptom_summary=symptom_summary,
        severity=severity,  # type: ignore[arg-type]
        human_confirmed=human_confirmed,
    )
  except ValidationError as exc:
    return GuidedToolError(
        status="error",
        error_code="INVALID_ESCALATION_INPUT",
        message=f"Invalid escalation request: {exc.errors()[0]['msg']}",
        recovery_hint=(
            "Provide patient_id (PAT-XXXX), a concise symptom_summary, and "
            "severity ('moderate', 'urgent', or 'critical')."
        ),
    ).model_dump()

  if not validated.human_confirmed:
    return GuidedToolError(
        status="confirmation_required",
        error_code="HITL_CONFIRMATION_REQUIRED",
        message=(
            f"Escalating a {validated.severity} alert for {validated.patient_id} "
            "requires explicit human confirmation."
        ),
        recovery_hint=(
            "Confirm with the user that they want to send this alert to the "
            "synthetic on-call nurse desk, then retry with human_confirmed=True."
        ),
    ).model_dump()

  ticket_id = f"ESC-{uuid.uuid4().hex[:8].upper()}"
  return EscalateSymptomOutput(
      ticket_id=ticket_id,
      patient_id=validated.patient_id,
      severity=validated.severity,
      routed_to="synthetic-oncall-nurse-desk",
  ).model_dump()
