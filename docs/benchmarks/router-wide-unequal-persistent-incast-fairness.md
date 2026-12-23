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

The simulator records every output grant cycle per input queue and reports
the largest interval between consecutive grants (`max_intergrant_gap_cycles`).
It also tracks consecutive ready-candidate cycles without a grant
(`max_consecutive_eligible_wait_cycles`, with per-input breakdown).

For every candidate on every cycle, the simulator now records exactly one
service outcome and exposes per-contender eligible-cycle totals plus outcome
counts. Outcomes distinguish a bank read-port block, unavailable downstream
VC, downstream credit/buffer-capacity block, a grant, and
`not_examined_after_grant`. The last category is intentionally conservative:
once the first grant consumes resources, later candidates are not probed, so
the simulator does not pretend to know whether they would independently have
been resource-blocked. Tests require the outcome counts to sum exactly to each
contender's eligible cycles. These are measured simulator observations, not a
formal worst-case bound for arbitrary traffic.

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

## Arbitration challenger: oldest-ready-first

The integrated router now supports an experimental `oldest_ready` policy in
addition to the round-robin baseline. It orders currently ready input queues by
the cycle at which their head flit became ready; ties retain the order that
round-robin would have selected. Resource checks remain in the arbitration
scan, so a blocked older contender does not prevent a younger feasible
contender from using the output.

The adversarial unequal-incast regression runs this challenger against the
same router-wide dynamic-bank workload and checks delivery, packet order,
credit/slot conservation, per-flow grant totals and service-outcome accounting.
This is an experiment, not a claim that age-based arbitration is superior.
The current age is head-flit ready time, not packet age or accumulated service
debt. Starvation freedom under arbitrary traffic is not established.

## Arbitration result: oldest-ready is not a universal improvement

CI run #171 (commit `e8d109d9`) completed the unequal persistent-incast
comparison. Router-wide dynamic-bank configurations used identical traffic,
buffer resources, link timing and bank settings; only arbitration changed.

| Metric | Round-robin | Oldest-ready |
|---|---:|---:|
| Delivered flits | 120 | 120 |
| Makespan | 123 cycles | 123 cycles |
| Throughput | 0.9756 flits/cycle | 0.9756 flits/cycle |
| Maximum inter-grant gap | 4 cycles | 9 cycles |
| Maximum consecutive eligible wait | 3 cycles | 15 cycles |
| Credit stalls | 0 | 0 |
| Bank-write stalls | 31 | 22 |

Age priority reduced bank-write stalls by 9 in this run but increased the
worst inter-grant gap by 125% and maximum eligible-wait streak by 5x, without
improving makespan or throughput. It therefore fails this workload as a
fairness improvement. Head-flit age alone is not a sufficient arbitration
objective under unequal backlogs and resource interactions.

The regression now preserves this counterexample. Oldest-ready remains
available for research, but round-robin remains the baseline. This is one
deterministic workload, not a universal ranking of schedulers.

## Arbitration challenger: longest eligible wait

A second challenger, `longest_wait`, orders currently ready contenders by
their consecutive eligible-but-unserved streak. Ties retain the round-robin
order. The streak includes cycles in which a contender is ready but blocked
by bank-read capacity, downstream VC ownership, or downstream buffer/credit
capacity. The scheduler still checks each contender's resources in priority
order and continues scanning after a blocked contender; it never reserves an
output grant for a resource-infeasible candidate.

This policy differs from oldest-ready: it measures observed service deprivation
within the current eligibility episode, not the timestamp at which a head flit
first became ready. It is an experimental heuristic, not a starvation-freedom
proof. A contender's streak resets when it receives service or leaves the
candidate set. The adversarial regression now compares it under the exact same
router-wide dynamic-bank workload as round-robin and oldest-ready. CI run #174 (commit `141826cc`) passed the full validation workflow and
measured the same unequal persistent-incast workload under all three policies.

| Metric | Round-robin | Oldest-ready | Longest-wait |
|---|---:|---:|---:|
| Delivered flits | 120 | 120 | 120 |
| Makespan | 123 cycles | 123 cycles | 123 cycles |
| Throughput | 0.9756 flits/cycle | 0.9756 flits/cycle | 0.9756 flits/cycle |
| Maximum inter-grant gap | 4 cycles | 9 cycles | 4 cycles |
| Maximum consecutive eligible wait | 3 cycles | 15 cycles | 3 cycles |
| Credit stalls | 0 | 0 | 0 |
| Bank-write stalls | 31 | 22 | 21 |

Longest-wait matched round-robin's makespan, throughput and two measured
service-gap metrics in this workload, while reducing bank-write stalls by 10
(32.3%). It did not increase delivered throughput or reduce completion time.
Its grant-cycle trace is emitted by the regression so future changes can
inspect whether the same aggregate metrics conceal a different service order.

This is a single synthetic topology/workload and one deterministic bank
mapping. It does not establish a general performance win, a hardware advantage,
or starvation freedom. Round-robin remains the default until a broader
workload matrix shows robust improvements without regressions.


## Expanded arbitration regime matrix

CI #176 adds a matched three-policy comparison across four additional
synthetic contention regimes: equal simultaneous flows, severe packet-size
skew, staggered bursts, and late-arriving competing waves. The matrix also
varies bank count, bank read/write port counts, forward-link latency and
reverse-credit latency between cases. Within each case, all three arbitration
policies receive identical conditions.

Every run checks full flit delivery and order, credit and pipeline
conservation, complete VC release, router-wide slot reclamation, exact
per-source grant totals, and eligible-cycle/service-outcome accounting. It
emits makespan, throughput, inter-grant gap, eligible-wait, bank stalls and
credit stalls for comparison.

The matrix is a robustness screen, not a random or exhaustive exploration.
It deliberately does not assert that one policy wins: the measurements must
show whether an advantage persists, disappears, or reverses across regimes.
All cases are single-output incast workloads and do not establish multi-hop
fairness or a formal starvation bound.
