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
    ) -> None:
        self.states = tuple(states)
        if not self.states or len(set(self.states)) != len(self.states):
            raise ValueError("states must be nonempty and unique")
        if set(rows) != set(self.states):
            raise ValueError("kernel must define exactly one row per state")
        normalized: dict[Hashable, dict[Hashable, Fraction]] = {}
        for state in self.states:
            row = rows[state]
            if set(row) != set(self.states):
                raise ValueError("each row must define every next state")
            probabilities = {
                target: _probability(row[target]) for target in self.states
            }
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

    @classmethod
    def deterministic_vertices(
        cls, states: Sequence[Hashable]
    ) -> Iterable["FiniteMarkovKernel"]:
        """Enumerate all deterministic kernels; count is n**n for n states."""
        ordered = tuple(states)
        if not ordered or len(set(ordered)) != len(ordered):
            raise ValueError("states must be nonempty and unique")
        for choices in product(ordered, repeat=len(ordered)):
            rows = {
                state: {
                    target: Fraction(int(target == choices[index]))
                    for target in ordered
                }
                for index, state in enumerate(ordered)
            }
            yield cls(ordered, rows)
