from __future__ import annotations

from agents.nodes import detective_node, diagnostician_node, surgeon_node
from services.diff import diff_snapshots
from services.lineage import downstream_bfs
from tests.fakes import FakeAuditRepo, FakeDryRunRepo


def _state(loan_v2_rows, loan_v3_rows, lineage_edges, pipeline_failures):
    diff = diff_snapshots("loan_applications", "v2", "v3", loan_v2_rows, loan_v3_rows)
    return {
        "workflow_id": "wf-1",
        "table_name": "loan_applications",
        "from_snapshot": "v2",
        "to_snapshot": "v3",
        "trigger_snapshot": "v3",
        "diff": diff,
        "affected_nodes": downstream_bfs("loan_applications", lineage_edges),
        "correlated_failures": pipeline_failures,
        "finding": None,
        "diagnosis": None,
        "proposal": None,
        "challenge_count": 0,
        "final_status": None,
        "retry_context": "",
        "audit_repo": FakeAuditRepo(),
        "dry_run_repo": FakeDryRunRepo(),
        "llm_client": None,
    }


def test_detective_populates_critical_finding_and_audit(loan_v2_rows, loan_v3_rows, lineage_edges, pipeline_failures):
    state = detective_node(_state(loan_v2_rows, loan_v3_rows, lineage_edges, pipeline_failures))
    assert state["finding"].diff.has_breaking is True
    assert state["finding"].severity == "critical"
    assert state["finding"].confidence > 0.85
    assert len(state["finding"].affected_nodes) == 6
    assert len(state["audit_repo"].entries) == 1


def test_detective_fallback_works_without_tool_definition(loan_v2_rows, loan_v3_rows, lineage_edges, pipeline_failures):
    state = _state(loan_v2_rows, loan_v3_rows, lineage_edges, pipeline_failures)
    state["detective_tool"] = None
    state = detective_node(state)
    assert state["finding"] is not None


def test_diagnostician_confidence_tracks_evidence(loan_v2_rows, loan_v3_rows, lineage_edges, pipeline_failures):
    state = detective_node(_state(loan_v2_rows, loan_v3_rows, lineage_edges, pipeline_failures))
    state = diagnostician_node(state)
    assert "stg_loan_applications" in state["diagnosis"].correlated_failures
    assert "int_credit_features" in state["diagnosis"].correlated_failures
    assert state["diagnosis"].confidence > 0.80

    low_state = detective_node(_state(loan_v2_rows, loan_v3_rows, lineage_edges, []))
    low_state = diagnostician_node(low_state)
    assert low_state["diagnosis"].confidence < 0.60


def test_surgeon_proposes_reversible_migration_and_records_dry_run(
    loan_v2_rows, loan_v3_rows, lineage_edges, pipeline_failures
):
    state = detective_node(_state(loan_v2_rows, loan_v3_rows, lineage_edges, pipeline_failures))
    state = diagnostician_node(state)
    state = surgeon_node(state)
    assert state["proposal"].proposal_type == "migration_sql"
    assert "USING" in state["proposal"].migration_sql
    assert "ROLLBACK SQL" in state["proposal"].migration_sql
    assert state["proposal"].dry_run_passed is True
    assert len(state["dry_run_repo"].results) == 1

