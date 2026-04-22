# Traceability

| Spec area | Primary code area | Test focus |
|---|---|---|
| DB schema and seed data | `db/01_schema.sql`, `db/02_seed.sql` | Docker and SQL verification |
| Repositories | `repositories/postgres.py` | Repository contracts |
| Diff engine | `services/diff.py` | `tests/test_core_logic.py` |
| Lineage BFS | `services/lineage.py` | `tests/test_core_logic.py` |
| Pipeline logs | `services/pipeline_logs.py` | `tests/test_core_logic.py` |
| Detective | `agents/nodes.py`, `agents/prompts.py` | `tests/test_agents.py` |
| Diagnostician | `agents/nodes.py`, `agents/prompts.py` | `tests/test_agents.py` |
| Surgeon and dry run | `agents/nodes.py`, `services/dry_run.py` | `tests/test_agents.py` |
| Routing | `agents/routing.py` | `tests/test_routing.py` |
| Workflow APIs | `api/routers/workflows.py` | `tests/test_api.py` |
| Observability | `observability/tracing.py` | Trace file and LangFuse-ready metadata |

