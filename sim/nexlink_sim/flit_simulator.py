# SPDX-License-Identifier: Apache-2.0
"""Flit-pipelined deterministic network simulator.

Each directed link transmits one flit per cycle and has configurable
propagation latency. Flits may pipeline across successive hops: a later flit
can enter a downstream link before the packet's tail leaves the previous link.
This model has no finite buffers or backpressure; it is not RTL-accurate.
"""
from __future__ import annotations

from dataclasses import dataclass
from heapq import heappop, heappush
from itertools import count

from .topology import Topology
from .traffic import Demand


@dataclass(frozen=True)
class FlitSimulationConfig:
    link_latency_cycles: int = 1
    router_latency_cycles: int = 1

    def __post_init__(self) -> None:
        if self.link_latency_cycles < 0:
            raise ValueError("link_latency_cycles cannot be negative")
        if self.router_latency_cycles < 0:
            raise ValueError("router_latency_cycles cannot be negative")


def simulate_flit_pipeline(
    topology: Topology,
    demands: tuple[Demand, ...],
    config: FlitSimulationConfig = FlitSimulationConfig(),
) -> dict[str, object]:
    """Schedule every flit as a deterministic event on directed links.

    A link serves one flit per cycle. Events are ordered by ready cycle and
    then insertion order. Link serialization and propagation are separate:
    the next flit may use a link one cycle after the previous flit starts,
    while each flit experiences the full configured propagation latency.
    """
    events: list[tuple[int, int, int, int, int]] = []
    sequence = count()
    routes: list[tuple[str, ...]] = []
    for packet_id, demand in enumerate(demands):
        route = topology.shortest_path(demand.source, demand.destination)
        routes.append(route)
        if len(route) > 1:
            for flit_id in range(demand.flits):
                heappush(events, (0, next(sequence), packet_id, flit_id, 0))

    link_free_at: dict[tuple[str, str], int] = {}
    completions: dict[int, list[int]] = {i: [] for i in range(len(demands))}
    hop_events = 0

    while events:
        ready, _, packet_id, flit_id, hop_index = heappop(events)
        route = routes[packet_id]
        left, right = route[hop_index], route[hop_index + 1]
        link = (left, right)
        start = max(ready, link_free_at.get(link, 0))
        finish = start + 1
        link_free_at[link] = finish
        arrival = finish + config.link_latency_cycles
        hop_events += 1

        if hop_index + 1 == len(route) - 1:
            completions[packet_id].append(arrival)
        else:
            next_ready = arrival + config.router_latency_cycles
            heappush(
                events,
                (next_ready, next(sequence), packet_id, flit_id, hop_index + 1),
            )

    packet_rows = []
    total_flits = 0
    total_latency = 0
    for packet_id, demand in enumerate(demands):
        route = routes[packet_id]
        finished = completions[packet_id]
        if len(route) == 1:
            completion = 0
        else:
            completion = max(finished)
        latency = completion
        packet_rows.append({
            "packet_id": packet_id,
            "source": demand.source,
            "destination": demand.destination,
            "flits": demand.flits,
            "route": list(route),
            "first_flit_completion_cycle": min(finished) if finished else 0,
            "completion_cycle": completion,
            "latency_cycles": latency,
            "hops": len(route) - 1,
        })
        total_flits += demand.flits
        total_latency += latency

    makespan = max((int(row["completion_cycle"]) for row in packet_rows), default=0)
    return {
        "model": "deterministic_flit_pipeline_no_backpressure",
        "time_unit": "cycle",
        "packet_count": len(packet_rows),
        "flit_hop_events": hop_events,
        "delivered_flits": total_flits,
        "makespan_cycles": makespan,
        "average_packet_latency_cycles": total_latency / len(packet_rows) if packet_rows else 0.0,
        "effective_flits_per_cycle": total_flits / makespan if makespan else 0.0,
        "config": {
            "flits_per_cycle_per_directed_link": 1,
            "link_latency_cycles": config.link_latency_cycles,
            "router_latency_cycles": config.router_latency_cycles,
        },
        "packets": packet_rows,
    }
