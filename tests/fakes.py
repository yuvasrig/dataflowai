from __future__ import annotations

from datetime import datetime, timezone

from services.diff import diff_snapshots


class FakeAuditRepo:
    def __init__(self):
        self.entries = []

    def append_entry(self, workflow_id, agent_name, step, output_json, confidence, input_summary=""):
        self.entries.append(
            {
                "workflow_id": workflow_id,
                "agent_name": agent_name,
                "step": step,
                "output_json": output_json,
                "confidence": confidence,
                "created_at": datetime.now(timezone.utc),
            }
        )

    def list_entries(self, workflow_id):
        return [entry for entry in self.entries if entry["workflow_id"] == workflow_id]


class FakeDryRunRepo:
    def __init__(self):
        self.results = []

    def record_result(self, workflow_id, proposal_id, migration_sql, dry_run_passed, error_msg):
        self.results.append(
            {
                "workflow_id": workflow_id,
                "proposal_id": proposal_id,
                "migration_sql": migration_sql,
                "dry_run_passed": dry_run_passed,
                "error_msg": error_msg,
            }
        )

    def get_latest_result(self, workflow_id):
        for result in reversed(self.results):
            if result["workflow_id"] == workflow_id:
                return result
        return None


class FakeSchemaRepo:
    def __init__(self, v2_rows, v3_rows):
        self.v2_rows = v2_rows
        self.v3_rows = v3_rows

    def get_snapshot(self, table_name, snapshot_tag):
        return self.v2_rows if snapshot_tag == "v2" else self.v3_rows

    def get_snapshot_timestamp(self, table_name, snapshot_tag):
        return datetime(2026, 4, 22, tzinfo=timezone.utc)

    def diff_snapshots(self, table_name, from_snapshot, to_snapshot):
        return diff_snapshots(table_name, from_snapshot, to_snapshot, self.v2_rows, self.v3_rows)


class FakeLineageRepo:
    def __init__(self, nodes):
        self.nodes = nodes

    def get_downstream_nodes_bfs(self, source_node):
        return self.nodes


class FakePipelineLogRepo:
    def __init__(self, failures):
        self.failures = failures

    def get_failures_in_window(self, start_ts, end_ts, related_jobs=None):
        return self.failures


class FakeWorkflowRepo:
    def __init__(self):
        self.rows = {}

    def create_workflow(self, workflow_id, table_name, from_snapshot, to_snapshot):
        self.rows[workflow_id] = {
            "workflow_id": workflow_id,
            "table_name": table_name,
            "from_snapshot": from_snapshot,
            "to_snapshot": to_snapshot,
            "status": "queued",
            "challenge_count": 0,
            "finding_json": None,
            "diagnosis_json": None,
            "proposal_json": None,
            "error_msg": None,
        }

    def update_state(self, workflow_id, **kwargs):
        self.rows[workflow_id].update(kwargs)

    def get_workflow(self, workflow_id):
        return self.rows.get(workflow_id)

