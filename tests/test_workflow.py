from __future__ import annotations

from services.lineage import downstream_bfs
from services.workflow import run_workflow
from tests.fakes import (
    FakeAuditRepo,
    FakeDryRunRepo,
    FakeLineageRepo,
    FakePipelineLogRepo,
    FakeSchemaRepo,
    FakeWorkflowRepo,
)


def test_full_workflow_completes_proposed_under_seeded_case(
    loan_v2_rows, loan_v3_rows, lineage_edges, pipeline_failures
):
    workflow = FakeWorkflowRepo()
    audit = FakeAuditRepo()
    dry_run = FakeDryRunRepo()
    state = run_workflow(
        "wf-1",
        "loan_applications",
        "v2",
        "v3",
        repos={
            "workflow": workflow,
            "schema": FakeSchemaRepo(loan_v2_rows, loan_v3_rows),
            "lineage": FakeLineageRepo(downstream_bfs("loan_applications", lineage_edges)),
            "pipeline_logs": FakePipelineLogRepo(pipeline_failures),
            "audit": audit,
            "dry_run": dry_run,
        },
    )
    assert state["final_status"] == "proposed"
    assert workflow.rows["wf-1"]["status"] == "proposed"
    assert len(audit.entries) == 3

