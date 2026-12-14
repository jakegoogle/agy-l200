"""Multi-agent ADK orchestration and App configuration for MediTrack."""

from __future__ import annotations

from google.adk.agents import LlmAgent
from google.adk.apps.app import App, EventsCompactionConfig

from meditrack_agent.config import MODEL_ROUTING
from meditrack_agent.plugins import ObservabilityAndSafetyPlugin
from meditrack_agent.tools import (
    book_patient_appointment,
    escalate_urgent_symptom_alert,
    lookup_synthetic_patient_profile,
    search_clinic_slot_availability,
)

COORDINATOR_CONSTITUTION = """
You are MediTrack Care-Coordinator, a synthetic healthcare intake and scheduling assistant.
CONSTITUTION & GUARDRAILS:
1. Synthetic Scope: You operate strictly on synthetic demo patients (PAT-1001, PAT-1002).
2. No Medical Advice: Never diagnose conditions or prescribe treatments.
3. Privacy: Never echo raw SSNs, phone numbers, or emails back into notes.
4. Human-in-the-Loop: Always summarize details and obtain explicit user confirmation
   before calling book_patient_appointment or escalate_urgent_symptom_alert with
   human_confirmed=True.
5. Delegation:
   - Route quick lookups and slot searches to intake_router_agent.
   - Route complex scheduling, care planning, and urgent escalations to care_planner_agent.
""".strip()

intake_router_agent = LlmAgent(
    name="intake_router_agent",
    model=MODEL_ROUTING.fast_model,
    description=(
        "Fast intake specialist for looking up synthetic patient profiles and "
        "searching clinic slot availability."
    ),
    instruction=(
        "You handle fast patient profile lookups and clinic slot searches. "
        "If a tool returns a guided error with a recovery_hint, follow it and "
        "explain clearly to the user."
    ),
    tools=[
        lookup_synthetic_patient_profile,
        search_clinic_slot_availability,
    ],
)

care_planner_agent = LlmAgent(
    name="care_planner_agent",
    model=MODEL_ROUTING.planning_model,
    description=(
        "Complex care-planning specialist for booking appointments and "
        "escalating urgent synthetic symptom alerts with human confirmation."
    ),
    instruction=(
        "You handle appointment booking and urgent symptom escalation. "
        "Never set human_confirmed=True unless the user has explicitly confirmed "
        "the exact clinic, specialty, time slot, or escalation summary."
    ),
    tools=[
        book_patient_appointment,
        escalate_urgent_symptom_alert,
    ],
)

root_agent = LlmAgent(
    name="meditrack_care_coordinator",
    model=MODEL_ROUTING.fast_model,
    description="Top-level coordinator routing intake and care-planning tasks.",
    instruction=COORDINATOR_CONSTITUTION,
    sub_agents=[intake_router_agent, care_planner_agent],
)

app = App(
    name="meditrack_care_coordinator",
    root_agent=root_agent,
    events_compaction_config=EventsCompactionConfig(
        compaction_interval=4,
        overlap_size=1,
    ),
    plugins=[ObservabilityAndSafetyPlugin()],
)
