# NEXLINK Frontier Thesis: Beyond the State of the Art

**Status:** Strategic research proposal — not a product-performance claim  
**Owner:** SILICONA  
**Last reviewed:** 2026-12-22

## Executive position

NEXLINK is not a reaction to one company, one product, or one incumbent architecture. Its ambition is to move beyond the current state of the art in compute interconnect: to discover, design and deliver a fabric whose capabilities are not constrained by today's assumptions.

> **We study the best systems in the world, learn from their strengths, expose their limitations, challenge their assumptions, and build what comes next.**

The mission spans the complete system: computation-aware communication, endpoint architecture, switching, routing, collective operations, link technology, packaging, software, reliability, energy and economics. A new architecture may combine known techniques in a new way or establish an entirely different design point. Neither novelty nor ambition substitutes for proof.

## 1. The customer decision

A buyer does not choose an interconnect because its architecture is elegant. The buyer chooses a system because it improves an operational outcome while meeting integration, reliability, support, security, supply, and total-cost constraints.

The actual decision variables include:

- Delivered application throughput, not headline link bandwidth.
- Time-to-train, time-to-first-token, tokens per second, and inference cost for the target workload.
- Tail latency and performance under contention, failures, and mixed traffic.
- Cost per useful unit of work, including switches, optics, cables, power, cooling, and engineering.
- Compatibility with accelerators, hosts, runtimes, collectives, and existing infrastructure.
- Deployment complexity, manageability, serviceability, security, and operational maturity.
- Vendor choice, supply-chain flexibility, lifecycle support, and migration risk.

NEXLINK must win on a measured combination of these factors. "Open" alone is insufficient.

## 2. The state of the art: learn from everything, be bounded by nothing

### NVIDIA NVLink / NVSwitch

NVIDIA's advantage is not only the link. It is co-design across accelerators, switches, systems, software, collectives, libraries, and deployment experience. Its published Rubin-era materials describe up to 3.6 TB/s per GPU and 72-GPU all-to-all rack-scale systems. These are vendor specifications and product claims, not directly comparable NEXLINK measurements.

**Research response:** Understand the entire integrated system, including what makes it excellent. Treat its published results as a demanding baseline, then investigate architectural opportunities beyond its current design choices. It is a reference—not our mission definition.

### UALink

UALink is a serious open scale-up effort. Its public specification catalogue now includes 200G 1.0, Common 2.0 with in-network compute, separate data-link/physical-layer revisions, chiplet integration, and manageability.

**Research response:** Study its protocols, topology, management, chiplet and collective directions. Learn from the ecosystem and identify opportunities that extend beyond the current specification landscape. Respect specification access, licensing, patent and compliance terms.

### Ultra Ethernet

Ultra Ethernet has moved beyond a generic Ethernet alternative. Version 1.1 describes scale-up optimizations, in-network collectives, congestion signaling, and programmable congestion management.

**Research response:** Study its congestion, transport, scale-up and in-network compute approaches. Look for new combinations of scheduling, routing, communication/computation overlap, topology and physical-layer design that can advance the state of the art.

### CXL, PCIe, UCIe, InfiniBand, and proprietary fabrics

These technologies address different layers and use cases. They are not interchangeable. NEXLINK must explicitly state which layer it operates at and what semantics it provides. It should not blur package-level die-to-die, host I/O, memory expansion/coherency, accelerator scale-up, and cluster scale-out into one undifferentiated "interconnect."

## 3. Frontier research domains

These are research directions, not established advantages. We should explore them deeply and add new directions whenever evidence or first-principles reasoning reveals a better opportunity.

### A. Cross-fabric workload intelligence

A workload-aware control and optimization layer that understands communication graphs, topology, congestion, placement, and application phase changes across heterogeneous fabrics.

Potential value:
- Select accelerator placement and communication paths based on the actual workload.
- Identify when all-to-all, MoE, collectives, KV movement, or pipeline traffic creates bottlenecks.
- Compare feasible topology and routing choices before deployment.
- Explain why a job is slow and recommend actionable changes.
- Optimize application-level useful throughput rather than maximizing one link's utilization.

**Falsification:** If existing vendor tools and standard management planes already expose enough information and achieve equivalent outcomes at lower complexity, this is not a product advantage.

### B. Independent fabric observability and evidence

A vendor-neutral telemetry, diagnosis, and benchmarking framework that correlates application events with endpoint queues, switch queues, link health, congestion, retries, path changes, and power.

Potential value:
- Reproducible apples-to-apples comparison across heterogeneous systems.
- Bottleneck attribution rather than generic utilization dashboards.
- Failure and degradation diagnosis.
- Evidence for procurement, capacity planning, and vendor accountability.

**Falsification:** If telemetry access is unavailable, inconsistent, or too coarse across target systems, the cross-vendor promise may not be achievable. Start with simulated and openly instrumentable environments; never imply hardware integrations that do not exist.

### C. Portable collective and data-movement runtime

A software layer that selects or composes supported communication mechanisms for all-reduce, reduce-scatter, all-gather, all-to-all, multicast, and sparse expert routing.

Potential value:
- Portability across accelerator vendors and transport implementations.
- Workload-specific algorithm selection.
- Hierarchical collectives across package, server, rack, and cluster boundaries.
- Better fallback and graceful degradation.

**Falsification:** If framework integration overhead, vendor-specific APIs, or data-copy costs erase the gains, narrow the scope or stop.

### D. Reference architecture and conformance laboratory

An open, reproducible simulator, protocol test suite, traffic generator, topology model, and eventually FPGA reference endpoint/switch.

Potential value:
- Lower experimentation cost for accelerator startups and research labs.
- Earlier identification of protocol, routing, and congestion failures.
- A neutral place to compare design alternatives.
- A credible path to paid engineering, integration, validation, and IP.

**Falsification:** If the models cannot predict measured hardware behavior within declared tolerances, the lab is not yet a decision tool.

### E. New protocol or silicon — only after a demonstrated gap

NEXLINK may ultimately define a new transaction, transport, link, switch, or PHY component. But it should do so only where existing standards cannot satisfy a measurable requirement or where an original implementation produces a defensible advantage.

Potential research areas include heterogeneous memory semantics, low-overhead collective primitives, fault-contained composability, chiplet-to-fabric bridges, optical/electrical hybrid paths, and workload-specific switching.

**Falsification:** If the new protocol adds endpoint complexity, power, cost, ecosystem fragmentation, or compliance burden without measurable application benefit, do not build it.

## 4. A first instrument for the larger mission

### NEXLINK Fabric Intelligence (working name)

A software-first, open reference platform with four initial capabilities:

1. **Topology and workload digital twin** — import or define endpoints, links, switches, capacities, latencies, routing constraints, and communication graphs.
2. **Workload replay and analysis** — reproduce collective, MoE, all-to-all, KV-cache, pipeline, and mixed traffic patterns.
3. **Bottleneck and design-space analysis** — identify cut bottlenecks, hotspots, oversubscription, unfairness, tail-latency drivers, and candidate remedies.
4. **Evidence-grade reports** — immutable experiment configuration, source revision, seed, raw results, model limitations, and reproducible comparisons.

The first version should work entirely offline with synthetic topologies and workloads. Later adapters can integrate open simulators and real telemetry sources where licenses and APIs permit.

This is a proposed product direction. No production Fabric Intelligence product or hardware integration currently exists.

## 5. What must be better — measurable acceptance criteria

Do not select arbitrary headline percentages before baselines exist. Establish baselines, then set targets with users.

| Dimension | Required evidence |
|---|---|
| Application performance | End-to-end workload improvement on identical hardware and software |
| Cost efficiency | Cost per completed training/inference workload, including network and power |
| Tail latency | p50/p95/p99 under representative mixed traffic |
| Fairness | Per-endpoint goodput and a declared fairness metric |
| Resilience | Recovery and performance during link/switch failure and degraded topology |
| Portability | Same workload interface across at least two genuinely distinct transport implementations |
| Operational value | Faster root-cause diagnosis and reduced engineering/deployment effort |
| Model credibility | Prediction error against independently measured hardware, with confidence intervals |

Every comparison must disclose topology, endpoint count, link rate and encoding, oversubscription, message sizes, software versions, routing, buffering, warm-up, repetitions, power measurement boundary, and whether a result is simulated, synthesized, vendor-reported, or physically measured.

## 6. Engineering principles we will never compromise

- Do not define NEXLINK as a copy, reaction, or single-competitor replacement project.
- Do not claim open standards are automatically free of patent, licensing, or compliance obligations.
- Do not invent bandwidth, latency, power, cost, or interoperability numbers.
- Do not build a custom PHY before defining reach, channel, package, lane, power, and manufacturing requirements.
- Do not treat a simulator's idealized link rate as delivered application bandwidth.
- Do not add in-network compute until operation semantics, precision, ordering, security, and failure behavior are explicit.
- Do not build an entirely new software ecosystem if adapters to existing frameworks can achieve adoption faster.
- Do not confuse a large feature list with a customer reason to buy.

## 7. First customer hypotheses

Validate these with interviews and real workloads; do not assume demand.

1. Accelerator startups needing a credible fabric architecture and validation environment before committing to silicon.
2. Cloud and HPC operators running heterogeneous fleets who need independent performance diagnosis and workload placement.
3. Research institutions evaluating topology, collective algorithms, photonic/electrical links, or chiplet fabrics.
4. System integrators needing reproducible validation across multiple accelerator and network suppliers.
5. Semiconductor companies seeking simulation, architecture exploration, or custom fabric IP engineering.

For each segment, identify the buyer, budget owner, current workaround, cost of the problem, required integrations, procurement constraints, and a paid pilot that can be delivered without NEXLINK silicon.

## 8. Ninety-day evidence plan

### Stage 1 — Competitive and requirements reset
- Build a dated standards and product matrix for NVLink, UALink, Ultra Ethernet, CXL, PCIe, UCIe, and relevant optical fabrics.
- Separate package, board, scale-up, and scale-out use cases.
- Interview prospective users and collect representative workload traces where permission allows.
- Create a requirements traceability matrix linked to benchmark tests.

### Stage 2 — Credible workload lab
- Add fat-tree/Clos and dragonfly models, realistic link/endpoint constraints, and explicit oversubscription.
- Add all-reduce, reduce-scatter, all-gather, MoE dispatch/combine, KV-cache movement, and mixed-workload traces.
- Add route, queue, congestion, fairness, failure, and power-estimation models with assumptions exposed.
- Validate simple cases analytically and cross-check selected scenarios against an independent simulator where license-compatible.

### Stage 3 — Demonstrate one wedge
Select one workload and one buyer problem. Compare at least two credible baselines and one NEXLINK intervention under identical assumptions. Publish a reproducible report including negative results.

### Stage 4 — Decide whether hardware is justified
Only proceed to RTL/FPGA or custom silicon if the results expose a specific missing capability that cannot be delivered adequately through existing standards and software.

## 9. Falsification, adaptation and ambition

**Kill or redesign a feature** if it cannot beat a simpler baseline, cannot be integrated, or introduces more operational complexity than it removes.

**Adapt the route, not the ambition.** If an approach fails, preserve what was learned, identify the violated assumption and pursue a stronger architecture. Software, services, protocol IP and silicon are possible delivery paths—not limits on the mission.

**Scale the fabric/IP effort** if multiple independent users validate the same missing capability and NEXLINK demonstrates a repeatable advantage with a credible implementation path.

**Invest in silicon** only after a bounded design has passed formal/RTL verification, synthesis and physical feasibility analysis, and a partner/customer validation gate.

## 10. The NEXLINK promise

The honest answer today is:

"NEXLINK is a SILICONA research and engineering programme building beyond the current state of the art in compute interconnect. We are exploring the full stack—from computation-aware architecture and switching to physical links, software and silicon—with a commitment to measurable, reproducible engineering. Our ambition is to create what comes next, not merely reproduce what exists."

The future answer must be earned with measured results.

## Sources to maintain

- NVIDIA NVLink: https://www.nvidia.com/en-us/data-center/nvlink/
- UALink specifications: https://ualinkconsortium.org/specification/
- Ultra Ethernet Consortium specifications and releases: https://ultraethernet.org/
- CXL Consortium: https://computeexpresslink.org/
- UCIe Consortium: https://www.uciexpress.org/
- PCI-SIG: https://pcisig.com/
- InfiniBand Trade Association: https://www.infinibandta.org/

Record source revision, publication date, access date, and the exact proposition supported in future updates. This document is not a freedom-to-operate analysis or legal opinion.
