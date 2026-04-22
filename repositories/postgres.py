from __future__ import annotations

import json
import os
from contextlib import contextmanager
from datetime import datetime
from typing import Any, Iterator

try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:  # pragma: no cover - exercised only before dependencies are installed.
    psycopg = None
    dict_row = None

from agents.state import SchemaDiff, to_jsonable
from services.diff import diff_snapshots


def database_url() -> str:
    return os.getenv(
        "DATABASE_URL",
        "postgresql://dataflowai:dataflowai@localhost:5432/dataflowai",
    )


@contextmanager
def connect() -> Iterator[Any]:
    if psycopg is None:
        raise RuntimeError("psycopg is not installed")
    with psycopg.connect(database_url(), row_factory=dict_row) as conn:
        yield conn


def _json(value: Any) -> str:
    return json.dumps(to_jsonable(value))


class SchemaRepository:
    def __init__(self, conn: Any | None = None):
        self.conn = conn

    @contextmanager
    def _conn(self):
        if self.conn is not None:
            yield self.conn
        else:
            with connect() as conn:
                yield conn

    def get_snapshot(self, table_name: str, snapshot_tag: str) -> list[dict[str, Any]]:
        with self._conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT table_name, column_name, data_type, is_nullable, snapshot_ts, snapshot_tag
                    FROM schema_snapshots
                    WHERE table_name = %s AND snapshot_tag = %s
                    ORDER BY column_name ASC
                    """,
                    (table_name, snapshot_tag),
                )
                return list(cur.fetchall())

    def get_snapshot_timestamp(self, table_name: str, snapshot_tag: str) -> datetime | None:
        with self._conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT MIN(snapshot_ts) AS snapshot_ts
                    FROM schema_snapshots
                    WHERE table_name = %s AND snapshot_tag = %s
                    """,
                    (table_name, snapshot_tag),
                )
                row = cur.fetchone()
                return row["snapshot_ts"] if row and row["snapshot_ts"] else None

    def diff_snapshots(self, table_name: str, from_snapshot: str, to_snapshot: str) -> SchemaDiff:
        baseline = self.get_snapshot(table_name, from_snapshot)
        target = self.get_snapshot(table_name, to_snapshot)
        if not baseline or not target:
            raise ValueError(f"Missing snapshot rows for {table_name} {from_snapshot}->{to_snapshot}")
        return diff_snapshots(table_name, from_snapshot, to_snapshot, baseline, target)


class LineageRepository:
    def __init__(self, conn: Any | None = None):
        self.conn = conn

    @contextmanager
    def _conn(self):
        if self.conn is not None:
            yield self.conn
        else:
            with connect() as conn:
                yield conn

    def list_edges(self) -> list[dict[str, Any]]:
        with self._conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT source_node, target_node, edge_type
                    FROM lineage_edges
                    ORDER BY id ASC
                    """
                )
                return list(cur.fetchall())

    def get_downstream_nodes_bfs(self, source_node: str) -> list[str]:
        from services.lineage import downstream_bfs

        return downstream_bfs(source_node, self.list_edges())


class PipelineLogRepository:
    def __init__(self, conn: Any | None = None):
        self.conn = conn

    @contextmanager
    def _conn(self):
        if self.conn is not None:
            yield self.conn
        else:
            with connect() as conn:
                yield conn

    def get_failures_in_window(
        self,
        start_ts: datetime,
        end_ts: datetime,
        related_jobs: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        related_jobs = related_jobs or []
        with self._conn() as conn:
            with conn.cursor() as cur:
                if related_jobs:
                    cur.execute(
                        """
                        SELECT job_name, status, error_msg, started_at, finished_at
                        FROM pipeline_job_logs
                        WHERE started_at BETWEEN %s AND %s
                          AND job_name = ANY(%s)
                          AND status IN ('failed', 'skipped')
                        ORDER BY started_at ASC, job_name ASC
                        """,
                        (start_ts, end_ts, related_jobs),
                    )
                else:
                    cur.execute(
                        """
                        SELECT job_name, status, error_msg, started_at, finished_at
                        FROM pipeline_job_logs
                        WHERE started_at BETWEEN %s AND %s
                          AND status IN ('failed', 'skipped')
                        ORDER BY started_at ASC, job_name ASC
                        """,
                        (start_ts, end_ts),
                    )
                return list(cur.fetchall())


class WorkflowRepository:
    def __init__(self, conn: Any | None = None):
        self.conn = conn

    @contextmanager
    def _conn(self):
        if self.conn is not None:
            yield self.conn
        else:
            with connect() as conn:
                yield conn

    def create_workflow(
        self, workflow_id: str, table_name: str, from_snapshot: str, to_snapshot: str
    ) -> None:
        with self._conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO workflow_runs (
                      workflow_id, table_name, from_snapshot, to_snapshot, status, current_step
                    )
                    VALUES (%s, %s, %s, %s, 'queued', 'queued')
                    """,
                    (workflow_id, table_name, from_snapshot, to_snapshot),
                )
            conn.commit()

    def update_state(self, workflow_id: str, **kwargs: Any) -> None:
        allowed = {
            "status",
            "current_step",
            "challenge_count",
            "finding_json",
            "diagnosis_json",
            "proposal_json",
            "error_msg",
            "completed_at",
        }
        fields = [field for field in kwargs if field in allowed]
        if not fields:
            return
        assignments = ", ".join(
            f"{field} = %s::jsonb" if field.endswith("_json") else f"{field} = %s"
            for field in fields
        )
        values = [_json(kwargs[field]) if field.endswith("_json") else kwargs[field] for field in fields]
        values.append(workflow_id)
        with self._conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"UPDATE workflow_runs SET {assignments} WHERE workflow_id = %s",
                    values,
                )
            conn.commit()

    def get_workflow(self, workflow_id: str) -> dict[str, Any] | None:
        with self._conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM workflow_runs WHERE workflow_id = %s", (workflow_id,))
                return cur.fetchone()


class AuditRepository:
    def __init__(self, conn: Any | None = None):
        self.conn = conn

    @contextmanager
    def _conn(self):
        if self.conn is not None:
            yield self.conn
        else:
            with connect() as conn:
                yield conn

    def append_entry(
        self,
        workflow_id: str,
        agent_name: str,
        step: str,
        output_json: dict[str, Any],
        confidence: float | None,
        input_summary: str = "",
    ) -> None:
        with self._conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO agent_audit_log (
                      workflow_id, agent_name, step, input_summary, output_json, confidence
                    )
                    VALUES (%s, %s, %s, %s, %s::jsonb, %s)
                    """,
                    (workflow_id, agent_name, step, input_summary or step, _json(output_json), confidence),
                )
            conn.commit()

    def list_entries(self, workflow_id: str) -> list[dict[str, Any]]:
        with self._conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT agent_name, step, confidence, output_json, created_at
                    FROM agent_audit_log
                    WHERE workflow_id = %s
                    ORDER BY created_at ASC, id ASC
                    """,
                    (workflow_id,),
                )
                return list(cur.fetchall())


class DryRunRepository:
    def __init__(self, conn: Any | None = None):
        self.conn = conn

    @contextmanager
    def _conn(self):
        if self.conn is not None:
            yield self.conn
        else:
            with connect() as conn:
                yield conn

    def record_result(
        self,
        workflow_id: str,
        proposal_id: str,
        migration_sql: str,
        dry_run_passed: bool,
        error_msg: str | None,
    ) -> None:
        with self._conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO dry_run_results (
                      workflow_id, proposal_id, migration_sql, dry_run_passed, error_msg
                    )
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (workflow_id, proposal_id, migration_sql, dry_run_passed, error_msg),
                )
            conn.commit()

    def get_latest_result(self, workflow_id: str) -> dict[str, Any] | None:
        with self._conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT workflow_id, proposal_id, migration_sql, dry_run_passed, error_msg, executed_at
                    FROM dry_run_results
                    WHERE workflow_id = %s
                    ORDER BY executed_at DESC, id DESC
                    LIMIT 1
                    """,
                    (workflow_id,),
                )
                return cur.fetchone()
