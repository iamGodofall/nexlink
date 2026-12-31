# SPDX-License-Identifier: Apache-2.0
"""Channel-dependency analysis for candidate routing paths.

A directed channel is an ordered physical hop (u, v). If a route uses
(u, v) immediately before (v, w), it creates a dependency from channel
(u, v) to channel (v, w).

A cycle in this graph is a potential deadlock condition for common
wormhole-style resource allocation. It is not proof that a particular
implementation will deadlock: buffering, virtual channels, allocation
rules, and traffic reachability also matter.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable

from .topology import Topology

Channel = tuple[str, str]


def _strongly_connected_components(
    graph: dict[Channel, set[Channel]],
) -> list[tuple[Channel, ...]]:
    index = 0
    indices: dict[Channel, int] = {}
    lowlinks: dict[Channel, int] = {}
    stack: list[Channel] = []
    on_stack: set[Channel] = set()
    components: list[tuple[Channel, ...]] = []

    def visit(node: Channel) -> None:
        nonlocal index
        indices[node] = index
        lowlinks[node] = index
        index += 1
        stack.append(node)
        on_stack.add(node)

        for neighbor in sorted(graph.get(node, set())):
            if neighbor not in indices:
                visit(neighbor)
                lowlinks[node] = min(lowlinks[node], lowlinks[neighbor])
            elif neighbor in on_stack:
                lowlinks[node] = min(lowlinks[node], indices[neighbor])

        if lowlinks[node] == indices[node]:
            component: list[Channel] = []
            while True:
                member = stack.pop()
                on_stack.remove(member)
                component.append(member)
                if member == node:
                    break
            components.append(tuple(sorted(component)))

    nodes = set(graph)
    for neighbors in graph.values():
        nodes.update(neighbors)
    for node in sorted(nodes):
        if node not in indices:
            visit(node)
    return sorted(components)


def analyze_channel_dependencies(
    topology: Topology,
    routes: Iterable[tuple[str, ...]],
) -> dict[str, object]:
    """Build the channel-dependency graph and identify cyclic components.

    Routes are node sequences, for example ("n0", "n1", "n2"). Every
    consecutive pair must be an edge in the supplied topology.
    """
    dependencies: dict[Channel, set[Channel]] = defaultdict(set)
    route_count = 0
    channel_uses = 0

    for route in routes:
        route_count += 1
        if len(route) < 2:
            raise ValueError("each route must contain at least one hop")
        channels: list[Channel] = []
        for left, right in zip(route, route[1:]):
            if left not in topology.adjacency or right not in topology.adjacency[left]:
                raise ValueError(f"route contains non-edge {left!r}->{right!r}")
            channels.append((left, right))
            dependencies.setdefault((left, right), set())
            channel_uses += 1
        for first, second in zip(channels, channels[1:]):
            dependencies[first].add(second)

    components = _strongly_connected_components(dict(dependencies))
    cyclic_components = [
        component
        for component in components
        if len(component) > 1
        or (len(component) == 1 and component[0] in dependencies.get(component[0], set()))
    ]

    return {
        "route_count": route_count,
        "channel_count": len(dependencies),
        "channel_uses": channel_uses,
        "dependency_count": sum(len(v) for v in dependencies.values()),
        "acyclic": not cyclic_components,
        "potential_deadlock_components": [
            [[left, right] for left, right in component]
            for component in cyclic_components
        ],
        "dependencies": [
            {
                "from": [left, right],
                "to": [[a, b] for a, b in sorted(targets)],
            }
            for (left, right), targets in sorted(dependencies.items())
        ],
        "interpretation": (
            "No cycle exists in the analyzed channel-dependency graph."
            if not cyclic_components
            else "Cycles indicate potential deadlock dependencies; this is not proof of an actual deadlock."
        ),
    }


def analyze_shortest_path_routing(topology: Topology) -> dict[str, object]:
    """Analyze deterministic shortest paths for every ordered node pair.

    This is broader than analyzing only a sampled/generated workload: every
    source-destination pair is included. It still analyzes one deterministic
    shortest path per pair, not every equal-cost path or adaptive route.
    """
    routes = tuple(
        topology.shortest_path(source, destination)
        for source in topology.nodes
        for destination in topology.nodes
        if source != destination
    )
    result = analyze_channel_dependencies(topology, routes)
    result["analysis_scope"] = "one deterministic shortest path for every ordered source-destination pair"
    result["ordered_pairs"] = len(routes)
    result["routing_policy"] = "topology.shortest_path"
    result["coverage_limitations"] = [
        "does not enumerate alternative equal-cost shortest paths",
        "does not analyze adaptive or fault-recovery routes",
        "does not model virtual channels, buffers, credits, or allocator state",
    ]
    return result
