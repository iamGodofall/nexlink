# SPDX-License-Identifier: Apache-2.0
"""Exact one-step safety filtering for finite stochastic action policies.

This is a local action shield: it removes inadmissible actions and exactly
renormalizes the remaining probability mass. It is not a temporal-logic,
deadlock, starvation, or system-level safety proof.
"""
from __future__ import annotations

from fractions import Fraction
from typing import Hashable, Mapping, Sequence


def _nonnegative_fraction(value: int | Fraction) -> Fraction:
    result = value if isinstance(value, Fraction) else Fraction(value)
    if result < 0:
        raise ValueError("probabilities must be nonnegative")
    return result


def filter_action_distribution(
    actions: Sequence[Hashable],
    proposed: Mapping[Hashable, int | Fraction],
    allowed_actions: Sequence[Hashable],
    *,
    fallback_action: Hashable,
) -> dict[Hashable, Fraction]:
    """Project a proposed distribution onto legal actions.

    The returned distribution has exactly the supplied action keys. Forbidden
    actions receive zero probability. If all proposed mass is forbidden, the
    explicitly supplied legal fallback receives probability one.
    """
    ordered = tuple(actions)
    if not ordered or len(set(ordered)) != len(ordered):
        raise ValueError("actions must be nonempty and unique")
    action_set = set(ordered)
    if set(proposed) != action_set:
        raise ValueError("proposed distribution must define every action")
    allowed = frozenset(allowed_actions)
    if not allowed or not allowed <= action_set:
        raise ValueError("allowed_actions must be a nonempty action subset")
    if fallback_action not in allowed:
        raise ValueError("fallback_action must be allowed")

    weights = {action: _nonnegative_fraction(proposed[action])
               for action in ordered}
    total = sum(weights.values(), Fraction(0))
    if total != 1:
        raise ValueError("proposed probabilities must sum exactly to one")

    legal_mass = sum((weights[action] for action in allowed), Fraction(0))
    if legal_mass == 0:
        return {
            action: Fraction(int(action == fallback_action))
            for action in ordered
        }
    return {
        action: (weights[action] / legal_mass if action in allowed
                 else Fraction(0))
        for action in ordered
    }
