# Router-Wide Slot and VC-Credit Integration

## Status

**Implemented in the packet-level VC router simulator.** The mode is available
as `buffer_allocation_mode="router_wide"` in `VCRouterConfig` and through
the CLI's `--buffer-allocation-mode router_wide` option.

This is a discrete-event software model, not RTL or a physical router.

## Resource scope and capacity

Each router receives one finite slot pool shared across all of its incoming
directed links and virtual channels. A requester is identified by
`(upstream_neighbor, virtual_channel)`.

For router (r), with (P_r) incoming directed ports, (V) VCs and configured
per-requester depth parameter (D), the modeled pool capacity is:

[
C_r = P_r \times V \times D
]

The aggregate network storage budget is therefore:

[
C_{network} = \sum_r C_r
             = |E_{directed}| \times V \times D
]

This matches the aggregate slot budget of the fixed, shared-per-link and
banked-per-link modes for the same topology and configuration. It does not
mean that the same capacity is available at every individual input port.

The router-wide pool can be partitioned into one or more logical banks per
router. The effective bank count is bounded by the router's slot capacity;
capacity is distributed as evenly as possible. The current simulator uses
deterministic least-occupied placement by default. Alternative policies are
available: port-local, VC-interleaved and XOR. The simulator applies read/write
port limits to the bank holding each slot token. This is still a logical
service model, not a physical SRAM macro or placement model.

## Per-flit lifecycle

For each flit sent over directed edge (u \rightarrow v):

1. **Forward reservation:** at launch, reserve a physical slot in router (v)'s
   global pool for requester ((u, VC)), while incrementing the sender-side
   per-VC outstanding-credit ledger.
2. **Forward traversal:** the slot remains `forward_reserved`.
3. **Arrival:** after the receiver's write-port admission succeeds, advance the
   slot to `resident`. A flit delayed by bank write contention remains
   forward-reserved and cannot be counted as resident prematurely.
4. **Receiver consumption:** when the receiving router forwards the flit, or
   the destination consumes it, advance the slot to `release_pending`.
5. **Reverse-credit acknowledgement:** only when the reverse credit reaches
   the sender is the global slot freed and the sender-side credit restored.

For zero reverse-credit latency, consumption and acknowledgement occur in the
same modeled cycle. For nonzero latency, the slot remains unavailable until the
scheduled acknowledgement event.

The implementation tracks the global slot token separately from the existing
per-VC occupancy counter. The latter remains the sender's credit accounting;
it is not added a second time to physical storage capacity.

## Conservation and protocol checks

The packet simulator continues to check the per-VC pipeline identity:

[
C_{reserved} = F_{forward} + B_{receiver} + R_{reverse}
]

The router-wide ledger additionally checks:

- active global slot tokens equal outstanding per-VC credits;
- occupied slots equal the sum of outstanding credit tokens;
- each requester’s slot occupancy equals its outstanding credit count;
- no slot is released before receiver consumption and reverse acknowledgement;
- no token is duplicated, forged, lost, or reused;
- total router-wide capacity remains constant;
- packet flit order and VC ownership are preserved.

The pool's protected minimum is applied to each incoming-port/VC requester.
Unused capacity can be borrowed across both VCs and incoming ports without
consuming another requester's unmet minimum.

## Matched cross-port borrowing experiment

The deterministic regression
`test_router_wide_pool_borrows_idle_input_port_capacity_at_equal_total_budget`
compares fixed, shared-per-link, banked-per-link and router-wide allocation.

- Same topology and 16-flit demand.
- Same link, router and reverse-credit latencies.
- Same input depth and VC count.
- Same aggregate network slot budget across all four modes.
- Idle neighboring input ports deliberately create borrowable capacity.
- The experiment checks complete delivery, credit conservation, and router-wide
  slot reclamation.

Recorded output and interpretation are in
`docs/benchmarks/router-wide-cross-port-borrowing.md`.

## Evidence boundary

The experiment demonstrates a benefit for one controlled synthetic workload.
It does **not** establish universal throughput superiority, deadlock freedom
for arbitrary routing, SRAM feasibility, physical timing, area, power, wiring
cost, or silicon performance. The result is a simulator observation and must
be challenged with incast, permutation, transpose, uniform-random, burst,
multi-flow fairness, bank conflicts, and adversarial traffic before making
broader claims.

## Additional protocol and contention regressions

The packet-level tests now also cover:

- Two equal simultaneous flows sharing an output: Jain's output-grant fairness
  index is 1.0, with eight grants per flow.
- A single router-wide bank with one read and one write port: concurrent
  multi-input arrivals and departures produce observable read/write stalls.
- Increasing that bank to two read and two write ports removes those modeled
  stalls for the same test traffic.
- Dynamic placement across two router-wide banks can place simultaneous flows
  in different banks, avoiding the tested single-bank read/write conflicts
  while retaining one read and one write port per bank.
- In a two-flow mapping challenge, VC-interleaving maps two VC-0 requesters to
  the same bank and exposes read/write conflicts; dynamic placement avoids
  those conflicts for the tested schedule. Port-local and XOR also separate
  the selected source ports in that particular topology.
- All configurations deliver all flits and conserve credits and slot tokens.
- CLI dispatch of the router-wide allocation mode.

CI run #155 passed with 181 unit tests; CI #157 passed with 182 tests after
multi-bank placement was added; CI #159 passed with 184 tests after bank-mapping
policy coverage was added. Each run also passed deterministic smoke experiments.

## Next engineering work

1. Challenge fairness with unequal, bursty and continuously backlogged flows;
   measure per-requester p50/p95/p99 wait, starvation and bounded service.
2. Compare dynamic least-occupied placement against port-local, VC-interleaved
   and XOR mappings under broader skewed and adversarial traffic.
3. Measure bank utilization, conflicts, allocator delay and bounded wait.
4. Compare dynamic guarantees, admission policies and allocator complexity.
5. Add synthesis/FPGA/physical evidence only when an implementation exists.
