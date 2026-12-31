# SPDX-License-Identifier: Apache-2.0
"""Deterministic undirected network topologies and shortest-path routing."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field


@dataclass
class Topology:
    name: str
    adjacency: dict[str, set[str]] = field(default_factory=dict)

    def add_node(self, node: str) -> None:
        self.adjacency.setdefault(node, set())

    def add_edge(self, left: str, right: str) -> None:
        if left == right:
            raise ValueError("self-links are not supported")
        self.add_node(left)
        self.add_node(right)
        self.adjacency[left].add(right)
        self.adjacency[right].add(left)

    @property
    def nodes(self) -> tuple[str, ...]:
        return tuple(sorted(self.adjacency))

    @property
    def edges(self) -> tuple[tuple[str, str], ...]:
        return tuple(sorted((a, b) for a in self.adjacency for b in self.adjacency[a] if a < b))

    def shortest_path(self, source: str, destination: str) -> tuple[str, ...]:
        if source not in self.adjacency or destination not in self.adjacency:
            raise KeyError("source or destination is not in the topology")
        if source == destination:
            return (source,)
        queue = deque([source])
        previous: dict[str, str | None] = {source: None}
        while queue:
            current = queue.popleft()
            for neighbor in sorted(self.adjacency[current]):
                if neighbor in previous:
                    continue
                previous[neighbor] = current
                if neighbor == destination:
                    path = [destination]
                    while path[-1] != source:
                        parent = previous[path[-1]]
                        assert parent is not None
                        path.append(parent)
                    return tuple(reversed(path))
                queue.append(neighbor)
        raise ValueError(f"no route from {source!r} to {destination!r}")


def ring(count: int) -> Topology:
    if count < 2:
        raise ValueError("ring requires at least two nodes")
    graph = Topology("ring")
    for i in range(count):
        graph.add_edge(f"n{i}", f"n{(i + 1) % count}")
    return graph


def mesh(rows: int, columns: int, wrap: bool = False) -> Topology:
    if rows < 1 or columns < 1 or (rows * columns) < 2:
        raise ValueError("mesh requires at least two nodes")
    graph = Topology("torus" if wrap else "mesh")
    node = lambda r, c: f"n{r}_{c}"
    for r in range(rows):
        for c in range(columns):
            graph.add_node(node(r, c))
            if c + 1 < columns:
                graph.add_edge(node(r, c), node(r, c + 1))
            if r + 1 < rows:
                graph.add_edge(node(r, c), node(r + 1, c))
    if wrap:
        if columns > 2:
            for r in range(rows):
                graph.add_edge(node(r, 0), node(r, columns - 1))
        if rows > 2:
            for c in range(columns):
                graph.add_edge(node(0, c), node(rows - 1, c))
    return graph


def fully_connected(count: int) -> Topology:
    if count < 2:
        raise ValueError("fully connected topology requires at least two nodes")
    graph = Topology("fully_connected")
    for i in range(count):
        graph.add_node(f"n{i}")
    for i in range(count):
        for j in range(i + 1, count):
            graph.add_edge(f"n{i}", f"n{j}")
    return graph
