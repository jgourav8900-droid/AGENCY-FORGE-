"""Small local JSONL audit trail with bounded, redacted summaries."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def record(
    root: str | Path, action: str, status: str, details: dict[str, Any] | None = None
) -> dict[str, Any]:
    project = Path(root).resolve()
    directory = project / ".agentforge" / "history"
    directory.mkdir(parents=True, exist_ok=True)
    if not directory.resolve().is_relative_to(project):
        raise ValueError("History directory must stay inside the project root.")
    summary = {
        k: v
        for k, v in (details or {}).items()
        if k in {"finding_count", "file_count", "command_count", "passed", "failed", "goal_digest"}
    }
    event = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "action": action[:40],
        "status": status[:40],
        "details": summary,
    }
    target = directory / "events.jsonl"
    if target.exists() and not target.resolve().is_relative_to(project):
        raise ValueError("History file must remain inside the project root.")
    with target.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(event, ensure_ascii=False) + "\n")
    return event
