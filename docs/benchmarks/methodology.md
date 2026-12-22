# Benchmark Methodology

**Status:** Initial methodology; no NEXLINK benchmark results have been published.

## Workload suite

| Workload | Communication pattern | Primary concern |
|---|---|---|
| All-reduce | Many-to-many reduction | Aggregate throughput and synchronization |
| All-to-all | Every endpoint exchanges data | Bisection bandwidth and congestion |
| All-gather | Many-to-many replication | Multicast efficiency |
| Reduce-scatter | Distributed reduction | Routing and reduction placement |
| Tensor parallelism | Frequent collective exchange | Latency and tail latency |
| Pipeline parallelism | Stage-to-stage transfers | Message latency and jitter |
| MoE dispatch/combine | Sparse, skewed all-to-all | Hotspots and load imbalance |
| KV-cache movement | Large, variable transfers | Throughput and memory semantics |
| Random peer traffic | Mixed destinations/sizes | Fairness and congestion stability |

## Required metrics
- Aggregate and per-endpoint goodput
- Link utilization and bisection bandwidth
- Median, p95, p99, and maximum observed latency
- Message-size distribution
- Packet/transaction loss and retry rate
- Congestion and queue occupancy
- Fairness across endpoints and traffic classes
- Switch hops and path distribution
- Estimated energy per bit/byte, with model disclosed
- Area/buffer estimates when synthesis exists

## Experimental controls

Record simulator/version/commit, topology/routing, endpoint/switch counts, link rate and encoding assumptions, link latency, buffer sizes, flow control, packet/transaction sizes, traffic model and seed, warm-up and measurement intervals, repetitions and confidence intervals, host/runtime environment, and known limitations.

## Baseline fairness

Separate published theoretical specifications, vendor-reported measurements, independent physical measurements, NEXLINK simulation, and NEXLINK physical prototype results. Do not compare a simulated fabric to a vendor peak theoretical number as if both were measured under identical conditions.

## First experiment

Implement a deterministic discrete-event model for ring, mesh, torus, fat-tree, Clos, and dragonfly. Start with uniform-random, permutation, all-to-all, and all-reduce traffic. Validate small cases against hand-computable expectations before drawing performance conclusions.

Store each experiment's configuration, seed, raw output, analysis script, and summary together.
