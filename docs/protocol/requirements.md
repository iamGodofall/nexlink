# Protocol Requirements and Terminology

**Status:** Requirements draft. No wire format or field encoding has been standardized.

## Functional requirements to resolve
- Endpoint discovery and capability negotiation
- Transaction identifiers and completion reporting
- Message transfer, segmentation, and reassembly
- Remote read/write semantics, if supported
- Atomic operation semantics, if supported
- Ordering domains and memory visibility
- Flow control and buffer management
- Congestion signaling and fairness
- Error detection, recovery, and failure reporting
- Multicast and collective operations
- Isolation, authorization, and resource accounting
- Version negotiation and forward compatibility

## Semantic distinctions
- **Link delivery:** a frame reached the next directly connected component.
- **Fabric acceptance:** the fabric accepted responsibility for a transaction.
- **Endpoint receipt:** the destination endpoint received the transaction.
- **Operation completion:** the requested operation completed according to its defined semantics.
- **Visibility:** the result is observable under the applicable memory-ordering rules.

These events must not be conflated into one ambiguous acknowledgement.

## Packet design constraints

Any packet format must account for header overhead, payload efficiency, MTU and segmentation, alignment/DMA behavior, error-detection coverage, routing/traffic-class fields, transaction identity, replay protection, extensibility, and hardware parsing cost.

Do not choose field widths until endpoint scale, outstanding transaction count, packet size, and routing requirements are quantitatively modelled.

## Flow control and deadlock

Document buffer ownership, credits or rate controls, virtual-channel dependencies, and progress guarantees. A deadlock-freedom claim requires a dependency analysis or formal argument for the specified routing and resource-allocation rules. Simulation alone cannot prove the general property.

## Security threat model

Consider compromised endpoints, unauthorized memory access, spoofed identity, replay, malformed packets, parser vulnerabilities, denial of service, buffer exhaustion, cross-tenant leakage, compromised switches, and debug/management interfaces.

Evaluate security mechanisms for latency, throughput, key management, hardware cost, and failure behavior.

## Terminology
- **Endpoint:** device or logical function attached to the fabric.
- **Port:** physical or logical attachment point.
- **Link:** direct connection between two ports.
- **Switch:** component forwarding traffic among ports.
- **Transaction:** semantically defined operation initiated by an endpoint.
- **Packet:** transport unit carrying transaction information.
- **Flit:** flow-control unit, if the design uses flit-based transfer.
- **Virtual channel:** logically independent flow-control resource sharing a physical link.
- **Collective:** operation involving a defined group of endpoints.

## Exit criteria for a protocol draft

A draft is not ready for implementation until it includes normative state machines, complete field definitions, ordering/completion rules, error/timeout behavior, flow-control rules and deadlock analysis, security/isolation requirements, compatibility/versioning rules, and executable reference tests or conformance vectors.
