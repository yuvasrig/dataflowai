from __future__ import annotations

from agents.routing import MAX_CHALLENGES, route_after_challenge
from agents.state import DiagnosticResult, RemediationProposal


def _diagnosis(confidence):
    return DiagnosticResult("wf", "cause", [], [], [], confidence, "reasoning")


def _proposal(kind="migration_sql"):
    return RemediationProposal("wf", "p1", kind, "sql", None, "rationale", True, None, 0.8, "")


def test_route_after_challenge_retry_escalate_and_proceed():
    assert route_after_challenge({"challenge_count": 0, "diagnosis": _diagnosis(0.5)}) == "retry"
    assert (
        route_after_challenge(
            {"challenge_count": 0, "diagnosis": _diagnosis(0.9), "proposal": _proposal("manual_review")}
        )
        == "retry"
    )
    assert route_after_challenge({"challenge_count": MAX_CHALLENGES, "diagnosis": _diagnosis(0.9)}) == "escalate"
    assert (
        route_after_challenge(
            {"challenge_count": 0, "diagnosis": _diagnosis(0.9), "proposal": _proposal()}
        )
        == "proceed"
    )

