# NEXLINK Engineering Roadmap

This roadmap is evidence-gated. A phase advances when its exit criteria are met, not merely when documents are written.

## Phase 0 — Research foundation
**Status:** In progress
- [x] Establish project identity and scope
- [x] Document initial layered architecture
- [x] Record protocol requirements
- [x] Define benchmark methodology
- [x] Establish evidence and contribution standards
- [ ] Complete versioned prior-art survey
- [ ] Create requirements traceability matrix

**Exit:** reviewed scope, measurable requirements, explicit non-goals.

## Phase 0.5 — Frontier mapping and real-world validation
**Status:** In progress
- [ ] Maintain a dated state-of-the-art map of NVLink/NVSwitch, UALink, Ultra Ethernet, CXL, PCIe, UCIe, optical interconnects, research prototypes and emerging architectures by layer and use case.
- [ ] Interview prospective users in accelerator design, cloud/HPC operations, research, and system integration.
- [ ] Identify one costly, repeated workload or operational problem with a budget owner.
- [ ] Define a software-first pilot that can deliver value without NEXLINK silicon.
- [ ] Establish measurable acceptance criteria and explicit kill/pivot thresholds.
- [ ] Record standards licensing, patent, compliance, and access constraints before implementation.

**Exit:** a technically grounded frontier map, measurable system requirements, representative workloads, and reproducible experiments that identify opportunities to advance beyond current approaches.

## Phase 1 — Workload and topology model
- Define endpoint and workload models.
- Implement deterministic topology representations.
- Model link latency, bandwidth, buffering, and flow control.
- Validate small cases analytically.
- Produce reproducible baseline reports.

**Exit:** simulator outputs match analytical expectations for controlled cases.

## Phase 2 — Protocol architecture
- Select transaction model and minimum primitives.
- Specify packet/message framing.
- Define ordering, completion, and error semantics.
- Design discovery and capability negotiation.
- Complete threat model and deadlock analysis.

**Exit:** reviewable protocol draft with state machines and conformance vectors.

## Phase 3 — Executable simulator
- Implement discrete-event packet/flit simulation.
- Add routing and congestion-control experiments.
- Add AI/HPC traffic workloads.
- Publish raw data and confidence intervals.
- Compare candidate topologies fairly.

**Exit:** independent reproduction of benchmark results.

## Phase 4 — RTL reference implementation
- Define endpoint and switch microarchitecture.
- Implement selected blocks in synthesizable RTL.
- Add assertions and directed/randomized tests.
- Run lint, formal checks where available, and synthesis estimates.
- Document timing, area, and power assumptions.

**Exit:** verified RTL for a bounded prototype configuration.

## Phase 5 — FPGA demonstrator
- Select suitable evaluation hardware and available PHY.
- Implement endpoint-to-endpoint transfer.
- Measure throughput, latency, CPU overhead, and reliability.
- Publish hardware configuration and raw results.

**Exit:** independently repeatable physical measurements.

## Phase 6 — Silicon and ecosystem
- Evaluate package and PHY partners.
- Establish compliance and interoperability strategy.
- Develop SDK/runtime integrations.
- Evaluate commercial IP and silicon roadmap.
- Build a contributor and partner ecosystem.

**Exit:** justified product requirements and a funded, manufacturable development plan.

## Frontier gate

Do not copy an incumbent or accept its architecture as the ceiling. Explore the full design space—from radically different topologies and switching mechanisms to new endpoint semantics, collective execution, physical links, packaging and software/hardware co-design. Use existing products and standards as baselines and sources of insight. Advance each concept through analytical, simulated, verified and physical evidence. The mission is to go beyond the state of the art; the engineering process determines which ideas survive.

## Resource discipline

Initial work must be possible locally/offline. No paid cloud service or mandatory hosted CI is required. Hardware purchases and external services require a separate cost-benefit decision.
