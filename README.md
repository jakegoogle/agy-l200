# MediTrack Care-Coordinator

A strictly synthetic **Agents for Good** multi-agent patient intake, appointment-scheduling, and symptom-triage assistant built with the **Google Agent Development Kit (ADK)** for Python.

> **Synthetic Data Notice:** All patient profiles, clinic slots, and medical scenarios in this repository are 100% synthetic/fictional for educational purposes.

## Architecture

```
User ──► MediTrackApp (EventsCompactionConfig + ObservabilityAndSafetyPlugin)
             │
             ▼
     CareCoordinatorAgent (gemini-2.5-flash)
        ├──► IntakeRouterAgent (gemini-2.5-flash)  [Fast triage, FAQ, slot search]
        └──► CarePlannerAgent  (gemini-2.5-pro)    [Complex scheduling, HITL booking & escalation]
```

## AgentOps Rubric Alignment

| Category | Implementation |
| --- | --- |
| **1. Tool & Interface Design** | Specific tools (`lookup_synthetic_patient_profile`, `search_clinic_slot_availability`, `book_patient_appointment`, `escalate_urgent_symptom_alert`) with detailed docstrings, strict Pydantic v2 schemas, and guided recovery hints on errors. |
| **2. Context & Memory** | Constitutional system instructions, ADK `EventsCompactionConfig` for history compaction, persistent SQLite session/patient memory store (`meditrack_agent/memory.py`), and `asyncio.create_task` background memory consolidation. |
| **3. Orchestration & Logic** | Multi-agent coordinator + specialist sub-agents in ADK, strategic model routing (`gemini-2.5-flash` vs `gemini-2.5-pro`), policy guardrail plugin (blocks diagnosis language), and Human-in-the-Loop (HITL) confirmation gates on high-stakes actions. |
| **4. Observability & Tracing** | Structured JSON logging (`meditrack_agent/observability.py`), active PII redaction (SSN, phone, email, DOB), `before_tool_callback` / `after_tool_callback` Intent vs. Outcome logging, and OpenTelemetry tracing spans. |
| **5. Infrastructure & CI/CD** | Golden dataset evaluation suite (`tests/eval/`), GitHub Actions CI (`.github/workflows/ci.yml`), Terraform IaC (`terraform/`), and Secret Manager integration (`meditrack_agent/config.py`). |

## Quick Start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Run deterministic unit tests
pytest tests/test_unit.py -v

# Run the agent interactively with ADK (requires GOOGLE_API_KEY or Vertex AI auth)
cp .env.example .env
adk web
```
