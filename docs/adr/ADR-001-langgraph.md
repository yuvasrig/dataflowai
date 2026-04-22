# ADR-001: LangGraph for agent orchestration

Use LangGraph-style explicit graph orchestration for the Detective, Diagnostician, Surgeon, challenge, and escalation flow. The implementation exposes a compiled graph wrapper so local tests remain deterministic while preserving the graph contract.

