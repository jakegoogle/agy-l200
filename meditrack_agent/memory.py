"""Persistent SQLite session/patient memory store with async consolidation."""

from __future__ import annotations

import asyncio
import json
import os
import sqlite3
from datetime import datetime, timezone
from typing import Any

from meditrack_agent.observability import get_structured_logger, redact_pii

_LOGGER = get_structured_logger("meditrack.memory")


class PatientMemoryStore:
  """Persistent store for cross-turn patient context and care-coordination notes."""

  def __init__(self, db_path: str | None = None) -> None:
    self.db_path = db_path or os.getenv(
        "MEDITRACK_DB_PATH", "meditrack_memory.db"
    )
    self._init_schema()

  def _connect(self) -> sqlite3.Connection:
    return sqlite3.connect(self.db_path)

  def _init_schema(self) -> None:
    with self._connect() as conn:
      conn.execute(
          """
          CREATE TABLE IF NOT EXISTS session_memories (
              session_id TEXT PRIMARY KEY,
              patient_id TEXT,
              summary TEXT NOT NULL,
              metadata_json TEXT NOT NULL,
              updated_at TEXT NOT NULL
          )
          """
      )
      conn.commit()

  def upsert_memory(
      self,
      session_id: str,
      summary: str,
      patient_id: str | None = None,
      metadata: dict[str, Any] | None = None,
  ) -> None:
    """Persist redacted session memory summary synchronously."""
    clean_summary = redact_pii(summary)
    clean_metadata = redact_pii(metadata or {})
    now = datetime.now(timezone.utc).isoformat()
    with self._connect() as conn:
      conn.execute(
          """
          INSERT INTO session_memories (session_id, patient_id, summary, metadata_json, updated_at)
          VALUES (?, ?, ?, ?, ?)
          ON CONFLICT(session_id) DO UPDATE SET
              patient_id = COALESCE(excluded.patient_id, session_memories.patient_id),
              summary = excluded.summary,
              metadata_json = excluded.metadata_json,
              updated_at = excluded.updated_at
          """,
          (
              session_id,
              patient_id,
              clean_summary,
              json.dumps(clean_metadata),
              now,
          ),
      )
      conn.commit()

  def get_memory(self, session_id: str) -> dict[str, Any] | None:
    """Retrieve persisted memory for a session."""
    with self._connect() as conn:
      row = conn.execute(
          """
          SELECT session_id, patient_id, summary, metadata_json, updated_at
          FROM session_memories
          WHERE session_id = ?
          """,
          (session_id,),
      ).fetchone()
    if not row:
      return None
    return {
        "session_id": row[0],
        "patient_id": row[1],
        "summary": row[2],
        "metadata": json.loads(row[3]),
        "updated_at": row[4],
    }


async def consolidate_memory_async(
    store: PatientMemoryStore,
    session_id: str,
    raw_notes: str,
    patient_id: str | None = None,
) -> None:
  """Simulate non-blocking background memory consolidation with PII scrubbing."""
  await asyncio.sleep(0)
  condensed = redact_pii(raw_notes.strip())[:500]
  store.upsert_memory(
      session_id=session_id,
      summary=condensed,
      patient_id=patient_id,
      metadata={"consolidated": True},
  )
  _LOGGER.info(
      "Async memory consolidation completed",
      extra={"extra_fields": {"session_id": session_id, "patient_id": patient_id}},
  )


def schedule_memory_consolidation(
    store: PatientMemoryStore,
    session_id: str,
    raw_notes: str,
    patient_id: str | None = None,
) -> asyncio.Task[None]:
  """Schedule background memory consolidation without blocking the response turn."""
  return asyncio.create_task(
      consolidate_memory_async(
          store=store,
          session_id=session_id,
          raw_notes=raw_notes,
          patient_id=patient_id,
      )
  )
