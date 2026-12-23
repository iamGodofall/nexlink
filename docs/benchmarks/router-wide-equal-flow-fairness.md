# Equal-Flow Output Fairness Regression

**Status:** Deterministic simulator regression. Per-policy measurements are
emitted by the test at runtime.

## Question

Does router-wide buffer sharing preserve equal output service when four
continuously backlogged sources contend for the same output? This isolates
arbitration fairness from the unequal packet sizes in the bursty-incast test.

## Workload and controls

- Four sources feed router r; r forwards to one sink.
- Each source offers one 16-flit packet at cycle zero (64 flits total).
- Input depth 4, four VCs, one-cycle forward and reverse-credit latency.
- Zero modeled router latency.
- One read and one write port per logical bank.
- Compare fixed, shared, four-bank per-link, and four-bank router-wide modes.
- Router-wide modes exercise dynamic, port-local, VC-interleaved and XOR placement.

## Pass conditions

For every allocation mode:
- all 64 flits arrive in packet order;
- credit conservation and the credit-pipeline invariant pass;
- all VCs are released;
- the four input queues receive exactly 16 output grants each;
- Jain's fairness index is exactly 1.0;
- router-wide pools reclaim every slot at completion.

The test also prints makespan, throughput, credit stalls and bank-port stalls.

## Interpretation

This is a controlled equal-flow fairness test, not a proof of starvation
freedom for arbitrary traffic. It does not establish bounded waiting under
continuous adversarial arrivals, unequal packet sizes, changing routes,
multi-hop contention, or pathological bank conflicts. Those require separate
adversarial and long-horizon tests.

The simulator's bank model is logical. It does not establish SRAM macro timing,
physical area, wiring, power, clock frequency, or silicon feasibility.

## Reproduction

    PYTHONPATH=sim python -m unittest discover -s tests -p test_router_wide_fairness.py -v
