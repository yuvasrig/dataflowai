from __future__ import annotations

from agents.state import GraphState

MAX_CHALLENGES = 2
CHALLENGE_CONFIDENCE_THRESHOLD = 0.70


def route_after_challenge(state: GraphState) -> str:
    if state.get("challenge_count", 0) >= MAX_CHALLENGES:
        return "escalate"

    diagnosis = state.get("diagnosis")
    proposal = state.get("proposal")
    if diagnosis is None or diagnosis.confidence < CHALLENGE_CONFIDENCE_THRESHOLD:
        return "retry"
    if proposal and proposal.proposal_type == "manual_review":
        return "retry"
    return "proceed"

