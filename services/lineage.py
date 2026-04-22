from __future__ import annotations

from collections import defaultdict, deque


def downstream_bfs(source_node: str, edges: list[dict[str, str]]) -> list[str]:
    adjacency: dict[str, list[str]] = defaultdict(list)
    for edge in edges:
        adjacency[edge["source_node"]].append(edge["target_node"])
    seen = {source_node}
    queue: deque[str] = deque(adjacency.get(source_node, []))
    result: list[str] = []
    while queue:
        node = queue.popleft()
        if node in seen:
            continue
        seen.add(node)
        result.append(node)
        queue.extend(adjacency.get(node, []))
    return result
