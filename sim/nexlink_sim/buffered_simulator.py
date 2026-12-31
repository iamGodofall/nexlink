# SPDX-License-Identifier: Apache-2.0
"""Finite-input-buffer flit network model with credit backpressure.

Cycle-stepped research model. Each directed link transmits at most one flit
per cycle. A receiver input-buffer slot is reserved at link launch and released
when the flit leaves that input buffer, or is delivered at its destination.
Endpoint injection queues are unbounded; router input buffers are finite.
"""
from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass
from heapq import heappop, heappush
from itertools import count

from .topology import Topology
from .traffic import Demand


@dataclass(frozen=True)
class BufferedSimulationConfig:
    input_buffer_depth: int = 4
    link_latency_cycles: int = 1
    router_latency_cycles: int = 1

    def __post_init__(self) -> None:
        if self.input_buffer_depth < 1:
            raise ValueError("input_buffer_depth must be at least 1")
        if self.link_latency_cycles < 0 or self.router_latency_cycles < 0:
            raise ValueError("latencies cannot be negative")


def simulate_finite_buffers(
    topology: Topology,
    demands: tuple[Demand, ...],
    config: BufferedSimulationConfig = BufferedSimulationConfig(),
    max_cycles: int = 1_000_000,
) -> dict[str, object]:
    """Simulate bounded receiver queues and credit-based backpressure.

    Fixed shortest-path routes are used. Per-output arbitration is oldest
    ready flit first, with stable sequence-number tie breaking. A link has
    one-flit-per-cycle service; propagation and router delay are separate.
    """
    if max_cycles < 1:
        raise ValueError("max_cycles must be positive")

    # Token: (packet, flit, route, next_hop_index, sequence, ready_cycle).
    source_queues: dict[tuple[str, str], deque] = defaultdict(deque)
    input_queues: dict[tuple[str, str], deque] = defaultdict(deque)
    occupancy: dict[tuple[str, str], int] = defaultdict(int)
    routes = [topology.shortest_path(d.source, d.destination) for d in demands]
    serial = count()
    arrivals: list[tuple[int, int, tuple[str, str], tuple]] = []
    completed: dict[int, list[int]] = defaultdict(list)
    total_flits = sum(d.flits for d in demands)
    delivered = 0
    cycle = 0
    max_occupancy = 0
    blocked_credit_cycles = 0
    link_transmissions = 0
    credits_reserved = 0
    credits_returned = 0

    def change_occupancy(edge: tuple[str, str], delta: int) -> None:
        """Apply one credit reservation/return and enforce buffer bounds."""
        nonlocal credits_reserved, credits_returned
        occupancy[edge] += delta
        if delta > 0:
            credits_reserved += delta
        elif delta < 0:
            credits_returned -= delta
        if not 0 <= occupancy[edge] <= config.input_buffer_depth:
            raise RuntimeError(
                f"credit invariant violated on {edge}: "
                f"occupancy={occupancy[edge]}, depth={config.input_buffer_depth}"
            )

    for packet_id, demand in enumerate(demands):
        route = routes[packet_id]
        if len(route) == 1:
            completed[packet_id].extend([0] * demand.flits)
            delivered += demand.flits
        else:
            edge = (route[0], route[1])
            for flit_id in range(demand.flits):
                source_queues[edge].append(
                    (packet_id, flit_id, route, 0, next(serial), 0)
                )

    directed_edges = sorted(
        (source, destination)
        for source in topology.nodes
        for destination in topology.adjacency[source]
    )

    while delivered < total_flits:
        if cycle >= max_cycles:
            raise RuntimeError(
                f"simulation exceeded max_cycles={max_cycles}; "
                "possible deadlock or insufficient simulation horizon"
            )

        # Receive arrivals. Reserved credits become occupied input-buffer slots.
        while arrivals and arrivals[0][0] <= cycle:
            _, _, incoming_edge, token = heappop(arrivals)
            if token[0] == "deliver":
                _, packet_id, flit_id, route, hop_index, sequence_id = token
                change_occupancy(incoming_edge, -1)
                completed[packet_id].append(cycle)
                delivered += 1
            else:
                input_queues[incoming_edge].append(token)

        # One arbitration and one transmission opportunity per directed link.
        for edge in directed_edges:
            source, destination = edge
            candidates = []
            queue = source_queues[edge]
            if queue:
                candidates.append((queue[0][4], "source", edge, queue[0]))

            for incoming_edge, input_queue in input_queues.items():
                if not input_queue:
                    continue
                token = input_queue[0]
                _, _, route, hop_index, sequence_id, ready_cycle = token
                if (
                    ready_cycle <= cycle
                    and route[hop_index] == source
                    and route[hop_index + 1] == destination
                ):
                    candidates.append((sequence_id, "input", incoming_edge, token))

            if not candidates:
                continue
            if occupancy[edge] >= config.input_buffer_depth:
                blocked_credit_cycles += 1
                continue

            _, origin, origin_edge, token = min(candidates, key=lambda item: item[0])
            packet_id, flit_id, route, hop_index, sequence_id, ready_cycle = token

            if origin == "source":
                source_queues[origin_edge].popleft()
            else:
                input_queues[origin_edge].popleft()
                change_occupancy(origin_edge, -1)

            # Reserve the downstream receiver's slot before launching the flit.
            change_occupancy(edge, 1)
            max_occupancy = max(max_occupancy, occupancy[edge])
            link_transmissions += 1

            next_hop = hop_index + 1
            arrival_cycle = cycle + 1 + config.link_latency_cycles
            if next_hop == len(route) - 1:
                arrival_token = (
                    "deliver", packet_id, flit_id, route, next_hop, sequence_id
                )
            else:
                arrival_token = (
                    packet_id,
                    flit_id,
                    route,
                    next_hop,
                    sequence_id,
                    arrival_cycle + config.router_latency_cycles,
                )
            heappush(
                arrivals,
                (arrival_cycle, next(serial), edge, arrival_token),
            )

        cycle += 1

    outstanding_credits = sum(occupancy.values())
    if credits_reserved != credits_returned or outstanding_credits != 0:
        raise RuntimeError(
            "credit conservation invariant violated at completion: "
            f"reserved={credits_reserved}, returned={credits_returned}, "
            f"outstanding={outstanding_credits}"
        )

    packet_rows = []
    for packet_id, demand in enumerate(demands):
        finishes = completed[packet_id]
        packet_rows.append({
            "packet_id": packet_id,
            "source": demand.source,
            "destination": demand.destination,
            "flits": demand.flits,
            "route": list(routes[packet_id]),
            "first_flit_completion_cycle": min(finishes) if finishes else 0,
            "completion_cycle": max(finishes) if finishes else 0,
            "latency_cycles": max(finishes) if finishes else 0,
        })

    makespan = max((row["completion_cycle"] for row in packet_rows), default=0)
    return {
        "model": "finite_input_buffers_credit_backpressure",
        "time_unit": "cycle",
        "packet_count": len(packet_rows),
        "offered_flits": total_flits,
        "delivered_flits": delivered,
        "link_transmissions": link_transmissions,
        "credits_reserved": credits_reserved,
        "credits_returned": credits_returned,
        "outstanding_credits": outstanding_credits,
        "credit_conservation": "passed",
        "makespan_cycles": makespan,
        "average_packet_latency_cycles": (
            sum(row["latency_cycles"] for row in packet_rows) / len(packet_rows)
            if packet_rows else 0.0
        ),
        "max_input_buffer_occupancy": max_occupancy,
        "input_buffer_depth": config.input_buffer_depth,
        "blocked_credit_cycles": blocked_credit_cycles,
        "config": {
            "link_latency_cycles": config.link_latency_cycles,
            "router_latency_cycles": config.router_latency_cycles,
            "arbitration": "oldest_ready_first",
            "routing": "deterministic_shortest_path",
            "endpoint_injection_queue": "unbounded",
        },
        "packets": packet_rows,
    }
