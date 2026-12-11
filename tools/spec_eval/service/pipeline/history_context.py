"""Shared history-context document builder (0.2.1 S4, design D5).

The Finding Ledger (SQLite ``finding_ledger``) is the single durable source of
prior-run active findings. The projector regenerates ``history-context.json``
into the job's aggregate directory after the ledger merge; the aggregation
stage regenerates it into the next run's staged directory before the
aggregation prompt is built. Job aggregate directories are removed by
governance retention and published archives are immutable, so both consumers
rebuild from the ledger instead of reading a previous job's files.

The document shape follows 0.2.1 design §4.2 with run-ID provenance fields
(the ledger stores run IDs; revision mapping is a recorded follow-up):

```json
{
  "active_findings": [
    {
      "finding_id": "SEM-...",
      "criterion_id": "...",
      "severity": "Major",
      "message": "...",
      "confirmation_count": 3,
      "executor_set": ["codex"],
      "first_seen_run_id": "...",
      "last_confirmed_run_id": "..."
    }
  ],
  "pending_questions": []
}
```

History context is reference input only: it never contains human confirmed
Review data (``evaluation/reviews``) and observation layers stay blind to it.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable, Mapping

HISTORY_CONTEXT_FILENAME = "history-context.json"
HISTORY_DISPOSITIONS_FILENAME = "history-dispositions.json"


def build_history_context(
    active_rows: Iterable[Mapping[str, Any]],
) -> dict[str, Any]:
    """Build the history-context document from active ledger rows."""
    return {
        "active_findings": [
            {
                "finding_id": row["finding_id"],
                "criterion_id": row["criterion_id"],
                "severity": row["severity"],
                "message": row["message"],
                "confirmation_count": row["confirmation_count"],
                "executor_set": json.loads(row.get("executor_set") or "[]"),
                "first_seen_run_id": row["first_seen_run_id"],
                "last_confirmed_run_id": row.get("last_confirmed_run_id"),
            }
            for row in active_rows
        ],
        "pending_questions": [],
    }


def write_history_context(path: Path, active_rows: Iterable[Mapping[str, Any]]) -> bool:
    """Serialize the history-context document; best-effort, never fatal."""
    try:
        path.write_text(
            json.dumps(
                build_history_context(active_rows),
                ensure_ascii=False,
                indent=2,
            ) + "\n",
            encoding="utf-8",
        )
    except OSError:
        return False
    return True


def load_history_dispositions(path: Path) -> list[dict[str, Any]]:
    """Load the archived history-dispositions sidecar; missing is empty."""
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if not isinstance(value, list):
        return []
    return [row for row in value if isinstance(row, dict)]
