# Exhaustive single-VC wormhole protocol model

## Purpose

The integrated VC simulator already enforces an important lifetime rule: a
downstream virtual channel remains owned while its packet's tail occupies the
receiver input buffer. The lease is released only when the receiver forwards
or consumes that tail. This model isolates that rule and makes it exhaustively
checkable over a finite state space.

Implementation: `sim/nexlink_sim/vc_model.py`.

## Model

The bounded model contains one downstream VC, a finite receiver buffer, and a
configurable number of packets. Each packet is a fixed sequence:

- HEAD claims the VC when it is free.
- BODY requires the same packet to own the VC.
- TAIL requires the same owner and releases the VC only when consumed from the
  head of the receiver buffer.

The environment nondeterministically chooses between legal flit arrivals and
consuming the oldest buffered flit. Packet identity, per-packet next-flit
position, buffer contents, and VC owner are explicit state.

The state invariant checks:

1. Buffer occupancy never exceeds configured capacity.
2. Derived free credits remain between zero and capacity.
3. Buffered flits belong to at most one packet.
4. Any buffered packet still owns the VC.
5. Owner identity and per-packet progress remain within model bounds.

The generated reachable graph is passed to the generic BFS checker. Completed
transactions are terminal states, not deadlocks.

## Negative-control experiment

The builder has an explicitly named fault-injection switch:
`release_tail_on_arrival=True`. It models the tempting but incorrect rule
that frees the VC as soon as the tail arrives. The checker must produce a
counterexample: the tail is still buffered, but the VC owner has already been
cleared. With a second packet, this can permit an unsafe reallocation while
the first packet still occupies the receiver buffer.

The negative control is important: it demonstrates that the invariant is
capable of rejecting a known-bad transition rule, rather than merely passing
the intended implementation.

## What this establishes—and what it does not

A passing run proves the stated invariant for every state reachable in the
generated finite abstraction at the selected bounds. A failing negative
control demonstrates detection of the injected early-release defect.

It does **not** prove that the abstraction is a complete representation of
`vc_router_simulator.py`, nor does it prove multi-VC or multi-router
deadlock freedom, allocator fairness, timing correctness, credit-wire
correctness, packet ordering across independent routes, or RTL correctness.
The current model has one VC and no link propagation events, arbitration,
multiple outputs, or crossbar.

## Next verification bridge

The next step is a refinement relation between this abstract model and the
event-driven simulator: identify simulator events corresponding to abstract
HEAD/BODY/TAIL arrival and receiver consumption, then compare legal state
transitions on bounded traces. Only after that bridge is validated should the
model expand to multiple VCs, per-VC credits, competing outputs, and router
allocation stages. State-space growth must be measured and controlled rather
than hidden.
