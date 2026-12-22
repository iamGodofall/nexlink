# Prior Art and Open Research Questions

**Status:** Initial research map, not a complete standards survey or freedom-to-operate opinion.

## Technologies to investigate

### NVIDIA NVLink and NVSwitch
Study scale-up bandwidth, GPU connectivity, switching, topology, collective communication, system integration, and distinctions between per-link, per-GPU, and aggregate system bandwidth.

### AMD Infinity Fabric
Study die-to-die and package-level communication, multi-die integration, and accelerator topologies.

### Compute Express Link (CXL)
Study cache/memory semantics, device discovery, memory pooling, switching, coherency domains, and composability. CXL is not automatically a substitute for a tightly coupled GPU scale-up fabric.

### Universal Chiplet Interconnect Express (UCIe)
Study package-level die-to-die interoperability, PHY options, protocol mapping, management, and compliance. A package interconnect alone does not define a rack-scale fabric.

### PCI Express
Study enumeration, transaction layers, switch behavior, DMA, ordering, and ecosystem maturity.

### Ethernet and InfiniBand
Study packet switching, congestion control, RDMA, collective acceleration, routing, loss behavior, and large-scale deployment.

### Optical interconnects
Study optical engines, transceivers, co-packaged optics, laser/thermal constraints, reach, energy, serviceability, and manufacturing yield.

## Strategic implication

The market is converging on multiple approaches to accelerator scale-up. NEXLINK must not position itself as uniquely open, uniquely capable of in-network collectives, or uniquely able to signal congestion without evidence. Investigate cross-fabric workload intelligence, independent observability, portable runtime/collective selection, and reproducible validation as possible differentiated layers. A new protocol or silicon block requires a demonstrated gap and customer evidence.

## Testable hypotheses
- Workload-aware routing may improve effective throughput for skewed AI communication.
- Topology selection informed by communication graphs may reduce congestion for selected workloads.
- Optional in-network aggregation may reduce endpoint traffic for suitable collectives.
- A modular link-adaptation layer may permit multiple physical technologies.
- Explicit congestion telemetry may improve tail latency under mixed workloads.
- Hardware/software co-design may reduce overhead for selected accelerator patterns.

## Potential invalidators
- Endpoint complexity may outweigh fabric benefits.
- Bandwidth density may be limited by package, board, or power constraints.
- Switching may require excessive buffering, power, or latency.
- Existing software stacks may be difficult to integrate.
- Suitable PHYs may be unavailable or commercially impractical.
- Isolation and fault containment may be too costly.
- The architecture may not outperform simpler use of existing standards.

For each proposed advantage, define the baseline, workload, metric, model/test, assumptions, and falsifying result.

## Primary references
- NVIDIA: https://www.nvidia.com/en-us/data-center/nvlink/
- UALink specifications: https://ualinkconsortium.org/specification/
- Ultra Ethernet releases: https://ultraethernet.org/
- UCIe Consortium: https://www.uciexpress.org/
- Compute Express Link Consortium: https://computeexpresslink.org/
- PCI-SIG: https://pcisig.com/
- Ethernet Alliance: https://ethernetalliance.org/
- InfiniBand Trade Association: https://www.infinibandta.org/
- AMD Infinity Architecture: https://www.amd.com/en/technologies/infinity-architecture.html

When adding detailed comparisons, record document title, revision, publication date, access date, and exact claims supported.
