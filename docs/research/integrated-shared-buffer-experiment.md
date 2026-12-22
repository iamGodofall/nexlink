# Integrated shared-buffer pool experiment

The integrated wormhole router now supports two allocation modes with the
same aggregate slot budget per directed link:

- `fixed`: each VC is limited to `input_buffer_depth` reserved slots.
- `shared`: all VCs draw from a pool of
  `input_buffer_depth * virtual_channels` slots. A per-VC minimum guarantee
  protects the unmet reservation of every other VC before a new slot is
  granted.

VC ownership remains packet-exclusive and HEAD/BODY/TAIL pinning is unchanged.
The pool counts sender reservations across forward flits, receiver buffers and
reverse credits in flight, so a slot is not reusable until its credit returns.
This keeps the existing per-VC credit-pipeline invariant meaningful while
allowing aggregate capacity borrowing.

## Controlled experiment

Use identical topology, demands, link/router/credit latencies, VC count and
aggregate slot budget. Change only `buffer_allocation_mode`. Compare
completion time, throughput, p95/p99 latency, credit stalls, peak occupancy,
fairness, and credit conservation. A single packet on one VC can demonstrate
borrowing from an idle VC, but cannot establish multi-flow fairness. Adversarial
multi-flow and incast tests are required before making broader claims.

## Important physical boundary

This is a logical shared-capacity allocator in a simulator. It does not yet
model SRAM banking, read/write port conflicts, multi-bank placement,
crossbar-to-bank wiring, allocator pipeline delay, fragmentation, timing,
power, area or thermal effects. A physically banked shared pool may not behave
like a zero-cost unified memory. The experiment establishes only the behavior
of the encoded allocation policy.


## Banked shared-buffer experiment

The integrated router now has a third logical allocation mode, `banked`. It partitions the same aggregate slot budget across a configurable number of banks and maps VC index (v) to bank (v \bmod B). VCs may borrow unused capacity from other VCs in their bank while preserving each peer's unmet minimum guarantee. Capacity in another bank is intentionally inaccessible: this models locality/partitioning and exposes the trade-off between local sharing and stranded capacity. `shared` is the one-bank limiting case; `fixed` retains independent per-VC limits.

This is still an allocation abstraction, **not** an SRAM implementation. It does not yet model bank read/write ports, simultaneous accesses, crossbar bandwidth, bank conflicts, allocator pipeline stages, wire delay, area, power, or physical timing. The tests establish accounting and a bounded borrowing case only. They do not establish that banking improves performance or PPA.

Example configuration: `VCRouterConfig(input_buffer_depth=2, virtual_channels=4, buffer_allocation_mode="banked", buffer_bank_count=2, shared_buffer_minimum_per_vc=1)`. Compare fixed, banked and shared modes with identical aggregate capacity and traffic; report both gains and capacity stranded in other banks.
