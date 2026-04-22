from __future__ import annotations

from datetime import datetime
from typing import Any


def filter_failures_in_window(
    rows: list[dict[str, Any]],
    start_ts: datetime,
    end_ts: datetime,
    related_jobs: list[str] | None = None,
) -> list[dict[str, Any]]:
    related = set(related_jobs or [])
    filtered = []
    for row in rows:
        started_at = row["started_at"]
        if isinstance(started_at, str):
            started_at = datetime.fromisoformat(started_at.replace("Z", "+00:00"))
        if not (start_ts <= started_at <= end_ts):
            continue
        if related and row["job_name"] not in related:
            continue
        if row["status"] in {"failed", "skipped"}:
            filtered.append(row)
    return sorted(filtered, key=lambda item: (item["started_at"], item["job_name"]))

