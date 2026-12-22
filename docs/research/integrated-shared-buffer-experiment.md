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


## Finite bank read-port contention

The integrated model now limits reads from each input-buffer bank per cycle. A bank is scoped to one incoming directed link and a VC group: fixed mode maps each VC to its own bank, shared mode maps all VCs to one bank, and banked mode uses `vc_index % buffer_bank_count`. The `buffer_bank_read_ports` setting limits how many buffered flits can be read from that bank in one cycle. A blocked eligible input increments `bank_read_stalls`; successful reads increment `bank_reads`. Endpoint LOCAL injection queues are outside this receiver-SRAM model.

A multi-flow regression sends two packets over one incoming link and then toward different outputs. With one shared bank and one read port, simultaneous forwarding requests contend; splitting the VCs across two banks removes that particular conflict. This establishes the expected behaviour of the explicit port abstraction, not a general throughput advantage. The model still does not represent write-port conflicts, SRAM macro timing, crossbar contention, allocator pipeline depth, bank physical placement, wires, area, power, or clock frequency. A real implementation may trade extra banks and ports for area and routing cost.


## Finite bank write-port contention

Receiver-side writes are constrained separately from router-side reads. Each intermediate flit arrival must acquire one write port in its mapped router bank. If the bank has exhausted its per-cycle write ports, the forward event remains reserved and is deferred by one cycle; it is not dropped and its credit is not returned. Results expose `bank_writes` and `bank_write_stalls`, with configurable `buffer_bank_write_ports`.

The regression creates simultaneous arrivals at one router from independent incoming links. A single shared bank with one write port serializes those arrivals; two banks can accept them independently under the test's VC/bank mapping. This demonstrates the explicit port constraint, not a general physical-design advantage. SRAM macro behaviour, read/write same-cycle semantics, banking area, wires, clock frequency, write-data routing and physical power remain unmodelled.


## Read-port contention: evidence status

The current multi-input/multi-output workload did not reliably create simultaneous eligible reads to the same bank. The read-port counter and mapping remain implemented, but this experiment is not evidence that bank-count changes reduce read stalls. The regression was removed rather than retaining an assertion the workload does not support. A dedicated concurrent-read microbenchmark must first establish simultaneous eligibility, validate arbitration and packet ordering, and only then compare bank configurations. No read-port performance advantage is claimed.
