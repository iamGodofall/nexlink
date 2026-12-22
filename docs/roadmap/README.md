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

## Resource discipline

Initial work must be possible locally/offline. No paid cloud service or mandatory hosted CI is required. Hardware purchases and external services require a separate cost-benefit decision.
