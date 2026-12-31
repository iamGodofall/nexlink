# SPDX-License-Identifier: Apache-2.0
"""Deterministic store-and-forward network simulation.

This is a cycle-accounted packet-level model, not a flit-level RTL model.
Each directed link is an independent resource. Packets reserve each hop in
route order; a hop serializes the whole packet before the next hop begins.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import ceil
from .topology import Topology
from .traffic import Demand


@dataclass(frozen=True)
class SimulationConfig:
    flits_per_cycle: int = 1
    router_latency_cycles: int = 1

    def __post_init__(self) -> None:
        if self.flits_per_cycle <= 0:
            raise ValueError("flits_per_cycle must be positive")
        if self.router_latency_cycles < 0:
            raise ValueError("router_latency_cycles cannot be negative")


def simulate(
    topology: Topology,
    demands: tuple[Demand, ...],
    config: SimulationConfig = SimulationConfig(),
) -> dict[str, object]:
    """Simulate deterministic store-and-forward packets in input order.

    Time is measured in cycles. Every directed edge has its own availability
    timestamp, so opposite directions can transmit simultaneously. Contending
    packets are resolved deterministically by demand order. There are no
    finite buffers, dynamic arbitration, credits, retries, or packet drops.
    """
    link_free_at: dict[tuple[str, str], int] = {}
    records: list[dict[str, object]] = []
    total_flits = 0
    total_latency = 0
    for index, demand in enumerate(demands):
        route = topology.shortest_path(demand.source, demand.destination)
        arrival = 0
        hop_records = []
        hop_count = len(route) - 1
        for hop_index, (left, right) in enumerate(zip(route, route[1:])):
            key = (left, right)
            start = max(arrival, link_free_at.get(key, 0))
            service = ceil(demand.flits / config.flits_per_cycle)
            finish = start + service
            link_free_at[key] = finish
            hop_records.append({
                "link": f"{left}->{right}",
                "start_cycle": start,
                "finish_cycle": finish,
            })
            arrival = finish
            if hop_index < hop_count - 1:
                arrival += config.router_latency_cycles
        latency = arrival
        records.append({
            "packet_id": index,
            "source": demand.source,
            "destination": demand.destination,
            "flits": demand.flits,
            "route": list(route),
            "injection_cycle": 0,
            "completion_cycle": arrival,
            "latency_cycles": latency,
            "hops": hop_records,
        })
        total_flits += demand.flits
        total_latency += latency

    makespan = max((int(row["completion_cycle"]) for row in records), default=0)
    return {
        "model": "deterministic_store_and_forward",
        "time_unit": "cycle",
        "packet_count": len(records),
        "delivered_flits": total_flits,
        "makespan_cycles": makespan,
        "average_packet_latency_cycles": (total_latency / len(records)) if records else 0.0,
        "effective_flits_per_cycle": (total_flits / makespan) if makespan else 0.0,
        "config": {
            "flits_per_cycle_per_directed_link": config.flits_per_cycle,
            "router_latency_cycles": config.router_latency_cycles,
        },
        "packets": records,
    }
