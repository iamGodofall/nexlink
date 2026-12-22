# NEXLINK Simulation Workbench

The first software milestone is a deterministic topology and traffic-load model.

## Current scope

The initial package provides ring, 2-D mesh, 2-D torus, and fully connected graph constructors; deterministic breadth-first shortest paths; all-to-all and permutation traffic demands; and per-edge offered-flit load analysis.

## Explicit limitations

This first model is **not** a cycle-accurate network simulator. It does not yet model link capacity, serialization, switch pipeline latency, arbitration, queueing, credits, virtual channels, congestion feedback, retries, packet loss, or physical-layer overhead. Its output is useful for checking routes and comparing static path-load distributions only.

## Run

From the repository root:

```bash
python -m unittest discover -s tests -v
python -m nexlink_sim --help
```

The CLI is planned for the next implementation increment. Until it exists, use the package APIs from Python with `PYTHONPATH=sim`.

## Research sequence

1. Validate graph construction and deterministic routing.
2. Add link capacities and serialization.
3. Add discrete-event queues and arbitration.
4. Add virtual channels and deadlock analysis.
5. Add workload traces and reproducible result bundles.

Never interpret offered load as achieved throughput or simulated behavior as physical hardware performance.
