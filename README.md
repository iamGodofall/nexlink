# NEXLINK

**An open compute-interconnect research programme by SILICONA.**

NEXLINK investigates an interoperable, high-performance fabric for communication among heterogeneous processors, AI accelerators, memory devices, chiplets, and compute systems.

The objective is not to reproduce a single vendor's implementation. It is to research, specify, prototype, and rigorously evaluate an open architecture for scale-up computing.

> **Research principle:** measure the system, not the marketing claim. Every performance statement must identify its workload, topology, configuration, measurement method, and evidence.

## Status

- **Phase:** Architecture research and specification
- **Implementation:** Topology/load model, packet store-and-forward simulator, unbounded flit-pipeline model, channel-dependency analysis, and finite-input-buffer credit-backpressure model (early research models)
- **Hardware:** No NEXLINK silicon or validated physical link exists yet
- **Benchmarks:** No NEXLINK performance claims have been established

NEXLINK is an ambitious research programme. The repository distinguishes proposals, hypotheses, simulations, synthesized results, and measured hardware results.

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
- `docs/research/` — hypotheses, prior art, and evidence policy
- `docs/benchmarks/` — workload definitions and measurement methodology
- `docs/roadmap/` — staged engineering plan
- `sim/` — topology, traffic, packet/flit/buffered simulation, channel-dependency analysis, and experiment CLI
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
