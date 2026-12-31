# SPDX-License-Identifier: Apache-2.0
"""Deterministic traffic demands and shortest-path link-load analysis.

This is a topology/load estimator, not a cycle-accurate or queueing simulator.
It does not model latency, arbitration, buffers, credits, retries, or PHY overhead.
"""
from __future__ import annotations

from dataclasses import dataclass
from .topology import Topology


@dataclass(frozen=True)
class Demand:
    source: str
    destination: str
    flits: int
    release_cycle: int = 0

    def __post_init__(self) -> None:
        if self.flits <= 0:
            raise ValueError("flits must be positive")
        if not isinstance(self.release_cycle, int) or isinstance(self.release_cycle, bool) or self.release_cycle < 0:
            raise ValueError("release_cycle must be an integer >= 0")


def all_to_all(nodes: tuple[str, ...], flits: int = 1) -> tuple[Demand, ...]:
    return tuple(Demand(src, dst, flits) for src in nodes for dst in nodes if src != dst)


def permutation(nodes: tuple[str, ...], offset: int = 1, flits: int = 1) -> tuple[Demand, ...]:
    if not nodes:
        raise ValueError("nodes cannot be empty")
    if len(nodes) < 2:
        raise ValueError("permutation traffic requires at least two nodes")
    shift = offset % len(nodes)
    if shift == 0:
        raise ValueError("offset must map each node to a different node")
    return tuple(Demand(node, nodes[(i + shift) % len(nodes)], flits) for i, node in enumerate(nodes))


def analyze_load(topology: Topology, demands: tuple[Demand, ...]) -> dict[str, object]:
    edge_load: dict[tuple[str, str], int] = {edge: 0 for edge in topology.edges}
    total_flits = 0
    total_flit_hops = 0
    for demand in demands:
        path = topology.shortest_path(demand.source, demand.destination)
        total_flits += demand.flits
        hops = len(path) - 1
        total_flit_hops += demand.flits * hops
        for left, right in zip(path, path[1:]):
            edge = tuple(sorted((left, right)))
            edge_load[edge] += demand.flits
    busiest = max(edge_load.values(), default=0)
    return {
        "topology": topology.name,
        "node_count": len(topology.nodes),
        "edge_count": len(topology.edges),
        "demand_count": len(demands),
        "offered_flits": total_flits,
        "flit_hops": total_flit_hops,
        "maximum_edge_load_flits": busiest,
        "edge_load_flits": {f"{a}--{b}": value for (a, b), value in sorted(edge_load.items())},
    }


def incast(sources: tuple[str, ...], destination: str, flits: int = 1,
           release_cycle: int = 0) -> tuple[Demand, ...]:
    """Generate a synchronized many-to-one packet burst."""
    if not sources or len(set(sources)) != len(sources) or destination in sources:
        raise ValueError("incast requires distinct sources different from destination")
    return tuple(Demand(source, destination, flits, release_cycle) for source in sources)


def periodic(flows: tuple[tuple[str, str], ...], *, flits_per_packet: int,
             period_cycles: int, packets_per_flow: int,
             start_cycle: int = 0) -> tuple[Demand, ...]:
    """Generate phase-aligned periodic streams."""
    if not flows or period_cycles < 1 or packets_per_flow < 1 or start_cycle < 0:
        raise ValueError("invalid periodic traffic parameters")
    return tuple(
        Demand(source, destination, flits_per_packet, start_cycle + i * period_cycles)
        for i in range(packets_per_flow) for source, destination in flows
    )


def burst(flows: tuple[tuple[str, str], ...], *, flits_per_packet: int,
          packet_count: int, release_cycle: int = 0,
          spacing_cycles: int = 0) -> tuple[Demand, ...]:
    """Generate synchronized or regularly spaced packet trains."""
    if not flows or packet_count < 1 or release_cycle < 0 or spacing_cycles < 0:
        raise ValueError("invalid burst parameters")
    return tuple(
        Demand(source, destination, flits_per_packet, release_cycle + i * spacing_cycles)
        for i in range(packet_count) for source, destination in flows
    )
