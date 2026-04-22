from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from agents.prompts import (
    DETECTIVE_SYSTEM,
    DETECTIVE_TOOL,
    DETECTIVE_USER,
    DIAGNOSTICIAN_SYSTEM,
    DIAGNOSTICIAN_TOOL,
    DIAGNOSTICIAN_USER,
    SURGEON_SYSTEM,
    SURGEON_TOOL,
    SURGEON_USER,
)
from agents.routing import route_after_challenge
from agents.state import (
    DetectiveFinding,
    DiagnosticResult,
    GraphState,
    RemediationProposal,
    to_jsonable,
)
from agents.utils import call_with_fallback
from observability.tracing import trace_span
from services.diff import diff_summary, severity_for_diff
from services.dry_run import validate_migration_sql


def _audit(state: GraphState, agent_name: str, step: str, payload, confidence: float | None) -> None:
    audit_repo = state.get("audit_repo")  # type: ignore[typeddict-item]
    if audit_repo is not None:
        audit_repo.append_entry(
            state["workflow_id"],
            agent_name,
            step,
            to_jsonable(payload),
            confidence,
            input_summary=f"{agent_name}:{step}:{state.get('table_name', '')}",
        )


def _detective_fallback(state: GraphState) -> dict:
    diff = state["diff"]
    severity = severity_for_diff(diff)
    confidence = 0.96 if diff.has_breaking else 0.78 if diff.changes else 0.5
    return {
        "has_breaking": diff.has_breaking,
        "severity": severity,
        "confidence": confidence,
        "reasoning": f"Detected {len(diff.changes)} change(s); severity is {severity}.",
    }


def detective_node(state: GraphState) -> GraphState:
    with trace_span(state["workflow_id"], "detective"):
        diff = state["diff"]
        messages = [
            {
                "role": "user",
                "content": DETECTIVE_USER.format(
                    table_name=state["table_name"],
                    from_snapshot=diff.from_snapshot,
                    to_snapshot=diff.to_snapshot,
                    diff_text=diff_summary(diff),
                    affected_nodes=", ".join(state.get("affected_nodes", [])),
                ),
            }
        ]
        args = call_with_fallback(
            state.get("llm_client"),  # type: ignore[typeddict-item]
            messages,
            state.get("detective_tool", DETECTIVE_TOOL),  # type: ignore[typeddict-item]
            DETECTIVE_SYSTEM,
            fallback_factory=lambda: _detective_fallback(state),
        )
        finding = DetectiveFinding(
            workflow_id=state["workflow_id"],
            table_name=state["table_name"],
            diff=diff,
            affected_nodes=state.get("affected_nodes", []),
            confidence=float(args["confidence"]),
            severity=str(args["severity"]),
            raw_llm_reasoning=str(args["reasoning"]),
        )
        state["finding"] = finding
        state["final_status"] = "skipped" if not finding.diff.changes else None
        _audit(state, "detective", "finding", finding, finding.confidence)
        return state


def _diagnostician_fallback(state: GraphState) -> dict:
    finding = state["finding"]
    failures = state.get("correlated_failures", [])
    changed_columns = {change.column_name for change in finding.diff.changes} if finding else set()
    direct = []
    for failure in failures:
        msg = (failure.get("error_msg") or "").lower()
        if any(column.lower() in msg for column in changed_columns):
            direct.append(failure)
    if direct:
        confidence = 0.88
        root_cause = "Breaking schema drift in loan_applications caused downstream pipeline failures."
        evidence = [
            f"{item['job_name']}: {item.get('error_msg') or item['status']}" for item in failures
        ]
    elif failures:
        confidence = 0.62
        root_cause = "Pipeline failures are temporally correlated, but direct column evidence is limited."
        evidence = [f"{item['job_name']}: {item.get('error_msg') or item['status']}" for item in failures]
    else:
        confidence = 0.45
        root_cause = "insufficient evidence - manual review required"
        evidence = ["No correlated failed pipeline logs were found near the drift timestamp."]
    return {
        "root_cause": root_cause,
        "evidence": evidence,
        "confidence": confidence,
        "reasoning": "Diagnosis is based on failure messages and lineage blast radius.",
    }


def diagnostician_node(state: GraphState) -> GraphState:
    with trace_span(state["workflow_id"], "diagnostician"):
        finding = state["finding"]
        if finding is None:
            raise ValueError("diagnostician_node requires finding")
        failure_logs = "\n".join(
            f"{row['job_name']} {row['status']}: {row.get('error_msg') or ''}"
            for row in state.get("correlated_failures", [])
        )
        retry_context = state.get("retry_context", "")
        messages = [
            {
                "role": "user",
                "content": DIAGNOSTICIAN_USER.format(
                    table_name=finding.table_name,
                    has_breaking=finding.diff.has_breaking,
                    severity=finding.severity,
                    diff_summary=diff_summary(finding.diff),
                    failure_logs=failure_logs or "No correlated failures.",
                    blast_radius=", ".join(state.get("affected_nodes", [])),
                    retry_context=retry_context,
                ),
            }
        ]
        args = call_with_fallback(
            state.get("llm_client"),  # type: ignore[typeddict-item]
            messages,
            state.get("diagnostician_tool", DIAGNOSTICIAN_TOOL),  # type: ignore[typeddict-item]
            DIAGNOSTICIAN_SYSTEM,
            fallback_factory=lambda: _diagnostician_fallback(state),
        )
        diagnosis = DiagnosticResult(
            workflow_id=state["workflow_id"],
            root_cause=str(args["root_cause"]),
            correlated_failures=[row["job_name"] for row in state.get("correlated_failures", [])],
            blast_radius=state.get("affected_nodes", []),
            evidence=list(args.get("evidence", [])),
            confidence=float(args["confidence"]),
            raw_llm_reasoning=str(args["reasoning"]),
        )
        state["diagnosis"] = diagnosis
        _audit(state, "diagnostician", "diagnosis", diagnosis, diagnosis.confidence)
        return state


def _migration_for_changes(table_name: str, finding: DetectiveFinding) -> str:
    statements = []
    rollback = []
    for change in finding.diff.changes:
        if change.change_type == "dropped":
            statements.append(
                f"ALTER TABLE {table_name} ADD COLUMN {change.column_name} {change.old_value} DEFAULT NULL;"
            )
            rollback.append(f"-- ROLLBACK SQL: ALTER TABLE {table_name} DROP COLUMN {change.column_name};")
        elif change.change_type == "type_changed":
            statements.append(
                f"ALTER TABLE {table_name} ALTER COLUMN {change.column_name} "
                f"TYPE {change.old_value} USING {change.column_name}::{change.old_value};"
            )
            rollback.append(
                f"-- ROLLBACK SQL: ALTER TABLE {table_name} ALTER COLUMN {change.column_name} "
                f"TYPE {change.new_value} USING {change.column_name}::{change.new_value};"
            )
    return "\n".join(statements + rollback)


def _surgeon_fallback(state: GraphState) -> dict:
    finding = state["finding"]
    diagnosis = state["diagnosis"]
    if finding is None or diagnosis is None:
        raise ValueError("surgeon fallback requires finding and diagnosis")
    if diagnosis.confidence < 0.70:
        return {
            "proposal_type": "manual_review",
            "migration_sql": "",
            "dbt_model_patch": "",
            "rationale": "Diagnosis confidence is below the challenge threshold.",
            "confidence": 0.5,
        }
    migration_sql = _migration_for_changes(state["table_name"], finding)
    return {
        "proposal_type": "migration_sql" if migration_sql else "manual_review",
        "migration_sql": migration_sql,
        "dbt_model_patch": "",
        "rationale": "Restore dropped columns and cast changed columns back to the prior contract.",
        "confidence": 0.86,
    }


def surgeon_node(state: GraphState) -> GraphState:
    with trace_span(state["workflow_id"], "surgeon"):
        finding = state["finding"]
        diagnosis = state["diagnosis"]
        if finding is None or diagnosis is None:
            raise ValueError("surgeon_node requires finding and diagnosis")
        messages = [
            {
                "role": "user",
                "content": SURGEON_USER.format(
                    table_name=state["table_name"],
                    diff_summary=diff_summary(finding.diff),
                    severity=finding.severity,
                    root_cause=diagnosis.root_cause,
                    evidence="\n".join(diagnosis.evidence),
                    diag_confidence=diagnosis.confidence,
                    blast_radius=", ".join(diagnosis.blast_radius),
                ),
            }
        ]
        args = call_with_fallback(
            state.get("llm_client"),  # type: ignore[typeddict-item]
            messages,
            state.get("surgeon_tool", SURGEON_TOOL),  # type: ignore[typeddict-item]
            SURGEON_SYSTEM,
            fallback_factory=lambda: _surgeon_fallback(state),
        )
        proposal_id = str(uuid4())
        migration_sql = args.get("migration_sql") or None
        dry_run = validate_migration_sql(migration_sql) if args["proposal_type"] == "migration_sql" else None
        dry_run_passed = bool(dry_run and dry_run.passed)
        dry_run_error = dry_run.error_msg if dry_run else "manual review proposals are not dry-run executable"
        proposal = RemediationProposal(
            workflow_id=state["workflow_id"],
            proposal_id=proposal_id,
            proposal_type=str(args["proposal_type"]),
            migration_sql=migration_sql,
            dbt_model_patch=args.get("dbt_model_patch") or None,
            rationale=str(args["rationale"]),
            dry_run_passed=dry_run_passed,
            dry_run_error=dry_run_error,
            confidence=float(args["confidence"]),
            raw_llm_reasoning=str(args["rationale"]),
        )
        state["proposal"] = proposal
        dry_run_repo = state.get("dry_run_repo")  # type: ignore[typeddict-item]
        if dry_run_repo is not None:
            dry_run_repo.record_result(
                state["workflow_id"],
                proposal.proposal_id,
                proposal.migration_sql or "",
                proposal.dry_run_passed,
                proposal.dry_run_error,
            )
        _audit(state, "surgeon", "proposal", proposal, proposal.confidence)
        return state


def challenge_node(state: GraphState) -> GraphState:
    route = route_after_challenge(state)
    if route == "retry":
        state["challenge_count"] = state.get("challenge_count", 0) + 1
        previous = state.get("diagnosis")
        state["retry_context"] = (
            "NOTE: The Surgeon rejected your previous diagnosis as insufficient. "
            f"Previous reasoning: {previous.raw_llm_reasoning if previous else 'none'}."
        )
    elif route == "proceed":
        proposal = state.get("proposal")
        state["final_status"] = "proposed" if proposal and proposal.dry_run_passed else "escalated"
    else:
        state["final_status"] = "escalated"
    return state


def escalate_node(state: GraphState) -> GraphState:
    state["final_status"] = "escalated"
    return state


def audit_node(state: GraphState) -> GraphState:
    if state.get("proposal") is not None:
        _audit(state, "surgeon", "proposal", state["proposal"], state["proposal"].confidence)
    elif state.get("diagnosis") is not None:
        _audit(state, "diagnostician", "diagnosis", state["diagnosis"], state["diagnosis"].confidence)
    elif state.get("finding") is not None:
        _audit(state, "detective", "finding", state["finding"], state["finding"].confidence)
    return state

