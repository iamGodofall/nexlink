# SPDX-License-Identifier: Apache-2.0
"""Minimal adaptive next-hop selection for congestion-aware routing experiments.

This policy considers only distance-reducing (minimal) next hops. It scores
local downstream buffer pressure and VC scarcity, then breaks ties
lexicographically for deterministic experiments.

Important: this module is a policy primitive, not a deadlock-freedom proof.
The integrated wormhole simulator still uses fixed routes. A future integration
must pin a packet's selected output from HEAD through TAIL and provide a
separately validated deadlock-avoidance mechanism (for example, an escape
routing class with a proven transition discipline).
"""
from __future__ import annotations

from collections.abc import Mapping
from math import isfinite

from .topology import Topology

Channel = tuple[str, str]


def minimal_next_hops(
    topology: Topology,
    current: str,
    destination: str,
) -> tuple[str, ...]:
    """Return sorted neighbors that reduce shortest-path distance by one."""
    distance = topology.shortest_path
    current_distance = len(distance(current, destination)) - 1
    if current_distance == 0:
        return ()
    candidates = tuple(
        neighbor
        for neighbor in sorted(topology.adjacency[current])
        if len(distance(neighbor, destination)) - 1 == current_distance - 1
    )
    if not candidates:
        raise RuntimeError("connected destination has no minimal next hop")
    return candidates


def select_minimal_next_hop(
    topology: Topology,
    current: str,
    destination: str,
    *,
    buffer_occupancy: Mapping[Channel, int],
    buffer_capacity: int,
    free_vcs: Mapping[Channel, int],
    total_vcs: int,
    congestion_weight: float = 1.0,
    vc_pressure_weight: float = 0.5,
) -> dict[str, object]:
    """Choose a minimal next hop using local buffer and VC pressure.

    Lower score is better:
      congestion_weight * (occupied_slots / buffer_capacity)
      + vc_pressure_weight * (1 - free_vcs / total_vcs)

    Missing telemetry is treated pessimistically as a full buffer with no free
    VCs; callers should supply complete, synchronized snapshots in a real
    router. The function is deterministic for a given snapshot.
    """
    if buffer_capacity < 1 or total_vcs < 1:
        raise ValueError("buffer_capacity and total_vcs must be positive")
    if (
        not isfinite(congestion_weight)
        or not isfinite(vc_pressure_weight)
        or congestion_weight < 0
        or vc_pressure_weight < 0
    ):
        raise ValueError("routing weights must be finite and non-negative")

    candidates = minimal_next_hops(topology, current, destination)
    scored: list[dict[str, object]] = []
    for neighbor in candidates:
        channel = (current, neighbor)
        occupied = buffer_occupancy.get(channel, buffer_capacity)
        available_vcs = free_vcs.get(channel, 0)
        if not 0 <= occupied <= buffer_capacity:
            raise ValueError(f"buffer occupancy out of range for {channel}")
        if not 0 <= available_vcs <= total_vcs:
            raise ValueError(f"free VC count out of range for {channel}")
        congestion = occupied / buffer_capacity
        vc_pressure = 1.0 - (available_vcs / total_vcs)
        score = (
            congestion_weight * congestion
            + vc_pressure_weight * vc_pressure
        )
        scored.append({
            "next_hop": neighbor,
            "channel": [current, neighbor],
            "buffer_occupancy": occupied,
            "buffer_capacity": buffer_capacity,
            "free_vcs": available_vcs,
            "total_vcs": total_vcs,
            "congestion_fraction": congestion,
            "vc_pressure_fraction": vc_pressure,
            "score": score,
        })

    winner = min(scored, key=lambda item: (float(item["score"]), str(item["next_hop"])))
    return {
        "current": current,
        "destination": destination,
        "minimal_hop_count": len(topology.shortest_path(current, destination)) - 1,
        "selected_next_hop": winner["next_hop"],
        "selection": "minimum_local_pressure_then_lexical_tiebreak",
        "candidates": scored,
        "policy_boundary": (
            "minimal local next-hop choice only; no global deadlock-freedom "
            "or starvation guarantee"
        ),
    }
