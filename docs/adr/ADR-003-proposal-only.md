# ADR-003: Proposal-only remediation

DataflowAI v1 generates proposals but never applies production changes. Every migration requires human review and must pass dry-run validation before it is exposed by the API.

