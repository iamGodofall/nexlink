# SPDX-License-Identifier: Apache-2.0
"""Physarum-inspired conductance adaptation for network design experiments.

This is a numerical research model, not a biological simulator. It repeatedly
solves a pressure field on a fixed graph, estimates edge flow, and updates
edge conductance using flow reinforcement and decay. The graph topology is
fixed; only effective conductance changes.
"""
from __future__ import annotations

from math import isfinite
from .topology import Topology

Edge = tuple[str, str]


def solve_physarum_conductance(
    topology: Topology,
    source: str,
    sink: str,
    *,
    iterations: int = 500,
    pressure_iterations: int = 200,
    pressure_tolerance: float = 1e-10,
    evaporation: float = 0.05,
    reinforcement: float = 0.5,
    flow_exponent: float = 0.5,
    minimum_conductance: float = 1e-6,
    maximum_conductance: float = 1e6,
) -> dict[str, object]:
    """Adapt edge conductance toward high-flow routes between source and sink.

    Pressure boundary conditions are p(source)=1 and p(sink)=0. Internal
    pressures are relaxed toward the conductance-weighted mean of neighbors
    (Kirchhoff current conservation). Edge flow is D_e * |p_u - p_v|.

    The conductance update is:
        D_e(next) = clamp((1 - evaporation) * D_e
                          + reinforcement * |Q_e| ** flow_exponent)

    A sublinear exponent (0 < flow_exponent < 1) prevents the linear
    reinforcement feedback from growing without bound on ordinary networks.

    This fixed-topology single-commodity model is inspired by Physarum
    transport-network dynamics. It does not model biological oscillations,
    multiple simultaneous commodities, discrete VC allocation, packet timing,
    or deadlock. Finite-iteration results are not an optimality proof.
    """
    if source == sink:
        raise ValueError("source and sink must differ")
    if source not in topology.adjacency or sink not in topology.adjacency:
        raise KeyError("source and sink must exist in topology")
    topology.shortest_path(source, sink)  # Reject disconnected terminal pairs.
    if iterations < 1 or pressure_iterations < 1:
        raise ValueError("iteration counts must be positive")
    values = (
        pressure_tolerance, evaporation, reinforcement, flow_exponent,
        minimum_conductance, maximum_conductance,
    )
    if not all(isfinite(value) for value in values):
        raise ValueError("numerical parameters must be finite")
    if pressure_tolerance <= 0:
        raise ValueError("pressure_tolerance must be positive")
    if not 0 < evaporation <= 1:
        raise ValueError("evaporation must be in (0, 1]")
    if reinforcement <= 0:
        raise ValueError("reinforcement must be positive")
    if not 0 < flow_exponent < 1:
        raise ValueError("flow_exponent must be strictly between zero and one")
    if minimum_conductance <= 0 or maximum_conductance < minimum_conductance:
        raise ValueError("invalid conductance bounds")

    edges: tuple[Edge, ...] = topology.edges
    conductance = {edge: 1.0 for edge in edges}
    pressure = {node: 0.5 for node in topology.nodes}
    pressure[source] = 1.0
    pressure[sink] = 0.0
    pressure_residual = float("inf")

    for _ in range(iterations):
        for _ in range(pressure_iterations):
            pressure_residual = 0.0
            for node in topology.nodes:
                if node in (source, sink):
                    continue
                weighted_pressure = 0.0
                total_conductance = 0.0
                for neighbor in sorted(topology.adjacency[node]):
                    edge = (min(node, neighbor), max(node, neighbor))
                    value = conductance[edge]
                    weighted_pressure += value * pressure[neighbor]
                    total_conductance += value
                if total_conductance == 0:
                    continue
                updated = weighted_pressure / total_conductance
                pressure_residual = max(
                    pressure_residual, abs(updated - pressure[node])
                )
                pressure[node] = updated
            if pressure_residual <= pressure_tolerance:
                break

        next_conductance: dict[Edge, float] = {}
        for left, right in edges:
            flow = conductance[(left, right)] * abs(
                pressure[left] - pressure[right]
            )
            updated = (
                (1.0 - evaporation) * conductance[(left, right)]
                + reinforcement * (flow ** flow_exponent)
            )
            next_conductance[(left, right)] = min(
                maximum_conductance,
                max(minimum_conductance, updated),
            )
        conductance = next_conductance

    # Re-solve pressure against the final adapted conductances so the
    # returned flow and pressure fields describe the same network state.
    for _ in range(pressure_iterations):
        pressure_residual = 0.0
        for node in topology.nodes:
            if node in (source, sink):
                continue
            weighted_pressure = 0.0
            total_conductance = 0.0
            for neighbor in sorted(topology.adjacency[node]):
                edge = (min(node, neighbor), max(node, neighbor))
                value = conductance[edge]
                weighted_pressure += value * pressure[neighbor]
                total_conductance += value
            if total_conductance == 0:
                continue
            updated = weighted_pressure / total_conductance
            pressure_residual = max(
                pressure_residual, abs(updated - pressure[node])
            )
            pressure[node] = updated
        if pressure_residual <= pressure_tolerance:
            break

    flows = {
        edge: conductance[edge] * abs(pressure[edge[0]] - pressure[edge[1]])
        for edge in edges
    }
    ranked = sorted(
        edges,
        key=lambda edge: (-conductance[edge], edge),
    )
    return {
        "model": "physarum_inspired_conductance_adaptation",
        "source": source,
        "sink": sink,
        "iterations": iterations,
        "flow_exponent": flow_exponent,
        "pressure_iterations": pressure_iterations,
        "pressure_residual": pressure_residual,
        "pressures": dict(sorted(pressure.items())),
        "conductance": [
            {"edge": list(edge), "value": conductance[edge]}
            for edge in sorted(edges)
        ],
        "flow": [
            {"edge": list(edge), "value": flows[edge]}
            for edge in sorted(edges)
        ],
        "ranked_edges": [
            {"edge": list(edge), "conductance": conductance[edge], "flow": flows[edge]}
            for edge in ranked
        ],
        "interpretation": (
            "Effective conductance adapts to single-commodity source/sink flow "
            "on a fixed topology; no packet-network performance claim."
        ),
        "limitations": [
            "Single source/sink commodity; not a multi-commodity fabric model.",
            "Fixed topology; does not add or remove physical links.",
            "Quasi-static pressure solve; no packet timing, queues, or virtual channels.",
            "Sublinear flow reinforcement is a stabilizing model choice, not a proof of biological fidelity or global convergence.",
            "Finite-iteration result is not an optimality or convergence proof.",
        ],
    }
