# SPDX-License-Identifier: Apache-2.0
"""Exhaustive reachability analysis for finite transition systems.

The checker explores a fully enumerated finite graph from explicit initial
states. It can produce shortest counterexample traces for state invariants and
report reachable nonterminal deadlocks. Its guarantees apply only to the
supplied graph and predicates; it does not prove that a simulator or hardware
implementation is faithfully represented by that model.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Callable, Generic, Hashable, Iterable, Mapping, TypeVar

State = TypeVar("State", bound=Hashable)


@dataclass(frozen=True)
class ReachabilityReport(Generic[State]):
    reachable_states: frozenset[State]
    explored_transitions: int
    invariant_holds: bool
    invariant_counterexample: tuple[State, ...] | None
    deadlock_states: tuple[State, ...]
    complete: bool = True


class FiniteTransitionSystem(Generic[State]):
    """A closed, explicitly enumerated finite directed transition graph."""

    def __init__(
        self,
        transitions: Mapping[State, Iterable[State]],
        initial_states: Iterable[State],
    ) -> None:
        if not transitions:
            raise ValueError("transition system must contain at least one state")
        self.states = frozenset(transitions)
        if len(self.states) != len(transitions):
            raise ValueError("states must be unique")
        normalized: dict[State, tuple[State, ...]] = {}
        for state, successors in transitions.items():
            ordered = tuple(dict.fromkeys(successors))
            if any(successor not in self.states for successor in ordered):
                raise ValueError("every successor must belong to the state space")
            normalized[state] = ordered
        self.transitions = normalized
        self.initial_states = tuple(dict.fromkeys(initial_states))
        if not self.initial_states:
            raise ValueError("at least one initial state is required")
        if any(state not in self.states for state in self.initial_states):
            raise ValueError("every initial state must belong to the state space")

    def explore(
        self,
        invariant: Callable[[State], bool],
        *,
        is_terminal: Callable[[State], bool] | None = None,
    ) -> ReachabilityReport[State]:
        """Exhaustively explore reachable states and return shortest violation.

        A deadlock is a reachable state with no outgoing transitions that is
        not accepted by the optional terminal-state predicate.
        """
        terminal = is_terminal or (lambda _state: False)
        queue = deque(self.initial_states)
        predecessor: dict[State, State | None] = {
            state: None for state in self.initial_states
        }
        reachable: set[State] = set()
        deadlocks: list[State] = []
        explored_transitions = 0
        counterexample: tuple[State, ...] | None = None

        while queue:
            state = queue.popleft()
            if state in reachable:
                continue
            reachable.add(state)

            if not invariant(state) and counterexample is None:
                trace: list[State] = []
                cursor: State | None = state
                while cursor is not None:
                    trace.append(cursor)
                    cursor = predecessor[cursor]
                counterexample = tuple(reversed(trace))

            successors = self.transitions[state]
            if not successors and not terminal(state):
                deadlocks.append(state)

            for successor in successors:
                explored_transitions += 1
                if successor not in predecessor:
                    predecessor[successor] = state
                    queue.append(successor)

        return ReachabilityReport(
            reachable_states=frozenset(reachable),
            explored_transitions=explored_transitions,
            invariant_holds=counterexample is None,
            invariant_counterexample=counterexample,
            deadlock_states=tuple(deadlocks),
        )
