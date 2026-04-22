from __future__ import annotations

from dataclasses import asdict, dataclass, field, is_dataclass
from typing import Any, Optional, TypedDict


@dataclass
class ColumnChange:
    column_name: str
    change_type: str
    old_value: Optional[str] = None
    new_value: Optional[str] = None


@dataclass
class SchemaDiff:
    table_name: str
    from_snapshot: str
    to_snapshot: str
    changes: list[ColumnChange] = field(default_factory=list)
    has_breaking: bool = False
    detected_at: str = ""


@dataclass
class DetectiveFinding:
    workflow_id: str
    table_name: str
    diff: SchemaDiff
    affected_nodes: list[str]
    confidence: float
    severity: str
    raw_llm_reasoning: str


@dataclass
class DiagnosticResult:
    workflow_id: str
    root_cause: str
    correlated_failures: list[str]
    blast_radius: list[str]
    evidence: list[str]
    confidence: float
    raw_llm_reasoning: str


@dataclass
class RemediationProposal:
    workflow_id: str
    proposal_id: str
    proposal_type: str
    migration_sql: Optional[str]
    dbt_model_patch: Optional[str]
    rationale: str
    dry_run_passed: bool = False
    dry_run_error: Optional[str] = None
    confidence: float = 0.0
    raw_llm_reasoning: str = ""


class GraphState(TypedDict, total=False):
    workflow_id: str
    table_name: str
    from_snapshot: str
    to_snapshot: str
    trigger_snapshot: str
    diff: SchemaDiff
    affected_nodes: list[str]
    correlated_failures: list[dict[str, Any]]
    finding: Optional[DetectiveFinding]
    diagnosis: Optional[DiagnosticResult]
    proposal: Optional[RemediationProposal]
    challenge_count: int
    final_status: Optional[str]
    retry_context: str


def to_jsonable(value: Any) -> Any:
    if is_dataclass(value):
        return {key: to_jsonable(item) for key, item in asdict(value).items()}
    if isinstance(value, list):
        return [to_jsonable(item) for item in value]
    if isinstance(value, dict):
        return {key: to_jsonable(item) for key, item in value.items()}
    return value


def dataclass_from_dict(cls: type, data: dict[str, Any]):
    if cls is ColumnChange:
        return ColumnChange(**data)
    if cls is SchemaDiff:
        changes = [dataclass_from_dict(ColumnChange, item) for item in data.get("changes", [])]
        payload = {**data, "changes": changes}
        return SchemaDiff(**payload)
    if cls is DetectiveFinding:
        diff = dataclass_from_dict(SchemaDiff, data["diff"])
        payload = {**data, "diff": diff}
        return DetectiveFinding(**payload)
    if cls is DiagnosticResult:
        return DiagnosticResult(**data)
    if cls is RemediationProposal:
        return RemediationProposal(**data)
    raise TypeError(f"Unsupported dataclass: {cls!r}")

