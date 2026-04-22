from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from agents.state import ColumnChange, SchemaDiff

SAFE_TYPE_WIDENINGS = {
    ("integer", "bigint"),
    ("integer", "numeric"),
    ("bigint", "numeric"),
    ("varchar", "text"),
}


def is_breaking_type_change(old_type: str, new_type: str) -> bool:
    old_norm = old_type.lower()
    new_norm = new_type.lower()
    if old_norm == new_norm:
        return False
    return (old_norm, new_norm) not in SAFE_TYPE_WIDENINGS


def diff_snapshots(
    table_name: str,
    from_snapshot: str,
    to_snapshot: str,
    baseline_rows: list[dict[str, Any]],
    target_rows: list[dict[str, Any]],
) -> SchemaDiff:
    baseline = {row["column_name"]: row for row in baseline_rows}
    target = {row["column_name"]: row for row in target_rows}
    changes: list[ColumnChange] = []

    for column_name in sorted(target.keys() - baseline.keys()):
        row = target[column_name]
        changes.append(
            ColumnChange(
                column_name=column_name,
                change_type="added",
                old_value=None,
                new_value=row["data_type"],
            )
        )

    for column_name in sorted(baseline.keys() - target.keys()):
        row = baseline[column_name]
        changes.append(
            ColumnChange(
                column_name=column_name,
                change_type="dropped",
                old_value=row["data_type"],
                new_value=None,
            )
        )

    for column_name in sorted(baseline.keys() & target.keys()):
        old = baseline[column_name]
        new = target[column_name]
        if old["data_type"].lower() != new["data_type"].lower():
            changes.append(
                ColumnChange(
                    column_name=column_name,
                    change_type="type_changed",
                    old_value=old["data_type"],
                    new_value=new["data_type"],
                )
            )
        if bool(old["is_nullable"]) != bool(new["is_nullable"]):
            changes.append(
                ColumnChange(
                    column_name=column_name,
                    change_type="nullability_changed",
                    old_value=str(bool(old["is_nullable"])).lower(),
                    new_value=str(bool(new["is_nullable"])).lower(),
                )
            )

    has_breaking = any(
        change.change_type == "dropped"
        or (
            change.change_type == "type_changed"
            and is_breaking_type_change(change.old_value or "", change.new_value or "")
        )
        for change in changes
    )
    return SchemaDiff(
        table_name=table_name,
        from_snapshot=from_snapshot,
        to_snapshot=to_snapshot,
        changes=changes,
        has_breaking=has_breaking,
        detected_at=datetime.now(timezone.utc).isoformat(),
    )


def diff_summary(diff: SchemaDiff) -> str:
    if not diff.changes:
        return "No schema changes detected."
    lines = []
    for change in diff.changes:
        lines.append(
            f"{change.column_name}: {change.change_type} "
            f"({change.old_value!r} -> {change.new_value!r})"
        )
    return "\n".join(lines)


def severity_for_diff(diff: SchemaDiff) -> str:
    types = {change.change_type for change in diff.changes}
    if "dropped" in types:
        return "critical"
    if "type_changed" in types:
        return "high"
    if "nullability_changed" in types:
        return "medium"
    if "added" in types:
        return "low"
    return "low"

