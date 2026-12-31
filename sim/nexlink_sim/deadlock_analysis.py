# SPDX-License-Identifier: Apache-2.0
"""Static channel-dependency analysis for minimal adaptive routing.

A dependency A -> B means a packet may hold directed channel A while
requesting directed channel B. A directed cycle in this union graph is a
potential wormhole deadlock dependency cycle, not proof that a deadlock will
occur. An acyclic channel-dependency graph is a sufficient deadlock-avoidance
condition under the usual assumptions: fixed routing relation, no hidden
resource dependencies, and the modeled channel/VC class semantics.
"""
from __future__ import annotations

from collections.abc import Iterable

from .topology import Topology

Channel = tuple[str, str]
Dependency = tuple[Channel, Channel]


def minimal_channel_dependencies(
    topology: Topology,
    destinations: Iterable[str] | None = None,
) -> tuple[Dependency, ...]:
    """Build the union CDG for every legal minimal-routing turn."""
    targets = tuple(sorted(set(destinations if destinations is not None else topology.nodes)))
    unknown = set(targets) - set(topology.nodes)
    if unknown:
        raise KeyError(f"destinations not in topology: {sorted(unknown)}")

    dependencies: set[Dependency] = set()
    for destination in targets:
        distances: dict[str, int] = {}
        for node in topology.nodes:
            try:
                distances[node] = len(topology.shortest_path(node, destination)) - 1
            except ValueError:
                continue

        for router in topology.nodes:
            if router not in distances or distances[router] == 0:
                continue
            outgoing = tuple(
                (router, neighbor)
                for neighbor in sorted(topology.adjacency[router])
                if distances.get(neighbor) == distances[router] - 1
            )
            incoming = tuple(
                (neighbor, router)
                for neighbor in sorted(topology.adjacency[router])
                if distances.get(neighbor) == distances[router] + 1
            )
            for input_channel in incoming:
                for output_channel in outgoing:
                    dependencies.add((input_channel, output_channel))

    return tuple(sorted(dependencies))


def _strongly_connected_components(
    nodes: set[Channel],
    adjacency: dict[Channel, set[Channel]],
) -> tuple[tuple[Channel, ...], ...]:
    """Tarjan SCC decomposition with deterministic traversal order."""
    index = 0
    indices: dict[Channel, int] = {}
    lowlink: dict[Channel, int] = {}
    stack: list[Channel] = []
    on_stack: set[Channel] = set()
    components: list[tuple[Channel, ...]] = []

    def visit(node: Channel) -> None:
        nonlocal index
        indices[node] = index
        lowlink[node] = index
        index += 1
        stack.append(node)
        on_stack.add(node)

        for neighbor in sorted(adjacency.get(node, set())):
            if neighbor not in indices:
                visit(neighbor)
                lowlink[node] = min(lowlink[node], lowlink[neighbor])
            elif neighbor in on_stack:
                lowlink[node] = min(lowlink[node], indices[neighbor])

        if lowlink[node] == indices[node]:
            component: list[Channel] = []
            while True:
                member = stack.pop()
                on_stack.remove(member)
                component.append(member)
                if member == node:
                    break
            components.append(tuple(sorted(component)))

    for node in sorted(nodes):
        if node not in indices:
            visit(node)

    return tuple(sorted(components))


def analyze_minimal_routing_dependencies(
    topology: Topology,
    destinations: Iterable[str] | None = None,
) -> dict[str, object]:
    """Report possible channel-dependency cycles in minimal adaptive routing."""
    targets = tuple(sorted(set(destinations if destinations is not None else topology.nodes)))
    dependencies = minimal_channel_dependencies(topology, targets)
    nodes = {channel for dependency in dependencies for channel in dependency}
    adjacency: dict[Channel, set[Channel]] = {}
    for source, target in dependencies:
        adjacency.setdefault(source, set()).add(target)

    components = _strongly_connected_components(nodes, adjacency)
    cyclic = tuple(
        component for component in components
        if len(component) > 1
        or (component and component[0] in adjacency.get(component[0], set()))
    )
    return {
        "topology": topology.name,
        "destination_scope": list(targets),
        "channel_count": len(nodes),
        "dependency_count": len(dependencies),
        "strongly_connected_components": [
            [[left, right] for left, right in component]
            for component in components
        ],
        "potential_deadlock_cycles": [
            [[left, right] for left, right in component]
            for component in cyclic
        ],
        "channel_dependency_acyclic": not cyclic,
        "interpretation": (
            "Acyclic union channel-dependency graph: sufficient deadlock "
            "avoidance under documented wormhole-routing assumptions."
            if not cyclic else
            "Cyclic union channel-dependency graph: potential deadlock "
            "dependencies exist; this is not proof of an observed deadlock."
        ),
        "limitations": [
            "Static union over legal minimal turns; does not model traffic reachability or timing.",
            "Does not include virtual-channel classes or escape transitions.",
            "A cycle is a necessary warning, not proof of an executable deadlock.",
            "Acyclicity is only sufficient under the modeled resource and routing assumptions.",
        ],
    }
