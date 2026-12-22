# Contributing to NEXLINK

NEXLINK is a SILICONA research programme for an open, interoperable compute interconnect. Contributions should improve correctness, reproducibility, interoperability, security, or practical implementability.

## Before contributing
1. Read the README and relevant architecture documents.
2. Search existing issues before opening duplicates.
3. For substantial design changes, open a design proposal first.
4. Label claims as established, proposed, hypothesis, analytical, simulated, synthesized, or measured.

## Engineering requirements
- Prefer small, reviewable changes with a clear rationale.
- Include tests for executable behavior.
- Include assumptions, units, topology, workload, and configuration for performance results.
- Never present simulation as hardware measurement.
- Never claim a test ran unless it actually ran; include command and result.
- Document protocol compatibility and versioning implications.
- Consider security, deadlock, starvation, fault handling, and resource exhaustion.
- Avoid undocumented dependencies and mandatory paid infrastructure.

## Design proposals
Include the problem, goals and non-goals, requirements, alternatives, proposed behavior, failure/security analysis, compatibility, verification, performance model, evidence, and open questions.

## Licensing
Check the applicable license and file notices before contributing. Do not submit material you do not have rights to contribute. Third-party specifications and source code must be independently licensed and attributed. Software licensing does not automatically determine licensing for future RTL, physical-design files, patents, trademarks, or commercial hardware IP.

## Conduct
Be respectful, evidence-driven, and constructive. Critique designs, not people. Harassment, intimidation, discrimination, and deliberate disruption are unacceptable.

## Resource discipline
The initial phase prioritizes local/offline simulation, static analysis, and reproducible tests. Hosted CI and paid services are not prerequisites.
