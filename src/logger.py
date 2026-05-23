"""
Escalation logging.

Every escalation is appended to logs/escalations.log as a JSON line so the
clinic (or an analytics job) has an auditable record of when and why the AI
handed off to a human. Logging is deliberately append-only and never throws
into the conversation flow.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from . import config


def log_escalation(
    session_id: str,
    reason: str,
    rationale: str,
    customer_message: str,
    *,
    confidence: float | None = None,
    source: str = "classifier",
) -> None:
    """Append a structured escalation record to the escalation log."""
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "session_id": session_id,
        "reason": reason,
        "rationale": rationale,
        "source": source,  # which part of the workflow raised it
        "confidence": confidence,
        "customer_message": customer_message,
    }
    try:
        config.LOG_DIR.mkdir(parents=True, exist_ok=True)
        with open(config.ESCALATION_LOG, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError as exc:  # logging must never break the conversation
        print(f"[logger] warning: could not write escalation log: {exc}")
