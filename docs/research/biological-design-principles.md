# Biological Design Principles for NEXLINK

**Status:** research programme and testable design hypotheses. Biological analogies are sources of mechanisms, not proof that a direct engineering translation will work.

## Design premise

Biological networks solve difficult problems under local information, noisy observations, finite energy, changing demand, damage, and uncertain environments. NEXLINK will translate specific mechanisms into falsifiable digital-fabric experiments. We will not treat "nature-inspired" as a performance claim.

## Mechanism-to-engineering map

| Biological system | Observed principle | NEXLINK hypothesis | Engineering risk |
|---|---|---|---|
| Ant foraging and stigmergy | Local agents reinforce useful paths through persistent environmental signals; signals decay | Routers can learn destination-specific route preferences from distributed probes and measured flow outcomes | Positive-feedback herding, stale signals, oscillation, unfairness |
| Physarum polycephalum | Transport flow and tube conductance co-adapt; network structure changes with demand | Link/path preference or provisioned capacity can evolve from measured multi-commodity traffic | Slow convergence, local minima, sensitivity to model assumptions |
| Vascular systems | Branch dimensions relate to flow and maintenance cost; transport capacity is not uniformly distributed | Allocate bandwidth, buffering, and link resources according to sustained demand and energy/area cost | Starvation of low-volume flows, burst sensitivity, overfitting steady-state demand |
| Mycelial networks | Distributed interconnected transport networks adapt to patchy resources and damage | Maintain sparse high-capacity routes plus selected alternate cross-links for resilience | Extra links consume area/energy; apparent redundancy may share common failure domains |
| Neural systems | Local signals, prediction, feedback, and plasticity support adaptation | Predict traffic demand and congestion from local history, then pre-position capacity or choose routes | Predictor error, feedback instability, training cost, adversarial traffic |

## Current implementation: stigmergic route learning

`sim/nexlink_sim/bio_routing.py` implements an ant-inspired policy primitive.

For destination d and minimal directed hop (u,v), the policy maintains a positive bounded path signal:

```
tau[d,u,v] in [tau_min, tau_max]
```

After an observed successful path P, it first evaporates existing signals for d:

```
tau <- max(tau_min, (1 - rho) * tau)
```

It then reinforces each hop in P with a reward that decreases with measured latency and congestion:

```
reward = deposit_scale / (1 + latency_cycles + congestion_fraction)
tau[d,u,v] <- min(tau_max, tau[d,u,v] + reward)
```

At each router, candidate selection combines learned signal with live pressure:

```
score(v) = log(tau[d,u,v])
           - w_buffer * buffer_occupancy_fraction
           - w_vc * (1 - free_vcs / total_vcs)
```

A seeded softmax samples among candidates. The candidate set is restricted to shortest-distance-reducing hops. Missing telemetry is pessimistic (full buffer, no free VCs). This is an experimental local policy; the integrated wormhole router still uses fixed routes.

## Why the guardrails matter

1. **Minimal paths only:** prevents this primitive from creating route loops by taking arbitrary detours. It does not establish wormhole deadlock freedom.
2. **Bounded signals:** prevents unbounded positive feedback.
3. **Evaporation:** lets old preferences decay when workloads change.
4. **Live pressure:** prevents historical path preference from completely overriding current congestion.
5. **Seeded stochastic exploration:** makes experiments reproducible while allowing alternatives to be sampled.
6. **Separate escape discipline:** any router integration must use a formally specified deadlock-avoidance mechanism, including VC-class transitions and HEAD-to-TAIL ownership.
7. **Fairness measurements:** evaluate per-flow tail latency and starvation, not just aggregate throughput.

## Experiment plan

### B1 — Stigmergic route adaptation
Compare deterministic shortest path, instantaneous-pressure minimal routing, and stigmergic routing on identical topologies and traffic traces. Measure delivered throughput, packet p50/p95/p99, per-flow fairness, route churn, path stretch, and control overhead.

### B2 — Non-stationary demand
Switch hot destinations and traffic matrices during a run. Measure adaptation time, overshoot, oscillation, stale-path recovery, and whether low-volume flows are starved.

### B3 — Failure and recovery
Remove a link or router, invalidate affected signals, and test whether the policy converges to remaining minimal paths. Distinguish topology failure recovery from congestion response.

### B4 — Physarum-inspired capacity adaptation
Investigate a conductance-like update where heavily used links gain capacity preference and idle links decay. Compare energy/area cost against throughput and robustness. This needs a capacity model; it must not be conflated with route selection.

### B5 — Mycelial resilience
Compare sparse shortest-path structures with deliberately redundant cross-links under single-link, node, and correlated failure. Measure path diversity, fault-domain diversity, and cost per unit of delivered traffic.

### B6 — Vascular resource allocation
Explore flow-sensitive allocation of bandwidth, buffers, and link width. Compare fixed provisioning, burst-aware allocation, and demand-adaptive allocation under mixed latency-sensitive and bulk traffic.

### B7 — Predictive neural control
Only after reliable traces exist, test local predictors for short-horizon traffic and congestion. Compare against simple moving averages and reactive control. Include prediction confidence and safe fallback when confidence is low.

## Evaluation protocol

- Same topology, offered workload, packet sizes, injection schedule, and simulator configuration for every policy.
- Multiple seeds for stochastic policies; publish seed list and confidence intervals.
- Include adversarial workloads: hotspot migration, incast, all-to-all, permutation, bursty arrivals, asymmetric flows, and link failures.
- Report route churn, control-message overhead, and fairness in addition to throughput and latency.
- Never compare an adaptive policy against a baseline with different offered load or buffer/VC resources.
- Treat simulation as simulation. FPGA and silicon claims require separate measured evidence.

## Research references

- Tero et al., *A mathematical model for adaptive transport network in path finding by true slime mold*, Journal of Theoretical Biology (2007), https://doi.org/10.1016/j.jtbi.2006.07.015
- Physarum-inspired multi-commodity flow dynamics, Theoretical Computer Science (2022), https://doi.org/10.1016/j.tcs.2022.02.001
- Fricker et al., *The Mycelium as a Network*, Microbiology Spectrum (2017), https://doi.org/10.1128/microbiolspec.funk-0033-2017
- *Exploring the dynamics of vascular adaptation* (2023), https://pmc.ncbi.nlm.nih.gov/articles/PMC10212557/
- *Bioinspired Principles for Large-Scale Networked Sensor Systems: An Overview* (2011), https://pmc.ncbi.nlm.nih.gov/articles/PMC3231311/
- Meisel et al., *A taxonomy of biologically inspired research in computer networking*, Computer Networks (2010), https://web.cs.ucla.edu/~lixia/papers/10CN-biosurvey.pdf

## Evidence classification

- **Established biology:** the cited literature describes adaptive transport, flow-dependent network changes, distributed stigmergic coordination, and vascular resource-allocation principles.
- **Implemented engineering hypothesis:** the current bounded pheromone policy translates a subset of ant-inspired mechanisms into a deterministic, testable software primitive.
- **Not established:** that the primitive improves NEXLINK throughput, latency, energy, resilience, or fairness; that it converges for arbitrary workloads; or that it is safe to integrate into the wormhole router.


## Current Physarum-inspired implementation

`sim/nexlink_sim/physarum.py` implements a fixed-topology, single-source/single-sink conductance adaptation experiment. It iteratively solves a quasi-static pressure field with source pressure 1 and sink pressure 0, computes edge flow (Q_e = D_e |p_u-p_v|), and updates effective conductance:

```
D_e(next) = clamp((1 - evaporation) * D_e
                  + reinforcement * |Q_e|^gamma), 0 < gamma < 1
```

The final pressure field is recomputed after the last conductance update so reported flows and conductances describe the same state. The original linear reinforcement rule caused runaway conductance growth and saturated the configured maximum; that failed experiment was retained as a model defect. The implementation now uses sublinear flow reinforcement (default gamma = 0.5), which produces finite equilibria in the tested direct-versus-detour case. This stabilizes that model but does not establish biological fidelity or global convergence. This is a Physarum-inspired numerical model, not a biological simulation or a complete network-fabric algorithm. It does not model simultaneous traffic commodities, packet queues, link provisioning, topology growth, or VC safety. The regression suite tests a direct route against a longer alternative, line-network stability, disconnected terminals, and invalid parameters. No performance benefit has yet been established.
