from __future__ import annotations

from agents.nodes import challenge_node, detective_node, diagnostician_node, escalate_node, surgeon_node
from agents.routing import route_after_challenge
from agents.state import GraphState


class CompiledWorkflowGraph:
    def invoke(self, state: GraphState) -> GraphState:
        state = detective_node(state)
        if state.get("final_status") == "skipped":
            return state
        while True:
            state = diagnostician_node(state)
            state = surgeon_node(state)
            route = route_after_challenge(state)
            state = challenge_node(state)
            if route == "retry":
                continue
            if route == "escalate":
                return escalate_node(state)
            return state


def build_graph() -> CompiledWorkflowGraph:
    return CompiledWorkflowGraph()

