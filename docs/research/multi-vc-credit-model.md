# Exhaustive multi-VC ownership and credit model

## Why expand beyond one VC?

A single-VC abstraction can detect premature release, but it cannot test
whether independent packets use separate channels safely or whether one
channel's credit accounting is isolated from another. The multi-VC model adds
a finite pool of receiver VCs while retaining nondeterministic packet arrival
and receiver consumption.

Implementation: `sim/nexlink_sim/multi_vc_model.py`.

## State and transitions

The state explicitly contains:

- One FIFO flit buffer per receiver VC.
- One exclusive packet owner per VC.
- One assigned VC (or none) per packet.
- The next flit index for every packet.

A HEAD nondeterministically claims any free VC with available capacity.
BODY and TAIL flits remain pinned to that packet's assigned VC. A receiver
consumes the oldest flit in any nonempty VC. Consumption returns one credit.
TAIL consumption releases the owner and packet-to-VC assignment.

Per-VC credits are represented exactly as:

`credits(vc) = capacity - occupancy(vc)`.

This removes the possibility of the model accidentally incrementing a credit
counter without removing a flit, or decrementing it without adding one. A
future cycle-accurate model should represent credit messages in flight
explicitly; this abstraction models instantaneous local return on consumption.

## Exhaustive invariants

For every reachable state, the checker verifies:

1. Buffer count and owner/assignment vector sizes match the configured VC and
   packet counts.
2. Each VC occupancy is within capacity and each derived credit is in
   `[0, capacity]`.
3. A packet cannot own multiple VCs and a VC cannot be assigned to multiple
   packets.
4. Every nonempty VC buffer contains flits from only its owner.
5. Packet-to-VC assignments and VC owners agree in both directions.
6. Flit indices in each buffer preserve FIFO order and remain in packet bounds.

The negative-control option `release_tail_on_arrival=True` injects early
release. The invariant checker must find a reachable state where a tail is
still buffered but no longer has a matching owner.

## Scope and limitations

This is exhaustive for the generated finite state graph and selected bounds.
It demonstrates safe channel separation and exact local occupancy/credit
bounds within this abstraction. It does not model credit round-trip latency,
credit messages in flight, crossbar arbitration, multiple router hops,
routing dependencies, fairness, timed progress, or the concrete simulator's
entire event schedule. It is not a proof of deadlock freedom for NEXLINK.

The next refinement is to introduce explicit send/arrival/credit-return events
and compare abstract transitions against the event-driven router, then model
multiple routers and routing dependencies.
