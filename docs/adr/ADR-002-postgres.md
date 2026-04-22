# ADR-002: Postgres as source of truth

Use PostgreSQL 15 as the durable store for schema snapshots, lineage, pipeline logs, workflow state, audit entries, and dry-run results. This keeps workflow recovery and audit reads backed by one transactional system.

