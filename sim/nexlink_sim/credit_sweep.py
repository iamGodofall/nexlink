# SPDX-License-Identifier: Apache-2.0
"""Deterministic credit-window design-space sweeps for the integrated VC router.

This module evaluates explicit simulator configurations. Its BDP value is a
first-order reference, not a guaranteed minimum for arbitrary traffic or
multi-hop paths.
"""
from __future__ import annotations

from itertools import product
from math import ceil
from typing import Iterable

from .topology import Topology
from .traffic import Demand
from .vc_router_simulator import VCRouterConfig, simulate_vc_router


def _axis(values: Iterable[int], name: str, minimum: int) -> tuple[int, ...]:
    result = tuple(sorted(set(values)))
    if not result:
        raise ValueError(f"{name} must contain at least one value")
    if any(not isinstance(value, int) or isinstance(value, bool) or value < minimum
           for value in result):
        raise ValueError(f"{name} values must be integers >= {minimum}")
    return result


def _dominates(left: dict[str, object], right: dict[str, object]) -> bool:
    """True when left is no worse in all objectives and better in at least one."""
    left_slots = int(left["buffer_slots"])
    right_slots = int(right["buffer_slots"])
    left_rate = float(left["throughput_flits_per_cycle"])
    right_rate = float(right["throughput_flits_per_cycle"])
    left_p95 = int(left["packet_latency_p95_cycles"])
    right_p95 = int(right["packet_latency_p95_cycles"])
    no_worse = left_slots <= right_slots and left_rate >= right_rate and left_p95 <= right_p95
    strictly_better = left_slots < right_slots or left_rate > right_rate or left_p95 < right_p95
    return no_worse and strictly_better


def run_credit_sweep(
    topology: Topology,
    demands: tuple[Demand, ...],
    *,
    buffer_depths: Iterable[int],
    virtual_channel_counts: Iterable[int],
    link_latencies: Iterable[int],
    credit_return_latencies: Iterable[int],
    router_latency_cycles: int = 1,
) -> dict[str, object]:
    """Run a deterministic Cartesian sweep and return metrics plus Pareto rows.

    Buffer slots count configured receiver capacity across every directed link
    and VC: directed_link_count * VC_count * depth. The BDP reference assumes
    one flit/cycle/link and uses a single-hop cycle budget of
    1 + forward_link_latency + router_latency + reverse_credit_latency.
    """
    if not isinstance(router_latency_cycles, int) or isinstance(router_latency_cycles, bool) or router_latency_cycles < 0:
        raise ValueError("router_latency_cycles must be an integer >= 0")

    depths = _axis(buffer_depths, "buffer_depths", 1)
    vcs = _axis(virtual_channel_counts, "virtual_channel_counts", 1)
    forward = _axis(link_latencies, "link_latencies", 0)
    reverse = _axis(credit_return_latencies, "credit_return_latencies", 0)

    directed_links = sum(len(topology.adjacency[node]) for node in topology.nodes)
    configurations = []
    for depth, vc_count, link_latency, credit_latency in product(depths, vcs, forward, reverse):
        config = VCRouterConfig(
            input_buffer_depth=depth,
            virtual_channels=vc_count,
            link_latency_cycles=link_latency,
            router_latency_cycles=router_latency_cycles,
            credit_return_latency_cycles=credit_latency,
        )
        result = simulate_vc_router(topology, demands, config)
        bdp_cycles = 1 + link_latency + router_latency_cycles + credit_latency
        configurations.append({
            "input_buffer_depth": depth,
            "virtual_channels": vc_count,
            "link_latency_cycles": link_latency,
            "router_latency_cycles": router_latency_cycles,
            "credit_return_latency_cycles": credit_latency,
            "credit_round_trip_reference_cycles": bdp_cycles,
            "first_order_bdp_reference_flits": ceil(1.0 * bdp_cycles),
            "directed_link_count": directed_links,
            "buffer_slots": directed_links * vc_count * depth,
            "delivered_flits": result["delivered_flits"],
            "makespan_cycles": result["makespan_cycles"],
            "throughput_flits_per_cycle": result["throughput_flits_per_cycle"],
            "packet_latency_p50_cycles": result["packet_latency_p50_cycles"],
            "packet_latency_p95_cycles": result["packet_latency_p95_cycles"],
            "packet_latency_p99_cycles": result["packet_latency_p99_cycles"],
            "credit_stalls": result["credit_stalls"],
            "vc_allocation_stalls": result["vc_allocation_stalls"],
            "max_input_buffer_occupancy": result["max_input_buffer_occupancy"],
            "max_reverse_credit_inflight": result["max_reverse_credit_inflight"],
            "credits_reserved": result["credits_reserved"],
            "credits_returned": result["credits_returned"],
            "credit_conservation": result["credit_conservation"],
            "credit_pipeline_invariant": result["credit_pipeline_invariant"],
        })

    configurations.sort(key=lambda row: (
        row["input_buffer_depth"], row["virtual_channels"],
        row["link_latency_cycles"], row["credit_return_latency_cycles"],
    ))
    frontier = [
        row for row in configurations
        if not any(other is not row and _dominates(other, row) for other in configurations)
    ]
    return {
        "model": "nexlink_credit_window_sweep",
        "objective": [
            "minimize_buffer_slots",
            "maximize_throughput_flits_per_cycle",
            "minimize_packet_latency_p95_cycles",
        ],
        "directed_link_count": directed_links,
        "configuration_count": len(configurations),
        "configurations": configurations,
        "pareto_frontier": frontier,
        "bdp_reference_note": (
            "First-order single-hop reference for a one-flit-per-cycle link. "
            "It is not a universal buffer lower bound: burstiness, arbitration, "
            "multi-hop queueing, service timing and traffic shape can change the "
            "empirical depth required."
        ),
    }
