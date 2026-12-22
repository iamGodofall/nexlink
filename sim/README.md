# NEXLINK Simulation Workbench

The workbench is an executable, deterministic network-modeling environment.

## Models

### Topology and offered-load estimator

The package provides ring, 2-D mesh, 2-D torus, and fully connected graph constructors; deterministic breadth-first shortest paths; all-to-all and permutation traffic demands; and per-edge offered-flit load analysis.

### Packet-level store-and-forward simulator

The simulator accounts for:
- packet serialization using a configurable integer flits-per-cycle link rate;
- independent full-duplex directed links;
- deterministic contention in demand-input order;
- per-hop router delay;
- packet routes, completion cycles, latency, makespan, and effective delivered flits per cycle.

This is a **cycle-accounted packet-level store-and-forward model**, not a flit-level or cycle-accurate RTL model. Each packet must finish serialization on one link before proceeding to the next. Packets are injected at cycle zero and demand order is the deterministic tie-breaker.

## Explicit limitations

The model does not yet include finite input/output buffers, flit-level pipelining, switch crossbar arbitration, virtual channels, credit-based flow control, adaptive routing, congestion feedback, deadlock analysis, retries, packet loss, link errors, clock-domain crossings, PHY overhead, power, area, or thermal effects. It must not be used to claim physical hardware performance.

## Run

From the repository root:

```bash
PYTHONPATH=sim python -m unittest discover -s tests -v
PYTHONPATH=sim python -m nexlink_sim.cli --topology ring --nodes 4 --traffic all-to-all --flits 4
```

The CLI emits a JSON result bundle suitable for saving and comparing experiments. Record the exact command and source revision alongside any retained result.

## Research sequence

1. Validate graph construction and deterministic routing.
2. Model packet serialization, directed-link contention, and router delay.
3. Add flit-level pipeline behavior, finite queues, and explicit arbitration.
4. Add virtual channels, credit flow control, and deadlock analysis.
5. Add workload traces, adaptive routing, and reproducible result bundles.
6. Calibrate model assumptions against published data and, later, FPGA measurements.

Never interpret offered load as achieved throughput or simulated behavior as physical hardware performance.
