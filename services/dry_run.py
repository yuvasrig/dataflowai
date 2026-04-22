from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class DryRunValidation:
    passed: bool
    error_msg: str | None = None


PROHIBITED = re.compile(r"\b(DROP|TRUNCATE|DELETE)\b", re.IGNORECASE)


def _strip_line_comments(sql: str) -> str:
    executable_lines = []
    for line in sql.splitlines():
        stripped = line.strip()
        if stripped.startswith("--"):
            continue
        executable_lines.append(line.split("--", 1)[0])
    return "\n".join(executable_lines)


def validate_migration_sql(sql: str | None) -> DryRunValidation:
    if not sql or not sql.strip():
        return DryRunValidation(False, "migration_sql is required")
    executable_sql = _strip_line_comments(sql)
    if PROHIBITED.search(executable_sql):
        return DryRunValidation(False, "prohibited destructive SQL statement")
    if "rollback" not in sql.lower():
        return DryRunValidation(False, "rollback guidance is required")

    normalized = " ".join(executable_sql.split()).lower()
    allowed_add = "alter table" in normalized and " add column " in normalized
    allowed_cast = "alter table" in normalized and " alter column " in normalized and " using " in normalized
    if not (allowed_add or allowed_cast):
        return DryRunValidation(False, "operation is outside the v1 dry-run allowlist")
    return DryRunValidation(True)
