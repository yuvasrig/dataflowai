from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, HTTPException

from api.models import (
    AuditEntryOut,
    AuditTrailResponse,
    ColumnChangeOut,
    DiagnosisOut,
    FindingOut,
    ProposalOut,
    TriggerWorkflowRequest,
    WorkflowStatusResponse,
)
from repositories import AuditRepository, DryRunRepository, WorkflowRepository
from services.workflow import run_workflow

router = APIRouter(prefix="/workflows", tags=["workflows"])


def _parse_jsonish(value: Any) -> dict[str, Any] | None:
    if value is None:
        return None
    if isinstance(value, dict):
        return value
    return dict(value)


def _finding_out(data: dict[str, Any] | None) -> FindingOut | None:
    if not data:
        return None
    diff = data["diff"]
    return FindingOut(
        table_name=data["table_name"],
        has_breaking=diff["has_breaking"],
        severity=data["severity"],
        confidence=data["confidence"],
        changes=[ColumnChangeOut(**item) for item in diff.get("changes", [])],
        affected_nodes=data.get("affected_nodes", []),
    )


def _diagnosis_out(data: dict[str, Any] | None) -> DiagnosisOut | None:
    if not data:
        return None
    return DiagnosisOut(
        root_cause=data["root_cause"],
        confidence=data["confidence"],
        correlated_failures=data.get("correlated_failures", []),
        blast_radius=data.get("blast_radius", []),
        evidence=data.get("evidence", []),
    )


def _proposal_out(data: dict[str, Any] | None) -> ProposalOut | None:
    if not data:
        return None
    return ProposalOut(
        proposal_id=data["proposal_id"],
        proposal_type=data["proposal_type"],
        migration_sql=data.get("migration_sql"),
        dbt_model_patch=data.get("dbt_model_patch"),
        rationale=data["rationale"],
        dry_run_passed=data["dry_run_passed"],
    )


@router.post("/trigger", status_code=202)
async def trigger_workflow(req: TriggerWorkflowRequest, bg: BackgroundTasks) -> dict[str, str]:
    workflow_id = str(uuid4())
    WorkflowRepository().create_workflow(
        workflow_id, req.table_name, req.from_snapshot, req.to_snapshot
    )
    bg.add_task(run_workflow, workflow_id, req.table_name, req.from_snapshot, req.to_snapshot)
    return {"workflow_id": workflow_id, "status": "accepted"}


@router.get("/{workflow_id}", response_model=WorkflowStatusResponse)
async def get_workflow_status(workflow_id: str) -> WorkflowStatusResponse:
    try:
        UUID(workflow_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="workflow not found") from None
    row = WorkflowRepository().get_workflow(workflow_id)
    if row is None:
        raise HTTPException(status_code=404, detail="workflow not found")
    return WorkflowStatusResponse(
        workflow_id=workflow_id,
        final_status=row["status"],
        finding=_finding_out(_parse_jsonish(row.get("finding_json"))),
        diagnosis=_diagnosis_out(_parse_jsonish(row.get("diagnosis_json"))),
        proposal=_proposal_out(_parse_jsonish(row.get("proposal_json"))),
        challenge_count=row["challenge_count"],
    )


@router.get("/{workflow_id}/audit", response_model=AuditTrailResponse)
async def get_audit_trail(workflow_id: str) -> AuditTrailResponse:
    row = WorkflowRepository().get_workflow(workflow_id)
    if row is None:
        raise HTTPException(status_code=404, detail="workflow not found")
    entries = []
    for item in AuditRepository().list_entries(workflow_id):
        created_at = item["created_at"]
        if isinstance(created_at, datetime):
            created_at = created_at.isoformat()
        entries.append(
            AuditEntryOut(
                agent_name=item["agent_name"],
                step=item["step"],
                confidence=float(item["confidence"]) if item["confidence"] is not None else None,
                output_json=item["output_json"],
                created_at=str(created_at),
            )
        )
    return AuditTrailResponse(workflow_id=workflow_id, entries=entries)


@router.get("/{workflow_id}/proposal", response_model=ProposalOut)
async def get_proposal(workflow_id: str) -> ProposalOut:
    row = WorkflowRepository().get_workflow(workflow_id)
    if row is None:
        raise HTTPException(status_code=404, detail="workflow not found")
    latest = DryRunRepository().get_latest_result(workflow_id)
    if latest is not None and not latest["dry_run_passed"]:
        raise HTTPException(status_code=409, detail="dry run failed")
    proposal = _proposal_out(_parse_jsonish(row.get("proposal_json")))
    if proposal is None or not proposal.dry_run_passed:
        raise HTTPException(status_code=404, detail="passing proposal not found")
    return proposal

