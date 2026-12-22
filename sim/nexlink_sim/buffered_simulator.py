"""Finite-input-buffer flit network model with credit backpressure.

This is a deterministic cycle-stepped research model, not RTL or a complete
router microarchitecture. Each directed link transmits at most one flit/cycle.
A receiver input-buffer slot is reserved when a flit launches and released
when that flit leaves the input buffer (or is delivered at its destination).
That reservation models end-to-end credits and prevents buffer overflow.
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
    """Simulate bounded receiver input queues with credit-based backpressure.

    Routing is deterministic shortest path. Each directed link has one-flit
    per-cycle service. Output arbitration is oldest-ready-first, with stable
    sequence-number tie breaking. Endpoint injection queues are intentionally
    modeled as unbounded; router input buffers are finite.
    """
    if max_cycles < 1:
        raise ValueError("max_cycles must be positive")

    # Flit state: (packet id, flit id, route, next hop index, sequence id).
    source_queues: dict[tuple[str, str], deque] = defaultdict(deque)
    input_queues: dict[tuple[str, str], deque] = defaultdict(deque)
    occupancy: dict[tuple[str, str], int] = defaultdict(int)
    routes = [topology.shortest_path(d.source, d.destination) for d in demands]
    serial = count()
    arrivals: list[tuple[int, int, tuple[str, str], tuple]] = []
    link_free_at: dict[tuple[str, str], int] = defaultdict(int)
    router_ready_at: dict[int, int] = defaultdict(int)
    completed: dict[int, list[int]] = defaultdict(list)
    total_flits = sum(d.flits for d in demands)
    injected = 0
    delivered = 0
    cycle = 0
    max_occupancy = 0
    blocked_credit_cycles = 0
    link_transmissions = 0

    for packet_id, demand in enumerate(demands):
        route = routes[packet_id]
        if len(route) > 1:
            edge = (route[0], route[1])
            for flit_id in range(demand.flits):
                token = (packet_id, flit_id, route, 0, next(serial))
                source_queues[edge].append(token)
                injected += 1

    # All endpoint flits are presented at cycle zero. The endpoint queue is
    # unbounded by design; only fabric input buffers are capacity constrained.
    while delivered < total_flits:
        if cycle >= max_cycles:
            raise RuntimeError(
                f"simulation exceeded max_cycles={max_cycles}; "
                "possible deadlock or insufficient simulation horizon"
            )

        while arrivals and arrivals[0][0] <= cycle:
            _, _, incoming_edge, token = heappop(arrivals)
            input_queues[incoming_edge].append(token)

        # Each output link gets one arbitration opportunity per cycle.
        for edge in sorted(topology.adjacency[u] and (u, v) for u in topology.nodes for v in topology.adjacency[u]):
            source, destination = edge
            if link_free_at[edge] > cycle:
                continue

            candidates = []
            source_queue = source_queues[edge]
            if source_queue:
                candidates.append((source_queue[0][4], "source", edge, source_queue[0]))

            for incoming_edge, queue in input_queues.items():
                if not queue:
                    continue
                token = queue[0]
                _, _, route, hop_index, sequence_id = token
                if route[hop_index] == source and route[hop_index + 1] == destination:
                    candidates.append((sequence_id, "input", incoming_edge, token))

            if not candidates:
                continue

            downstream_occupancy = occupancy[edge]
            if downstream_occupancy >= config.input_buffer_depth:
                blocked_credit_cycles += 1
                continue

            _, origin, origin_edge, token = min(candidates, key=lambda item: item[0])
            packet_id, flit_id, route, hop_index, sequence_id = token

            if origin == "source":
                source_queues[origin_edge].popleft()
            else:
                input_queues[origin_edge].popleft()
                occupancy[origin_edge] -= 1

            occupancy[edge] += 1
            max_occupancy = max(max_occupancy, occupancy[edge])
            link_free_at[edge] = cycle + 1
            link_transmissions += 1

            next_hop = hop_index + 1
            arrival_cycle = cycle + 1 + config.link_latency_cycles
            if next_hop == len(route) - 1:
                heappush(arrivals, (arrival_cycle, next(sequence), edge, ("deliver", packet_id, flit_id, route, next_hop, sequence_id)))
            else:
                next_token = (packet_id, flit_id, route, next_hop, sequence_id)
                heappush(arrivals, (arrival_cycle, next(sequence), edge, next_token))

        # Deliver completed flits when their final link propagation elapses.
        # Non-final arrivals enter the bounded input queue without changing
        # occupancy: the slot was reserved at link launch.
        due = []
        while arrivals and arrivals[0][0] <= cycle:
            due.append(heappop(arrivals))
        for arrival_cycle, order, incoming_edge, token in due:
            if token[0] == "deliver":
                _, packet_id, flit_id, route, hop_index, sequence_id = token
                occupancy[incoming_edge] -= 1
                completed[packet_id].append(cycle)
                delivered += 1
            else:
                input_queues[incoming_edge].append(token)

        cycle += 1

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
