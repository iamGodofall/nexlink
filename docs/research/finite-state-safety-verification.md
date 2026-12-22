# Finite transition-system reachability checker

## Purpose

`nexlink_sim/finite_state.py` adds an exhaustive checker for explicitly
enumerated finite directed transition systems. Given a state graph and one or
more initial states, it explores every reachable state.

It reports:

- the exact set of reachable states;
- the number of outgoing transitions explored;
- whether a supplied state invariant holds over every reachable state;
- a shortest counterexample trace to the first discovered invariant violation;
- reachable states with no outgoing transitions that are not declared terminal.

The search uses breadth-first traversal. For a finite, closed graph, exploration
terminates and the reported counterexample has minimum transition length from
the set of initial states.

## What a successful result means

If the checker reports that an invariant holds, then that predicate holds for
every state reachable in the supplied graph from the supplied initial states.
This is an exhaustive finite-state result, not random testing.

If no nonterminal deadlock is reported, no reachable state in the supplied
graph is a nonterminal state with zero outgoing transitions.

## Critical limits

The checker does not infer the transition graph. A missing transition, an
incorrectly modeled resource, an omitted initial state, or an inaccurate
terminal predicate can invalidate the model while the checker still returns a
successful result.

It does not currently model symbolic or unbounded state, partial-order
reduction, temporal logic, fairness, timed behavior, probabilities, packet
ordering, or hardware implementation semantics. It is not a complete
deadlock-freedom proof for the NEXLINK wormhole router.

## NEXLINK application

The next use is to define a deliberately small router-resource model with
explicit buffer slots, VC ownership, credits, packet phase and escape-routing
state. We can then check invariants such as:

- a VC has at most one owner;
- occupancy never exceeds capacity;
- a credit count stays within its defined range;
- a packet cannot release a VC before its tail leaves the modeled resource;
- every modeled state transition preserves the chosen resource invariants.

Only after the model is complete should a successful exhaustive result be
presented as a proof about that model. Differential tests against the event
simulator are needed before making claims about simulator behavior.
