from __future__ import annotations

from datetime import datetime, timezone

from fastapi.testclient import TestClient

from api.main import app


class RepoFactory:
    rows = {
        "11111111-1111-1111-1111-111111111111": {
            "workflow_id": "11111111-1111-1111-1111-111111111111",
            "status": "proposed",
            "challenge_count": 0,
            "finding_json": {
                "table_name": "loan_applications",
                "severity": "critical",
                "confidence": 0.96,
                "affected_nodes": ["stg_loan_applications"],
                "diff": {
                    "has_breaking": True,
                    "changes": [
                        {
                            "column_name": "income",
                            "change_type": "dropped",
                            "old_value": "numeric",
                            "new_value": None,
                        }
                    ],
                },
            },
            "diagnosis_json": {
                "root_cause": "cause",
                "confidence": 0.88,
                "correlated_failures": ["stg_loan_applications"],
                "blast_radius": ["stg_loan_applications"],
                "evidence": ["evidence"],
            },
            "proposal_json": {
                "proposal_id": "p1",
                "proposal_type": "migration_sql",
                "migration_sql": "ALTER TABLE x ADD COLUMN y text; -- ROLLBACK SQL",
                "dbt_model_patch": None,
                "rationale": "safe",
                "dry_run_passed": True,
            },
        }
    }

    def create_workflow(self, workflow_id, table_name, from_snapshot, to_snapshot):
        self.rows[workflow_id] = {
            "workflow_id": workflow_id,
            "status": "queued",
            "challenge_count": 0,
            "finding_json": None,
            "diagnosis_json": None,
            "proposal_json": None,
        }

    def get_workflow(self, workflow_id):
        return self.rows.get(workflow_id)


class AuditFactory:
    def list_entries(self, workflow_id):
        return [
            {
                "agent_name": "detective",
                "step": "finding",
                "confidence": 0.96,
                "output_json": {"ok": True},
                "created_at": datetime(2026, 4, 22, tzinfo=timezone.utc),
            }
        ]


class DryRunFactory:
    fail = False

    def get_latest_result(self, workflow_id):
        return {"dry_run_passed": not self.fail}


def test_api_contracts(monkeypatch):
    import api.main as main
    import api.routers.workflows as workflows

    monkeypatch.setattr(main, "check_db", lambda: True)
    monkeypatch.setattr(workflows, "WorkflowRepository", RepoFactory)
    monkeypatch.setattr(workflows, "AuditRepository", AuditFactory)
    monkeypatch.setattr(workflows, "DryRunRepository", DryRunFactory)
    monkeypatch.setattr(workflows, "run_workflow", lambda *args, **kwargs: None)

    client = TestClient(app)
    health = client.get("/health")
    assert health.status_code == 200

    trigger = client.post(
        "/workflows/trigger",
        json={"table_name": "loan_applications", "from_snapshot": "v2", "to_snapshot": "v3"},
    )
    assert trigger.status_code == 202
    assert "workflow_id" in trigger.json()

    status = client.get("/workflows/11111111-1111-1111-1111-111111111111")
    assert status.status_code == 200
    assert status.json()["finding"]["severity"] == "critical"

    audit = client.get("/workflows/11111111-1111-1111-1111-111111111111/audit")
    assert audit.status_code == 200
    assert audit.json()["entries"][0]["agent_name"] == "detective"

    proposal = client.get("/workflows/11111111-1111-1111-1111-111111111111/proposal")
    assert proposal.status_code == 200

