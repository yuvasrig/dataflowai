# ADR-004: Immutable audit log

Agent decisions are appended to `agent_audit_log` and are never updated in place. This gives governance stakeholders a stable event trail for every workflow ID.

