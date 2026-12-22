# Credit-window and bandwidth-delay-product experiments

The `nexlink_sim.credit_sweep` module runs a deterministic Cartesian sweep over
finite-buffer virtual-channel router configurations. It measures the actual
integrated simulator rather than substituting an analytical estimate.

## Run

From the repository root:

```bash
PYTHONPATH=sim python - <<'PY'
from nexlink_sim.credit_sweep import run_credit_sweep
from nexlink_sim.topology import mesh
from nexlink_sim.traffic import all_to_all

graph = mesh(3, 3)
result = run_credit_sweep(
    graph,
    all_to_all(graph.nodes, flits=8),
    buffer_depths=(1, 2, 4, 8),
    virtual_channel_counts=(1, 2, 4),
    link_latencies=(0, 1, 2),
    credit_return_latencies=(0, 1, 2, 4),
    router_latency_cycles=1,
)
print("configurations:", result["configuration_count"])
for row in result["pareto_frontier"]:
    print(row)
PY
```

## Metrics

Each row records buffer depth, VC count, forward and reverse latency,
configured buffer slots, delivered throughput, packet p50/p95/p99 completion
latency, credit and VC-allocation stalls, peak reverse credits in flight,
credit conservation and the online pipeline invariant.

Configured buffer capacity is defined as:

```
directed_link_count * virtual_channels * input_buffer_depth
```

This is a count of modeled flit slots, not a silicon area estimate. It excludes
metadata, crossbar storage, endpoint queues, wiring, ECC and physical overhead.

## First-order BDP reference

For the current one-flit-per-cycle directed-link model, the sweep reports a
single-hop reference:

```
T_reference = 1 + forward_link_latency
                + router_latency + reverse_credit_latency
BDP_reference = ceil(1 flit/cycle * T_reference)
```

The leading cycle is the simulator's launch-to-arrival event offset. Router
readiness is included as a conservative intermediate-hop term. Destination
consumption can return credit without an intermediate router, so this is a
reference envelope, not an exact universal round-trip for every hop.

The classical bandwidth-delay-product intuition says that enough outstanding
work must exist to cover the time before capacity is returned. It does **not**
mean every VC must always have exactly this depth. Bursty injection, contention,
multiple flows, receiver service, topology, packet length, and the credit
scheduler all affect empirical results. The sweep must be used to test, not
assume, the relationship.

## Pareto frontier

The returned frontier removes configurations dominated on all three measured
objectives:

- fewer configured buffer slots;
- equal or greater delivered throughput;
- equal or lower p95 packet completion latency.

A point on this frontier is not automatically a recommended hardware design.
It is a candidate worth deeper testing under additional workloads and timing
models. A configuration may look efficient on one workload and fail under
incast, adversarial bursts, different packet sizes or multi-hop contention.

## Model boundary

This is a deterministic event-driven research simulation. It assumes one
flit/cycle per directed output and currently does not model credit-link
arbitration, serialization, errors, multi-hop credit routing, physical
implementation, power, area, thermal effects or a measured hardware link rate.
The BDP reference and frontier are model outputs, not measured product claims.
