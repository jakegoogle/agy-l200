"""ADK BasePlugin for Intent/Outcome logging, PII scrubbing, guardrails, and HITL."""

from __future__ import annotations

import re
from typing import Any

from google.adk.plugins import BasePlugin

from meditrack_agent.observability import (
    configure_tracing,
    get_structured_logger,
    redact_pii,
)
from meditrack_agent.schemas import GuidedToolError

_LOGGER = get_structured_logger("meditrack.plugin")
_TRACER = configure_tracing()

HIGH_STAKES_TOOLS = frozenset({
    "book_patient_appointment",
    "escalate_urgent_symptom_alert",
})

_DIAGNOSIS_CLAIM_RE = re.compile(
    r"\b(?:you have|i diagnose you with|confirmed diagnosis of)\b",
    re.IGNORECASE,
)


class ObservabilityAndSafetyPlugin(BasePlugin):
  """Global ADK plugin enforcing safety guardrails, HITL gates, and Intent/Outcome telemetry."""

  def __init__(self, name: str = "meditrack_observability_safety") -> None:
    super().__init__(name=name)

  async def before_tool_callback(
      self,
      *,
      tool: Any,
      tool_args: dict[str, Any],
      tool_context: Any,
  ) -> dict[str, Any] | None:
    """Record tool intent, scrub PII in logs, and enforce HITL confirmation gates."""
    tool_name = getattr(tool, "name", str(tool))
    redacted_args = redact_pii(tool_args)

    with _TRACER.start_as_current_span(f"tool.intent.{tool_name}") as span:
      span.set_attribute("tool.name", tool_name)
      span.set_attribute("tool.high_stakes", tool_name in HIGH_STAKES_TOOLS)

      _LOGGER.info(
          "Tool intent captured",
          extra={
              "extra_fields": {
                  "phase": "intent",
                  "tool_name": tool_name,
                  "args": redacted_args,
              }
          },
      )

    if tool_name in HIGH_STAKES_TOOLS and not tool_args.get("human_confirmed", False):
      _LOGGER.warning(
          "HITL gate blocked unconfirmed high-stakes tool call",
          extra={
              "extra_fields": {
                  "phase": "hitl_block",
                  "tool_name": tool_name,
              }
          },
      )
      return GuidedToolError(
          status="confirmation_required",
          error_code="HITL_PLUGIN_CONFIRMATION_REQUIRED",
          message=f"High-stakes action '{tool_name}' requires human_confirmed=True.",
          recovery_hint=(
              "Ask the user to explicitly confirm the action details before "
              f"retrying '{tool_name}' with human_confirmed=True."
          ),
      ).model_dump()

    return None

  async def after_tool_callback(
      self,
      *,
      tool: Any,
      tool_args: dict[str, Any],
      tool_context: Any,
      result: dict[str, Any],
  ) -> dict[str, Any] | None:
    """Record actual tool outcome paired with the earlier intent log."""
    tool_name = getattr(tool, "name", str(tool))
    redacted_result = redact_pii(result)
    outcome_status = (
        result.get("status", "unknown") if isinstance(result, dict) else "ok"
    )

    with _TRACER.start_as_current_span(f"tool.outcome.{tool_name}") as span:
      span.set_attribute("tool.name", tool_name)
      span.set_attribute("tool.outcome_status", str(outcome_status))

      _LOGGER.info(
          "Tool outcome captured",
          extra={
              "extra_fields": {
                  "phase": "outcome",
                  "tool_name": tool_name,
                  "status": outcome_status,
                  "result": redacted_result,
              }
          },
      )
    return None

  async def after_model_callback(
      self,
      *,
      callback_context: Any,
      llm_response: Any,
  ) -> Any:
    """Policy guardrail ensuring responses never issue medical diagnoses."""
    content = getattr(llm_response, "content", None)
    parts = getattr(content, "parts", None) or []
    for part in parts:
      text = getattr(part, "text", None)
      if text and _DIAGNOSIS_CLAIM_RE.search(text):
        _LOGGER.warning(
            "Policy guardrail flagged diagnosis language",
            extra={"extra_fields": {"phase": "policy_guardrail"}},
        )
        part.text = (
            "I cannot provide a medical diagnosis. I can help coordinate "
            "appointments or escalate urgent symptoms to a clinician with your "
            "confirmation."
        )
    return None
