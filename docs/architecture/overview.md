# NEXLINK Architecture Overview

**Status:** Initial proposal — not a frozen specification  
**Version:** 0.1 research baseline  
**Product owner:** SILICONA

## 1. Purpose

NEXLINK investigates an open fabric for high-performance communication among heterogeneous endpoints: CPUs, GPUs, AI accelerators, memory devices, chiplets, and fabric-attached devices. The architecture must progress from a software simulator to FPGA prototypes and, if justified, custom silicon.

## 2. Design goals

1. Separate transaction semantics from physical signaling.
2. Support heterogeneous endpoint capabilities.
3. Make ordering, completion, errors, and memory visibility explicit.
4. Provide isolation and resource partitioning.
5. Support multiple topologies and routing strategies.
6. Enable reproducible AI/HPC workload evaluation.
7. Permit electrical and optical link implementations without redefining upper layers.

## 3. Initial non-goals

- Claiming parity with any commercial interconnect.
- Defining a complete cache-coherent memory system before use cases are established.
- Requiring custom silicon to begin.
- Mandating a particular accelerator vendor.
- Assuming one topology is optimal for every workload.
- Designing a PHY before channel, package, power, and reach constraints are understood.

## 4. Proposed layers

### L5 — Programming and runtime
Device/fabric discovery, resource allocation, endpoint capabilities, queues, completions, collective APIs, and runtime adapters.

### L4 — Transactions and fabric services
Message, read, write, atomic, notification, ordering, memory registration, permissions, multicast, collectives, and optional in-network operations.

An acknowledgement must state whether it means link receipt, switch acceptance, endpoint receipt, or operation completion. These are distinct events.

### L3 — Transport and routing
Packetization, reassembly, path selection, route updates, virtual channels or another deadlock-avoidance mechanism, flow control, congestion response, retries, and duplicate suppression.

Routing and flow control must be co-designed. Adaptive routing must not introduce unproven deadlock or livelock behavior.

### L2 — Link adaptation
Framing, lane striping, link initialization/training, lane health, degradation, link-level error detection/recovery, and capability negotiation.

### L1 — Physical layer
Candidate implementations include short-reach electrical, board-level electrical, advanced-package die-to-die, and optical links. No PHY is selected yet. Each requires channel, power, packaging, reach, cost, and manufacturability analysis.

## 5. Endpoint model

An endpoint capability record should describe stable identity, endpoint type/revision, protocol version, supported transactions, address-space capabilities, maximum transfer sizes, queue limits, link capabilities, security/isolation features, and telemetry/error capabilities.

Privileged operations require an explicit identity and authorization model; discovery alone is not authentication.

## 6. Switch model

Candidate switch functions: port discovery/state, forwarding, virtual-channel buffering, congestion telemetry, multicast replication, optional reduction/aggregation engines, fault isolation, and rerouting.

In-network computation is optional. It must not silently alter ordering, precision, operation semantics, or error behavior.

## 7. Topology strategy

The simulator should support ring, mesh, torus, tree, fat-tree, Clos, dragonfly, and direct-connect topologies. Evaluate endpoint count, path length, bisection bandwidth, oversubscription, switch radix, link failures, and workload communication graphs.

## 8. Critical questions

1. Is NEXLINK primarily a packet fabric, memory fabric, or layered combination?
2. Which ordering guarantees are necessary, and at what scope?
3. What are the minimum transaction primitives?
4. How will deadlock freedom be argued and verified?
5. How should congestion be signaled and controlled?
6. What failure model is supported?
7. How are tenants and devices isolated?
8. Which functions belong in switches versus endpoints?
9. What is the first practical physical-link target?
10. Which software interfaces enable adoption without requiring a new application ecosystem?

## 9. Evidence policy

Classify claims as **Established**, **Proposed**, **Hypothesis**, **Analytical**, **Simulated**, **Synthesized**, or **Measured**. A simulated result must never be described as measured hardware performance.
