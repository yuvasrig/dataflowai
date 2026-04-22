from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from agents.graph import build_graph
from agents.state import GraphState, to_jsonable
from repositories import (
    AuditRepository,
    DryRunRepository,
    LineageRepository,
    PipelineLogRepository,
    SchemaRepository,
    WorkflowRepository,
)


def _as_utc(value: datetime | None) -> datetime:
    if value is None:
        return datetime.now(timezone.utc)
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def build_initial_state(
    workflow_id: str,
    table_name: str,
    from_snapshot: str,
    to_snapshot: str,
    schema_repo: SchemaRepository,
    lineage_repo: LineageRepository,
    log_repo: PipelineLogRepository,
    audit_repo: AuditRepository,
    dry_run_repo: DryRunRepository,
) -> GraphState:
    diff = schema_repo.diff_snapshots(table_name, from_snapshot, to_snapshot)
    affected_nodes = lineage_repo.get_downstream_nodes_bfs(table_name)
    drift_ts = _as_utc(schema_repo.get_snapshot_timestamp(table_name, to_snapshot))
    failures = log_repo.get_failures_in_window(
        drift_ts,
        drift_ts + timedelta(hours=2),
        related_jobs=affected_nodes,
    )
    return {
        "workflow_id": workflow_id,
        "table_name": table_name,
        "from_snapshot": from_snapshot,
        "to_snapshot": to_snapshot,
        "trigger_snapshot": to_snapshot,
        "diff": diff,
        "affected_nodes": affected_nodes,
        "correlated_failures": failures,
        "finding": None,
        "diagnosis": None,
        "proposal": None,
        "challenge_count": 0,
        "final_status": None,
        "retry_context": "",
        "audit_repo": audit_repo,  # type: ignore[typeddict-item]
        "dry_run_repo": dry_run_repo,  # type: ignore[typeddict-item]
        "llm_client": None,  # type: ignore[typeddict-item]
    }


def persist_state(workflow_repo: WorkflowRepository, state: GraphState, current_step: str) -> None:
    workflow_repo.update_state(
        state["workflow_id"],
        status=state.get("final_status") or "running",
        current_step=current_step,
        challenge_count=state.get("challenge_count", 0),
        finding_json=to_jsonable(state.get("finding")) if state.get("finding") else None,
        diagnosis_json=to_jsonable(state.get("diagnosis")) if state.get("diagnosis") else None,
        proposal_json=to_jsonable(state.get("proposal")) if state.get("proposal") else None,
        completed_at=datetime.now(timezone.utc) if state.get("final_status") else None,
    )


def run_workflow(
    workflow_id: str,
    table_name: str,
    from_snapshot: str,
    to_snapshot: str,
    repos: dict[str, Any] | None = None,
) -> GraphState:
    repos = repos or {}
    workflow_repo = repos.get("workflow") or WorkflowRepository()
    schema_repo = repos.get("schema") or SchemaRepository()
    lineage_repo = repos.get("lineage") or LineageRepository()
    log_repo = repos.get("pipeline_logs") or PipelineLogRepository()
    audit_repo = repos.get("audit") or AuditRepository()
    dry_run_repo = repos.get("dry_run") or DryRunRepository()

    try:
        existing = workflow_repo.get_workflow(workflow_id)
        if existing is None:
            workflow_repo.create_workflow(workflow_id, table_name, from_snapshot, to_snapshot)
        workflow_repo.update_state(workflow_id, status="running", current_step="context")
        state = build_initial_state(
            workflow_id,
            table_name,
            from_snapshot,
            to_snapshot,
            schema_repo,
            lineage_repo,
            log_repo,
            audit_repo,
            dry_run_repo,
        )
        graph = build_graph()
        final_state = graph.invoke(state)
        if not final_state.get("final_status"):
            final_state["final_status"] = "proposed"
        persist_state(workflow_repo, final_state, final_state["final_status"] or "completed")
        return final_state
    except Exception as exc:
        workflow_repo.update_state(
            workflow_id,
            status="failed",
            current_step="failed",
            error_msg=str(exc),
            completed_at=datetime.now(timezone.utc),
        )
        raise

