# Evidence and Claim Policy

NEXLINK's credibility depends on making the status of every technical claim unambiguous.

## Evidence labels

| Label | Meaning |
|---|---|
| Established | Supported by an authoritative standard, peer-reviewed publication, or verified implementation |
| Proposed | A design choice under consideration |
| Hypothesis | A testable claim not yet demonstrated |
| Analytical | Derived using an explicit mathematical model |
| Simulated | Produced by a named simulation with reproducible configuration and inputs |
| Synthesized | Produced by synthesis/implementation tools for identified constraints and libraries |
| Measured | Obtained from identified physical hardware using a documented method |
| Independently reproduced | Repeated independently using disclosed materials |

## Mandatory reporting

Every quantitative claim must include value/unit, scope (lane/link/endpoint/switch/aggregate), workload and message-size distribution, topology/configuration, method, tool version and source revision, limitations, and uncertainty.

## Prohibited shortcuts

Do not present peak signaling rate as application goodput; compare aggregate fabric bandwidth with per-device bandwidth; equate simulation with physical measurement; omit encoding/protocol overhead or topology assumptions; describe an unverified design as working hardware; claim novelty without prior-art review; or claim security/deadlock freedom without a defined model and evidence.

When evidence is incomplete, state what is known, what remains unknown, and the experiment needed to resolve it.
