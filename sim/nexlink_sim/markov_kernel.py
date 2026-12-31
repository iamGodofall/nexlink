# SPDX-License-Identifier: Apache-2.0
"""Exact finite Markov kernels and their deterministic vertices.

This module implements the ordinary mathematical object: a row-stochastic
transition matrix on a finite state space. It makes no claim about
consciousness, agency in a phenomenal sense, or a new physical theory.
"""
from __future__ import annotations

from fractions import Fraction
from itertools import product
from typing import Hashable, Iterable, Mapping, Sequence


def _probability(value: int | Fraction) -> Fraction:
    result = value if isinstance(value, Fraction) else Fraction(value)
    if result < 0:
        raise ValueError("transition probabilities must be nonnegative")
    return result


class FiniteMarkovKernel:
    """A finite row-stochastic kernel K(next_state | current_state)."""

    def __init__(
        self,
        states: Sequence[Hashable],
        rows: Mapping[Hashable, Mapping[Hashable, int | Fraction]],
        *,
        allowed_transitions: Mapping[Hashable, Iterable[Hashable]] | None = None,
    ) -> None:
        self.states = tuple(states)
        if not self.states or len(set(self.states)) != len(self.states):
            raise ValueError("states must be nonempty and unique")
        if set(rows) != set(self.states):
            raise ValueError("kernel must define exactly one row per state")
        if allowed_transitions is None:
            allowed = {state: frozenset(self.states) for state in self.states}
        else:
            if set(allowed_transitions) != set(self.states):
                raise ValueError("allowed_transitions must define every state")
            allowed = {
                state: frozenset(allowed_transitions[state])
                for state in self.states
            }
            if any(not targets or not targets <= set(self.states)
                   for targets in allowed.values()):
                raise ValueError("each state needs nonempty valid allowed targets")
        self.allowed_transitions = allowed
        normalized: dict[Hashable, dict[Hashable, Fraction]] = {}
        for state in self.states:
            row = rows[state]
            if set(row) != set(self.states):
                raise ValueError("each row must define every next state")
            probabilities = {
                target: _probability(row[target]) for target in self.states
            }
            if any(probabilities[target] != 0
                   for target in self.states if target not in allowed[state]):
                raise ValueError("forbidden transitions must have zero probability")
            if sum(probabilities.values(), Fraction(0)) != 1:
                raise ValueError("each transition row must sum exactly to one")
            normalized[state] = probabilities
        self.rows = normalized

    @property
    def matrix(self) -> tuple[tuple[Fraction, ...], ...]:
        return tuple(
            tuple(self.rows[state][target] for target in self.states)
            for state in self.states
        )

    def step_distribution(
        self, distribution: Mapping[Hashable, int | Fraction]
    ) -> dict[Hashable, Fraction]:
        if set(distribution) != set(self.states):
            raise ValueError("distribution must define exactly the state space")
        current = {state: _probability(distribution[state]) for state in self.states}
        if sum(current.values(), Fraction(0)) != 1:
            raise ValueError("input distribution must sum exactly to one")
        return {
            target: sum(
                (current[state] * self.rows[state][target]
                 for state in self.states),
                Fraction(0),
            )
            for target in self.states
        }

    @property
    def policy_dimension(self) -> int:
        """Dimension of the product-of-simplices constrained policy polytope."""
        return sum(len(targets) - 1
                   for targets in self.allowed_transitions.values())

    @property
    def deterministic_vertex_count(self) -> int:
        """Number of deterministic policies in this constrained polytope."""
        count = 1
        for targets in self.allowed_transitions.values():
            count *= len(targets)
        return count

    @classmethod
    def deterministic_vertices(
        cls,
        states: Sequence[Hashable],
        *,
        allowed_transitions: Mapping[Hashable, Iterable[Hashable]] | None = None,
    ) -> Iterable["FiniteMarkovKernel"]:
        """Enumerate deterministic policies over allowed transitions."""
        ordered = tuple(states)
        if not ordered or len(set(ordered)) != len(ordered):
            raise ValueError("states must be nonempty and unique")
        if allowed_transitions is None:
            allowed = {state: ordered for state in ordered}
        else:
            if set(allowed_transitions) != set(ordered):
                raise ValueError("allowed_transitions must define every state")
            raw_allowed = {
                state: frozenset(allowed_transitions[state])
                for state in ordered
            }
            if any(not targets for targets in raw_allowed.values()):
                raise ValueError("each state needs at least one allowed target")
            if any(not targets <= set(ordered)
                   for targets in raw_allowed.values()):
                raise ValueError("allowed target outside state space")
            allowed = {
                state: tuple(target for target in ordered
                             if target in raw_allowed[state])
                for state in ordered
            }
        choices_by_state = [allowed[state] for state in ordered]
        for choices in product(*choices_by_state):
            rows = {
                state: {
                    target: Fraction(int(target == choices[index]))
                    for target in ordered
                }
                for index, state in enumerate(ordered)
            }
            yield cls(ordered, rows, allowed_transitions=allowed)
