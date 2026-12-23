# Router-Wide Slot and VC-Credit Integration

## Purpose

The router-wide buffer pool assigns physical storage slots across multiple
input-port/virtual-channel requesters. The per-VC credit mechanism separately
limits how many flits a sender may have outstanding toward each downstream VC.
These ledgers describe different parts of one transfer and must be coupled
without counting one physical slot twice.

The executable resource model is
`sim/nexlink_sim/router_wide_pipeline.py`. It composes the slot inventory in
`router_wide_buffer_pool.py` with one sender-side credit limit per requester.

## Transfer lifecycle

For each flit, the model requires this sequence:

1. **Forward reservation:** reserve one router-wide slot and one sender-side VC
   credit. If either resource is unavailable, no reservation is made.
2. **Arrival:** transition the slot from `forward_reserved` to `resident`.
3. **Receiver consumption:** transition the slot from `resident` to
   `release_pending`.
4. **Reverse-credit acknowledgement:** release the global slot and restore the
   sender-side credit together.

The slot remains occupied while the reverse acknowledgement is outstanding.
This is a conservative reuse policy. An implementation that reassigns storage
before the sender receives a credit must define and verify a separate token
reassignment protocol; this model does not assume one.

## Conservation invariants

Let (S) be the set of active slot tokens and (C_r) the outstanding credits
for requester (r). Let (O_r) be the number of occupied global slots owned by
requester (r).

The executable model checks:

- ( |S| = sum_r C_r )
- ( |S| = C_{total} - F ), where (F) is the global free-slot count.
- ( O_r = C_r ) for every requester.
- (0 le C_r le D), where (D) is the configured per-VC credit depth.
- Slot state transitions cannot skip arrival or receiver consumption.
- A slot cannot be reused before acknowledgement.

The model assumes exclusive ownership of its `RouterWideBufferPool`; external
mutation of that pool while the ledger is active is outside the contract.

## What is and is not demonstrated

The unit tests exercise atomic admission, credit-depth exhaustion, protected
requester guarantees, lifecycle ordering, stale-token rejection, and a
300-cycle deterministic mixed-requester stress schedule. CI compilation,
unit tests, and deterministic smoke experiments validate the software model.

This is **not yet** a packet-level router integration. It does not establish
routing correctness, end-to-end throughput, bank-port timing, deadlock freedom
of a network, SRAM implementation feasibility, area, power, or silicon
performance. The bank-port scheduler remains a separate service model until
its requests are driven by actual router events.

## Next integration boundary

The next step is to bind these resource transactions to the packet simulator's
actual launch, arrival, consumption, and reverse-credit events. That requires
a per-router pool, a stable mapping from each incoming directed link and VC to
a requester, and one token carried with each flit across the modeled pipeline.
Only after those event-level invariants pass should the model be used for
matched architecture benchmarks.
