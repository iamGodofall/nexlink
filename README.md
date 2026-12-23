# NEXLINK

**An open compute-interconnect research programme by SILICONA.**

NEXLINK investigates how heterogeneous compute fabrics can become more measurable, portable, efficient, and adaptable. The programme spans workload-aware fabric intelligence, reproducible architecture exploration, interoperability research, and—where evidence justifies it—new protocol, switch, link, and silicon technology.

NEXLINK is not defined by chasing or replacing a particular company or product. It is defined by pushing beyond the current state of the art and creating a better compute-fabric paradigm. Existing technologies are reference points and sources of lessons—not the boundaries of our ambition.

> **Research principle:** measure the system, not the marketing claim. Every performance statement must identify its workload, topology, configuration, measurement method, and evidence.

## Status

- **Phase:** Architecture research and specification
- **Implementation:** Topology/load model, packet/flit simulators, finite-buffer credit model, integrated VC wormhole router, and packet-level router-wide shared-buffer mode (early research models)
- **Hardware:** No NEXLINK silicon or validated physical link exists yet
- **Benchmarks:** One controlled router-wide cross-port borrowing result is documented; no hardware or general product-performance claims have been established

NEXLINK is an ambitious research programme. The repository distinguishes proposals, hypotheses, simulations, synthesized results, and measured hardware results.

## Mission

**Go beyond everyone. Build what comes next.** NEXLINK exists to advance compute interconnect beyond today's architectural, physical, software and operational limits. We will study the best existing systems, challenge their assumptions, explore radically different approaches, and build a new standard of capability. The ambition is not to follow or chase an incumbent. It is to expand what is possible. Every claimed advance must still be demonstrated. See [the research and frontier thesis](docs/strategy/competitive-thesis.md).

## Why NEXLINK should exist

NEXLINK's research spans new fabric architectures, workload intelligence, routing and switching, collective computation, heterogeneous integration, physical links, system software and custom silicon. Simulation and reference tooling are instruments for discovering and validating the next architecture—not limits on the ultimate product.

NEXLINK will pursue advances in end-to-end application performance, cost per useful work, tail latency, resilience, scalability, programmability, energy efficiency, manufacturing feasibility and operational simplicity. We will measure against the strongest available baselines while refusing to let today's products define tomorrow's ceiling.

## Research scope

- Endpoint architecture and device discovery
- Packet and transaction formats
- Addressing, ordering, flow control, and reliability
- Topology, routing, switching, and congestion management
- Collectives and optional in-network operations
- Memory and synchronization semantics
- Electrical, optical, and chiplet physical-link options
- Software APIs, runtimes, simulation, and verification
- Reproducible benchmarks and power/performance analysis

## Proposed layered architecture

1. **Programming and runtime interface** — APIs and adapters for applications and accelerator software.
2. **Transaction and fabric services** — messages, memory operations, ordering, synchronization, and collectives.
3. **Transport and routing** — packetization, virtual channels, routing, flow control, and error handling.
4. **Link adaptation** — link training, lane management, framing, and link-level reliability.
5. **Physical layer** — replaceable electrical, optical, or package-level implementations.

These boundaries are research proposals, not a frozen specification. See [the architecture overview](docs/architecture/overview.md).

## Repository map

- `docs/architecture/` — system architecture and design boundaries
- `docs/protocol/` — protocol requirements and terminology
- `docs/research/` — hypotheses, prior art, evidence policy, biological design principles, and positive geometry
- `docs/benchmarks/` — workload definitions and measurement methodology
- `docs/roadmap/` — staged engineering plan
- `docs/strategy/` — customer value, competitive positioning, and falsification criteria
- `sim/` — topology, traffic, packet/flit/buffered/VC-router simulation, adaptive routing primitives, channel-dependency analysis, and experiment CLI
- `tests/` — deterministic model tests
- `CONTRIBUTING.md` — contribution process

## Design principles

- **Interoperability:** avoid unnecessary vendor lock-in.
- **Layering:** keep protocol semantics independent from a particular PHY.
- **Verifiability:** make correctness properties explicit and testable.
- **Reproducibility:** publish configurations, seeds, scripts, and raw results.
- **Honest performance:** compare documented baselines under equivalent conditions.
- **Security:** define trust boundaries, isolation, authentication, and failure behavior.
- **Practicality:** account for pin count, packaging, power, thermals, manufacturing, and software adoption.

## What NEXLINK does not claim

NEXLINK does not currently claim NVLink-equivalent bandwidth, latency, power efficiency, interoperability, or hardware capability. Those are research targets, not present facts.

## Getting involved

Read [CONTRIBUTING.md](CONTRIBUTING.md), then review the [roadmap](docs/roadmap/README.md) and open research questions.

## Product identity

NEXLINK is a SILICONA product initiative. The project aims to develop an open foundational architecture and ecosystem while allowing SILICONA to pursue compatible commercial implementations, integration, support, and silicon products under clearly documented terms.

## Licensing

The repository's software and documentation license must be read together with each file's notice. Hardware RTL, physical-design files, patents, trademarks, and separately distributed IP may require distinct explicit licensing decisions. Do not assume that a software license automatically covers all future hardware assets.
