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
NEXLINK is under the [Apache License 2.0](LICENSE). By sending a contribution you agree that it is under the same licence (section 5 of the licence), and you confirm that you have the right to give it. Name the source and the licence of anything you did not write yourself. Names and logos are covered by [TRADEMARKS.md](TRADEMARKS.md).

## Changing the hardware
Run `hardware/check.sh quick` before you send a change, and `hardware/check.sh full` for a change in `hardware/rtl` or `hardware/formal`. A change that weakens a check needs a reason in the pull request.

## Conduct
Be respectful, evidence-driven, and constructive. Critique designs, not people. Harassment, intimidation, discrimination, and deliberate disruption are unacceptable.

## Resource discipline
The initial phase prioritizes local/offline simulation, static analysis, and reproducible tests. Everything runs on one computer with free tools.
