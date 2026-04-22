from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class TriggerWorkflowRequest(BaseModel):
    table_name: str = Field(..., description="Table to inspect")
    from_snapshot: str = Field(..., description="Baseline snapshot tag")
    to_snapshot: str = Field(..., description="Current snapshot tag")


class ColumnChangeOut(BaseModel):
    column_name: str
    change_type: str
    old_value: Optional[str] = None
    new_value: Optional[str] = None


class FindingOut(BaseModel):
    table_name: str
    has_breaking: bool
    severity: str
    confidence: float
    changes: list[ColumnChangeOut]
    affected_nodes: list[str]


class DiagnosisOut(BaseModel):
    root_cause: str
    confidence: float
    correlated_failures: list[str]
    blast_radius: list[str]
    evidence: list[str]


class ProposalOut(BaseModel):
    proposal_id: str
    proposal_type: str
    migration_sql: Optional[str] = None
    dbt_model_patch: Optional[str] = None
    rationale: str
    dry_run_passed: bool


class WorkflowStatusResponse(BaseModel):
    workflow_id: str
    final_status: str
    finding: Optional[FindingOut] = None
    diagnosis: Optional[DiagnosisOut] = None
    proposal: Optional[ProposalOut] = None
    challenge_count: int


class AuditEntryOut(BaseModel):
    agent_name: str
    step: str
    confidence: Optional[float] = None
    output_json: dict
    created_at: str


class AuditTrailResponse(BaseModel):
    workflow_id: str
    entries: list[AuditEntryOut]

