# Router-Wide Cross-Port Borrowing: First Matched Result

**Status:** Reproducible simulator experiment; not a hardware measurement.

## Reproduction

Run the regression in the NEXLINK repository:

```bash
PYTHONPATH=sim python -m unittest discover -s tests -p test_vc_router_simulator.py -v
```

The relevant test is
`IntegratedVCRouterTests.test_router_wide_pool_borrows_idle_input_port_capacity_at_equal_total_budget`.

## Controlled setup

- Topology: six undirected links, forming two connected hubs with idle neighboring
  ports available for borrowing.
- Demand: one 16-flit packet from node `a` to node `d`.
- Input depth parameter: 2.
- Virtual channels per directed link: 2.
- Link propagation latency: 3 cycles.
- Router latency: 0 cycles.
- Reverse-credit latency: 3 cycles.
- Protected minimum: 1 slot per requester.
- Same topology, workload and timing parameters in all modes.
- Aggregate network capacity: 48 slots in every mode
  (`12 directed links × 2 VCs × 2 slots`).

The four allocation modes are fixed per-VC, shared per directed link,
two-bank per directed link, and one-bank-per-router router-wide sharing.

## Observed results

| Allocation mode | Completion cycle | Throughput (flits/cycle) | Max occupancy of one VC requester | Credit stalls |
|---|---:|---:|---:|---:|
| Fixed | 58 | 0.2759 | 2 | 35 |
| Shared per link | 43 | 0.3721 | 3 | 20 |
| Banked per link (2 banks) | 58 | 0.2759 | 2 | 35 |
| Router-wide | **23** | **0.6957** | **7** | **0** |

All modes delivered all 16 flits and passed the simulator's credit-pipeline
conservation checks. The router-wide pool returned all slots to the free state.

## What this result supports

Under this specific workload and model:

- Router-wide allocation completed 20 cycles earlier than shared-per-link
  allocation (about 46.5% lower completion cycle).
- Measured simulator throughput was about 1.87× the shared-per-link result.
- It used idle capacity from other incoming ports, allowing the active
  requester to hold more flits than the per-link pool allowed.
- The fixed and two-bank-per-link configurations did not expose the same
  cross-VC/cross-port borrowing opportunity in this scenario.

## What it does not support

This is one synthetic, single-flow workload on a simplified discrete-event
router. The graph deliberately includes idle neighboring ports, so it is a
targeted test of cross-port borrowing—not a representative average workload.

The simulator does not model SRAM macro area, physical wire length, placement,
clock frequency, dynamic power, allocator critical path, crossbar timing, or
manufacturing constraints. It does not prove that router-wide sharing wins
under multi-flow contention, fairness constraints, hotspots, or adversarial
bank access.

The result is evidence that the architecture can exploit stranded capacity
in this modeled case. It is not yet evidence of a product-level or silicon
advantage.

## Next falsification tests

- Simultaneous multi-source incast and output contention.
- Multiple independent flows competing for the same router-wide pool.
- Per-requester starvation and bounded-wait measurements.
- Random, permutation, transpose, burst and hotspot traffic.
- Single-port, 1R1W and multiported bank variants.
- Sensitivity to protected minimums, pool size, VC count and credit latency.
- Repeated seeds and workload sweeps, with raw per-flow metrics.


## Multi-flow and port-contention checks

The packet-level regression suite also includes two independent challenges:

- **Equal-flow fairness:** two simultaneous eight-flit flows enter a router from
  different ports and contend for the same output. Router-wide allocation
  preserves a Jain output-grant fairness index of 1.0, with eight grants per
  input flow.
- **Finite bank service:** two simultaneous flows use different outputs but
  share the same router-wide bank. A one-read/one-write-port configuration
  records both read and write stalls. Raising the logical bank to two
  read/two write ports removes those modeled stalls for this test. Both
  configurations deliver all flits and conserve credits and slot tokens.

These checks validate fairness and the existence of a bank-port bottleneck;
they do not establish that adding ports is free. Additional ports have
implementation, area, wiring and power costs that this simulator does not
estimate.


## Dynamic multi-bank extension

The packet-level simulator now supports multiple banks inside each router-wide
pool. Capacity is distributed across the requested bank count, bounded by the
router's available slots. Dynamic placement chooses a currently least-occupied
bank with deterministic tie-breaking. The bank selected at reservation remains
the bank charged for the slot's write and read service.

A two-flow regression verifies that two simultaneous flows assigned to separate
banks can progress with one read and one write port per bank without the
single-bank conflicts observed in the one-bank control. The control and
multi-bank cases both deliver all flits and conserve credits and slots.

This establishes that bank partitioning can relieve a modeled port bottleneck
when placement distributes concurrent requests. It does not establish that
dynamic placement is optimal, nor does it account for physical bank distance,
crossbar cost, arbitration delay, area, power or wiring.


## Bank-mapping policy challenge

The router-wide simulator exposes four placement policies through
`router_wide_bank_mapping` and the CLI's `--router-wide-bank-mapping`:

- `dynamic`: choose the least-occupied bank, deterministic tie-break.
- `port_local`: prefer a stable bank derived from the incoming port.
- `vc_interleaved`: map by VC index.
- `xor`: map using a stable port number XOR the VC index.

A two-flow regression deliberately sends both active requesters on VC 0.
VC-interleaving therefore sends both toward the same bank and exhibits read
and write port conflicts. Dynamic placement distributes their reservations
across banks and avoids those conflicts in this schedule. Port-local and XOR
also separate the two chosen source ports in this particular graph.

This is a targeted mapping result, not a universal ranking. Other topologies,
VC assignments, skew, bank capacities and access patterns can reverse the
ordering. The policies must be compared over a workload suite before selecting
a default for an actual design.
