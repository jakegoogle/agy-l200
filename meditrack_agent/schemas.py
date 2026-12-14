"""Strict Pydantic v2 schemas for MediTrack tools and structured responses."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


class GuidedToolError(BaseModel):
  """Structured error payload with actionable recovery guidance for the LLM."""

  status: Literal["error", "not_found", "confirmation_required", "blocked"]
  error_code: str = Field(
      ..., description="Machine-readable error identifier."
  )
  message: str = Field(..., description="Human-readable summary of what failed.")
  recovery_hint: str = Field(
      ...,
      description=(
          "Specific next step the agent should take or ask the user to recover."
      ),
  )


class PatientLookupInput(BaseModel):
  """Validated input for looking up a synthetic patient profile."""

  patient_id: str = Field(
      ...,
      pattern=r"^PAT-\d{4}$",
      description="Synthetic patient ID in PAT-XXXX format (e.g., PAT-1001).",
  )


class PatientProfileOutput(BaseModel):
  """Structured synthetic patient profile."""

  status: Literal["ok"] = "ok"
  patient_id: str
  display_name: str
  preferred_clinic: str
  care_notes: str
  upcoming_appointments: list[str]


class SlotSearchInput(BaseModel):
  """Validated input for searching clinic appointment slots."""

  clinic_name: str = Field(
      ..., min_length=2, description="Synthetic clinic name."
  )
  specialty: Literal[
      "primary_care", "cardiology", "pediatrics", "physical_therapy"
  ] = Field(..., description="Requested medical specialty.")
  preferred_date: str = Field(
      ...,
      pattern=r"^\d{4}-\d{2}-\d{2}$",
      description="Preferred appointment date in YYYY-MM-DD format.",
  )


class SlotSearchOutput(BaseModel):
  """Available appointment slots returned to the planner."""

  status: Literal["ok"] = "ok"
  clinic_name: str
  specialty: str
  available_slots: list[str]


class BookAppointmentInput(BaseModel):
  """Validated input for booking a synthetic patient appointment."""

  patient_id: str = Field(..., pattern=r"^PAT-\d{4}$")
  clinic_name: str = Field(..., min_length=2)
  specialty: Literal[
      "primary_care", "cardiology", "pediatrics", "physical_therapy"
  ]
  slot_iso: str = Field(
      ...,
      pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$",
      description="Exact slot timestamp in YYYY-MM-DDTHH:MM format.",
  )
  reason: str = Field(..., min_length=3, max_length=200)
  human_confirmed: bool = Field(
      default=False,
      description=(
          "Must be True only after the user explicitly confirms the booking"
          " details."
      ),
  )


class BookAppointmentOutput(BaseModel):
  """Confirmed booking receipt."""

  status: Literal["confirmed"] = "confirmed"
  confirmation_id: str
  patient_id: str
  clinic_name: str
  specialty: str
  slot_iso: str


class EscalateSymptomInput(BaseModel):
  """Validated input for escalating urgent synthetic symptom alerts."""

  patient_id: str = Field(..., pattern=r"^PAT-\d{4}$")
  symptom_summary: str = Field(..., min_length=5, max_length=300)
  severity: Literal["moderate", "urgent", "critical"]
  human_confirmed: bool = Field(
      default=False,
      description=(
          "Must be True only after the user/clinician confirms escalating this"
          " alert."
      ),
  )


class EscalateSymptomOutput(BaseModel):
  """Confirmed escalation ticket."""

  status: Literal["escalated"] = "escalated"
  ticket_id: str
  patient_id: str
  severity: str
  routed_to: str
