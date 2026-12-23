# Unequal Persistent Incast Fairness Regression

**Status:** Deterministic simulator regression. Per-policy measurements are
emitted by the test at runtime.

## Question

Does the output arbiter continue to serve every active input when contenders
have unequal packet sizes and arrive at different times? The test deliberately
keeps a long packet active while shorter packets join and leave the contention
set.

## Workload and controls

- Four sources converge on router r and share one output to sink.
- Packet sizes are 64, 32, 16 and 8 flits (120 total).
- Release cycles are 0, 0, 4 and 8, respectively.
- Input depth 4, four VCs, one-cycle forward and reverse-credit latency.
- Zero modeled router latency.
- One read and one write port per logical bank.
- Compare fixed, shared, four-bank per-link, and four-bank router-wide modes.
- Router-wide modes exercise dynamic, port-local, VC-interleaved and XOR
  placement.

## Pass conditions

For every allocation mode:
- all 120 flits arrive in packet order;
- credit conservation and the credit-pipeline invariant pass;
- all VCs are released and no credits remain outstanding;
- each source receives exactly its offered number of output grants;
- router-wide pools reclaim every slot at completion.

The simulator also records every output grant cycle per input queue and reports
the largest interval between consecutive grants to the same input queue
(`max_intergrant_gap_cycles`). This is a measured grant-spacing statistic,
not a formal bound on waiting time: it excludes time before a queue first
becomes an observed contender and does not prove that an always-backlogged
contender is continuously eligible for service.

## Interpretation and limits

This checks completion and service accounting for a finite unequal-flow
incast. It is stronger than equal-size simultaneous packets, but it is not a
formal bounded-wait proof: it does not yet record every grant timestamp or
establish a maximum service gap under unbounded arrivals. It also does not
cover arbitrary multi-hop route interactions or physical SRAM timing.

A passing result establishes simulator behavior only, not hardware fairness or
performance. The next step is to track continuously eligible-but-unserved
contenders explicitly, distinguish arbitration blocking from bank/credit
resource blocking, and derive or falsify a service-gap bound under adversarial
arrival schedules.
