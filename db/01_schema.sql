CREATE TABLE IF NOT EXISTS schema_snapshots (
  id            SERIAL PRIMARY KEY,
  table_name    TEXT        NOT NULL,
  column_name   TEXT        NOT NULL,
  data_type     TEXT        NOT NULL,
  is_nullable   BOOLEAN     NOT NULL DEFAULT TRUE,
  snapshot_ts   TIMESTAMPTZ NOT NULL,
  snapshot_tag  TEXT        NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_ss_table_ts
  ON schema_snapshots(table_name, snapshot_ts DESC);

CREATE INDEX IF NOT EXISTS idx_ss_table_tag
  ON schema_snapshots(table_name, snapshot_tag);

CREATE TABLE IF NOT EXISTS lineage_edges (
  id           SERIAL PRIMARY KEY,
  source_node  TEXT NOT NULL,
  target_node  TEXT NOT NULL,
  edge_type    TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_le_source ON lineage_edges(source_node);

CREATE TABLE IF NOT EXISTS pipeline_job_logs (
  id           SERIAL PRIMARY KEY,
  job_name     TEXT        NOT NULL,
  status       TEXT        NOT NULL,
  error_msg    TEXT,
  started_at   TIMESTAMPTZ NOT NULL,
  finished_at  TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_pjl_job_ts
  ON pipeline_job_logs(job_name, started_at DESC);

CREATE TABLE IF NOT EXISTS agent_audit_log (
  id             SERIAL PRIMARY KEY,
  workflow_id    TEXT        NOT NULL,
  agent_name     TEXT        NOT NULL,
  step           TEXT        NOT NULL,
  input_summary  TEXT        NOT NULL,
  output_json    JSONB       NOT NULL,
  confidence     NUMERIC(4,3),
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_aal_workflow
  ON agent_audit_log(workflow_id, created_at ASC);

CREATE TABLE IF NOT EXISTS dry_run_results (
  id              SERIAL PRIMARY KEY,
  workflow_id     TEXT        NOT NULL,
  proposal_id     TEXT        NOT NULL,
  migration_sql   TEXT        NOT NULL,
  dry_run_passed  BOOLEAN     NOT NULL,
  error_msg       TEXT,
  executed_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_drr_workflow
  ON dry_run_results(workflow_id, executed_at DESC);

CREATE TABLE IF NOT EXISTS workflow_runs (
  workflow_id      TEXT PRIMARY KEY,
  table_name       TEXT NOT NULL,
  from_snapshot    TEXT NOT NULL,
  to_snapshot      TEXT NOT NULL,
  status           TEXT NOT NULL,
  current_step     TEXT,
  challenge_count  INTEGER NOT NULL DEFAULT 0,
  finding_json     JSONB,
  diagnosis_json   JSONB,
  proposal_json    JSONB,
  error_msg        TEXT,
  started_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  completed_at     TIMESTAMPTZ
);

