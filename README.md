# DataflowAI

DataflowAI detects breaking schema drift, diagnoses downstream impact, and generates safe remediation proposals with dry-run gating and an immutable audit trail.

## Architecture

```mermaid
flowchart LR
  Client["Client or demo script"] --> API["FastAPI"]
  API --> Workflow["Workflow runner"]
  Workflow --> Repos["Repository layer"]
  Repos --> Postgres["PostgreSQL 15"]
  Workflow --> Detective["Detective"]
  Detective --> Diagnostician["Diagnostician"]
  Diagnostician --> Surgeon["Surgeon"]
  Surgeon --> DryRun["Dry-run validator"]
  Detective --> Audit["agent_audit_log"]
  Diagnostician --> Audit
  Surgeon --> Audit
  Workflow --> LangFuse["LangFuse traces"]
```

## Local Setup

1. Copy environment defaults:

   ```bash
   cp .env.example .env
   ```

2. Start the stack:

   ```bash
   docker compose up --build
   ```

3. Check health:

   ```bash
   curl http://localhost:8000/health
   ```

Expected response:

```json
{"status":"ok","db":"connected"}
```

## Demo

Run the complete trigger, poll, audit, and proposal flow:

```bash
bash scripts/demo.sh
```

The seeded `loan_applications` `v2 -> v3` workflow should finish with `final_status = proposed` and expose a reversible migration proposal only after dry-run validation passes.

## Development

Install dependencies locally:

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
pytest
```

Key files:

- `db/01_schema.sql` and `db/02_seed.sql`: DDL and demo data
- `repositories/postgres.py`: SQL data access layer
- `services/`: deterministic diff, lineage, logs, dry-run, workflow orchestration
- `agents/`: state models, prompts, structured output, nodes, routing
- `api/`: FastAPI request and response boundary
- `tests/`: spec-derived automated coverage

## API

Trigger:

```bash
curl -X POST http://localhost:8000/workflows/trigger \
  -H 'Content-Type: application/json' \
  -d '{"table_name":"loan_applications","from_snapshot":"v2","to_snapshot":"v3"}'
```

Read status:

```bash
curl http://localhost:8000/workflows/<workflow_id>
```

Read audit trail:

```bash
curl http://localhost:8000/workflows/<workflow_id>/audit
```

Read gated proposal:

```bash
curl http://localhost:8000/workflows/<workflow_id>/proposal
```

## Phase 2 Roadmap

- Add an approval API for human review decisions
- Add RBAC and multi-tenant workflow isolation
- Support schema discovery from live warehouses
- Support dbt artifact ingestion for richer lineage
- Add a UI for workflow review and remediation approval
- Expand dry-run simulation beyond the current v1 allowlist

