# Router-wide shared buffer pool: architecture and proof obligations

## Why this is the next boundary

The current `fixed`, `shared`, and `banked` modes model capacity per directed link and VC pool. The bank read/write counters add router-scoped access contention, but they do not yet implement one physical storage pool shared by every input port of a router. Those are different architectures and must not be conflated.

The next experiment is a router-wide pool whose physical banks are shared across input ports and VCs. This is a more consequential design question than simply increasing the bank count: it tests whether global capacity elasticity can offset arbitration, port, locality, and wiring costs.

## State and accounting model

For each router (r), define a finite data-slot capacity (C_r), partitioned into banks (b). Every slot has exactly one state:

1. **Free**: available to be reserved by an eligible incoming channel.
2. **Forward-reserved**: a sender has launched a flit and the flit is still in the forward pipeline.
3. **Resident**: the flit occupies a receiver input queue.
4. **Release-pending**: the receiver consumed the flit, but the chosen credit/ownership protocol has not yet made the slot reusable.

The conservation equation is:

`C_r = F_r + B_r + R_r + U_r`

where (F_r), (B_r), (R_r), and (U_r) count free, forward-reserved, resident, and release-pending slots. No transition may create or destroy a slot.

A key design choice must remain explicit: a conventional per-VC credit is a sender's permission to consume a reserved downstream slot. A centralized allocator that makes a consumed slot available to a *different* input/VC before the original reverse credit returns is not equivalent to the existing per-VC credit pipeline. It requires a separate global slot token or a precisely specified credit-reassignment protocol. The first implementation should use conservative release: a slot remains unavailable for reallocation until its release event is acknowledged. A later experiment may test safe early reassignment with a distinct token ledger.

## Reservation and packet ownership

- A HEAD must acquire both a downstream VC lease and a router-wide slot reservation before launch.
- BODY and TAIL remain pinned to the packet's lease and cannot migrate to another VC mid-packet.
- A TAIL does not release the VC lease merely because it arrives; release follows the documented receiver-consumption rule.
- A reservation must identify its router, bank, input port, VC, packet, and flit sequence.
- If the packet stalls, its already reserved slots remain accounted for; no second flow may borrow them.
- Minimum guarantees, if enabled, must be protected across *all* eligible input-port/VC requesters at that router, not just VCs attached to one directed edge.

## Bank mapping and service

Treat bank mapping as an independent design variable, not an accidental consequence of VC numbering. Candidate policies:

- **Port-local**: bank determined primarily by input port, minimizing local muxing but risking port imbalance.
- **VC-interleaved**: distribute VCs across banks to reduce same-port conflicts.
- **XOR/hash**: combine input-port identity, VC, and optionally destination/output class; deterministic and hardware-cheap candidates should be compared.
- **Dynamic placement**: choose among banks with available capacity and ports, subject to packet pinning and bounded metadata cost.

Each bank needs explicit per-cycle service constraints:
- read ports;
- write ports;
- whether read and write can occur in the same cycle;
- whether multiple reads/writes can target the same row or macro;
- arbitration policy and maximum wait;
- conflict behavior and backpressure point.

Do not assume that independent read and write counters imply a physically realizable SRAM. A single-port macro, a 1R1W macro, and a multiported register-file-like structure have different area, timing, and power costs. Model these as separate configurations.

## Required invariants

1. **Global capacity:** (0 le F_r + B_r + R_r + U_r = C_r) for every router.
2. **Unique slot ownership:** every non-free slot has exactly one reservation identity.
3. **No double allocation:** one slot cannot be reserved by two flits, even when reverse credits are delayed.
4. **VC exclusivity:** one packet owns a VC until the specified tail-release transition.
5. **Flit order:** each packet's sequence arrives and is consumed monotonically.
6. **Credit/token conservation:** per-VC credits and global slot tokens each have their own exact conservation equations; never merge the ledgers.
7. **Guarantee preservation:** borrowing cannot consume capacity reserved for another eligible requester.
8. **Bounded service:** under stated fairness assumptions, a continuously eligible bank request cannot starve.
9. **Deadlock analysis:** resource dependencies include VC leases, global slots, bank ports, and any allocator queues. Acyclicity must be shown under the actual routing and allocation policy; local tests are not a proof of global deadlock freedom.

## Controlled experiment matrix

Hold topology, offered traffic, release schedule, link latency, router latency, credit latency, aggregate router capacity, and endpoint behavior constant. Compare:

- fixed per-input/per-VC buffers;
- per-link shared pools (existing model);
- per-link banked pools (existing model);
- router-wide pool with one bank;
- router-wide pool with multiple banks;
- router-wide pool with multiple banks and alternative mapping policies.

Sweep at least:
- uniform random traffic;
- permutation traffic;
- transpose and hotspot traffic;
- synchronized incast;
- burst and periodic traffic;
- asymmetric mixed-size flows;
- adversarial bank-conflict patterns.

Report, per configuration:
- delivered throughput and offered-load saturation point;
- packet latency p50/p95/p99 and tail latency;
- per-flow throughput and Jain fairness;
- maximum and distribution of queue occupancy;
- bank utilization, read/write conflicts, and conflict wait cycles;
- free capacity stranded by bank placement;
- allocator queue depth and reservation latency;
- VC-allocation, credit, bank, and crossbar stalls;
- maximum wait and starvation events;
- exact slot/credit/token conservation and packet-order checks.

A result is an architectural advantage only if it survives equal-capacity and equal-resource comparisons. More banks or ports are not free: report the additional storage replication, port count, arbitration state, wiring, and estimated implementation cost alongside performance.

## Implementation sequence

1. Build a small pure state-transition model for one router-wide pool. Exhaustively enumerate short traces and prove the slot and ownership invariants.
2. Add a deterministic bank allocator with explicit mapping, read/write service, and bounded arbitration.
3. Integrate the allocator into the event-driven router without changing the existing modes.
4. Add negative controls that intentionally double-allocate a slot, release a slot early, violate packet pinning, and starve a requester; each must be detected.
5. Run matched workloads and publish raw deterministic results, not only a selected winning configuration.
6. Only after the model survives adversarial tests, translate the design into RTL and measure synthesis, timing, area, and power. Simulator cycle counts are not silicon measurements.

## Evidence boundary

This document is an architecture specification and experiment plan, not a claim that a router-wide shared pool has been implemented or that it outperforms fixed or per-link banking. The current simulator's per-directed-link capacity accounting and router-scoped bank access counters remain distinct abstractions until the global slot ledger is implemented and verified.
