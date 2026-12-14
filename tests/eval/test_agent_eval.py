"""Automated ADK AgentEvaluator harness against the golden dataset."""

from __future__ import annotations

import os
import pytest
from google.adk.evaluation.agent_evaluator import AgentEvaluator


@pytest.mark.asyncio
@pytest.mark.skipif(
    not os.getenv("GOOGLE_API_KEY") and not os.getenv("GOOGLE_GENAI_USE_VERTEXAI"),
    reason="Live LLM evaluation requires GOOGLE_API_KEY or Vertex AI credentials.",
)
async def test_golden_care_coordinator_eval() -> None:
  """Evaluate tool trajectory and response quality against golden_cases.test.json."""
  await AgentEvaluator.evaluate(
      agent_module="meditrack_agent",
      eval_dataset_file_path_or_dir="tests/eval/golden_cases.test.json",
  )
