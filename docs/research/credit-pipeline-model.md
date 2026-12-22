# Explicit credit-pipeline model

## Motivation

The multi-VC model checks per-VC occupancy and ownership, but returns a credit
instantaneously when the receiver consumes a flit. Real credit-based flow
control has at least two distinct places where capacity resides: the receiver
buffer and the reverse credit path. A sender cannot reuse a slot merely because
the receiver consumed it; it must receive the corresponding credit update.

Implementation: `sim/nexlink_sim/credit_pipeline_model.py`.

## State and conservation law

For every virtual channel, the model tracks:

- Sender-available credits.
- Flits launched but not yet arrived at the receiver.
- Flits resident in the receiver FIFO.
- Credits returned by the receiver but not yet received by the sender.

The exact invariant is:

`C = S + F + B + R`

where `C` is configured buffer capacity, `S` is sender-available credits,
`F` is forward flits in flight, `B` is receiver-buffer occupancy, and
`R` is reverse credits in flight.

Transitions are separated into four independently interleavable actions:

1. **Launch:** consumes a sender credit and places the next flit in the
   forward pipeline.
2. **Forward arrival:** moves the oldest in-flight flit into the receiver FIFO.
3. **Receiver consumption:** removes the oldest buffered flit and creates a
   pending reverse credit. TAIL consumption releases the VC.
4. **Credit arrival:** removes a pending reverse credit and restores one
   sender-available credit.

The model also checks exclusive packet-to-VC assignment, buffer ownership,
FIFO order across receiver and forward stages, and all counter bounds.

## Negative control

`release_tail_on_arrival=True` deliberately frees a VC when its tail reaches
the receiver, before that tail is consumed. The checker must find a state with
a tail still in the receiver FIFO and no matching owner.

## Scope

The model exhaustively explores all reachable interleavings in its finite
abstraction. It establishes per-VC capacity conservation across the modeled
stages and checks the tail-lifetime rule under those interleavings.

It does not yet model numerical link latency, simultaneous clock edges,
arbitration, multi-hop routes, credit-message loss/corruption, multiple flits
per cycle, or the complete event schedule of the integrated simulator. It is
not a hardware proof or a general deadlock-freedom result. The next step is
trace refinement against the event-driven simulator, followed by bounded
multi-router composition.
