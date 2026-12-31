# SPDX-License-Identifier: Apache-2.0
"""Ant-inspired stigmergic routing policy for NEXLINK experiments.

This is a local policy primitive, not an integrated router. It stores a
bounded, destination-specific path signal ("pheromone") on minimal directed
hops. Successful probe/flow observations reinforce used hops; evaporation
allows stale preferences to fade. Selection combines the learned signal with
current buffer and VC pressure, then samples a candidate using a seeded PRNG.

The policy never chooses a non-minimal hop. It does not itself guarantee
wormhole deadlock freedom, starvation freedom, or convergence under
non-stationary traffic. Use a separately validated escape-routing discipline
when integrating with a packet router.
"""
from __future__ import annotations

from math import exp, isfinite, log
import random
from collections.abc import Mapping, Sequence

from .routing import minimal_next_hops
from .topology import Topology

Channel = tuple[str, str]
PheromoneKey = tuple[str, str, str]


class StigmergicRoutingPolicy:
    """Destination-specific ant-inspired route learning with bounded signals."""

    def __init__(
        self,
        topology: Topology,
        *,
        initial_pheromone: float = 1.0,
        minimum_pheromone: float = 1e-6,
        maximum_pheromone: float = 1e6,
        evaporation: float = 0.1,
        deposit_scale: float = 1.0,
        temperature: float = 0.25,
        congestion_weight: float = 1.0,
        vc_pressure_weight: float = 0.5,
        seed: int = 0,
    ) -> None:
        values = (
            initial_pheromone, minimum_pheromone, maximum_pheromone,
            evaporation, deposit_scale, temperature,
            congestion_weight, vc_pressure_weight,
        )
        if not all(isfinite(value) for value in values):
            raise ValueError("policy parameters must be finite")
        if minimum_pheromone <= 0 or maximum_pheromone < minimum_pheromone:
            raise ValueError("invalid pheromone bounds")
        if not minimum_pheromone <= initial_pheromone <= maximum_pheromone:
            raise ValueError("initial pheromone must be within pheromone bounds")
        if not 0 <= evaporation <= 1:
            raise ValueError("evaporation must be between zero and one")
        if deposit_scale < 0 or temperature <= 0:
            raise ValueError("deposit_scale must be non-negative and temperature positive")
        if congestion_weight < 0 or vc_pressure_weight < 0:
            raise ValueError("pressure weights must be non-negative")

        self.topology = topology
        self.minimum_pheromone = minimum_pheromone
        self.maximum_pheromone = maximum_pheromone
        self.evaporation = evaporation
        self.deposit_scale = deposit_scale
        self.temperature = temperature
        self.congestion_weight = congestion_weight
        self.vc_pressure_weight = vc_pressure_weight
        self._pheromone: dict[PheromoneKey, float] = {}
        self._initial_pheromone = initial_pheromone
        self._rng = random.Random(seed)

    def pheromone(self, destination: str, current: str, next_hop: str) -> float:
        """Read a path signal; unseen legal paths start at the baseline."""
        return self._pheromone.get(
            (destination, current, next_hop), self._initial_pheromone
        )

    def observe_path(
        self,
        destination: str,
        path: Sequence[str],
        *,
        latency_cycles: int,
        congestion_fraction: float = 0.0,
    ) -> float:
        """Evaporate this destination's signals and reinforce an observed path.

        Reward decreases with measured latency and congestion. Only a valid
        minimal path ending at destination may deposit reinforcement.
        Returns the deposited reward for experiment logging.
        """
        if latency_cycles < 0:
            raise ValueError("latency_cycles cannot be negative")
        if not isfinite(congestion_fraction) or not 0 <= congestion_fraction <= 1:
            raise ValueError("congestion_fraction must be between zero and one")
        if len(path) < 1 or path[-1] != destination:
            raise ValueError("observed path must end at destination")
        if any(node not in self.topology.adjacency for node in path):
            raise ValueError("observed path contains an unknown node")

        for current, next_hop in zip(path, path[1:]):
            if next_hop not in minimal_next_hops(self.topology, current, destination):
                raise ValueError("observed path contains a non-minimal or invalid hop")

        factor = 1.0 - self.evaporation
        for key in tuple(self._pheromone):
            if key[0] == destination:
                self._pheromone[key] = max(
                    self.minimum_pheromone, self._pheromone[key] * factor
                )

        reward = self.deposit_scale / (1.0 + latency_cycles + congestion_fraction)
        for current, next_hop in zip(path, path[1:]):
            key = (destination, current, next_hop)
            self._pheromone[key] = min(
                self.maximum_pheromone,
                max(self.minimum_pheromone, self.pheromone(*key) + reward),
            )
        return reward

    def choose_next_hop(
        self,
        current: str,
        destination: str,
        *,
        buffer_occupancy: Mapping[Channel, int],
        buffer_capacity: int,
        free_vcs: Mapping[Channel, int],
        total_vcs: int,
    ) -> dict[str, object]:
        """Sample a minimal next hop using learned signal and live pressure."""
        if buffer_capacity < 1 or total_vcs < 1:
            raise ValueError("buffer_capacity and total_vcs must be positive")

        candidates = minimal_next_hops(self.topology, current, destination)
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
            vc_pressure = 1.0 - available_vcs / total_vcs
            signal = self.pheromone(destination, current, neighbor)
            score = (
                log(signal)
                - self.congestion_weight * congestion
                - self.vc_pressure_weight * vc_pressure
            )
            scored.append({
                "next_hop": neighbor,
                "pheromone": signal,
                "congestion_fraction": congestion,
                "vc_pressure_fraction": vc_pressure,
                "score": score,
            })

        peak = max(item["score"] for item in scored)
        weights = [exp((item["score"] - peak) / self.temperature) for item in scored]
        total = sum(weights)
        probabilities = [weight / total for weight in weights]
        draw = self._rng.random()
        cumulative = 0.0
        selected_index = len(scored) - 1
        for index, probability in enumerate(probabilities):
            cumulative += probability
            if draw < cumulative:
                selected_index = index
                break

        for item, probability in zip(scored, probabilities):
            item["probability"] = probability
        selected = scored[selected_index]
        return {
            "current": current,
            "destination": destination,
            "selected_next_hop": selected["next_hop"],
            "selection": "seeded_stigmergic_softmax",
            "random_draw": draw,
            "candidates": scored,
            "minimal_route_only": True,
            "safety_boundary": (
                "policy primitive only; requires independent deadlock and "
                "starvation controls before wormhole-router integration"
            ),
        }
