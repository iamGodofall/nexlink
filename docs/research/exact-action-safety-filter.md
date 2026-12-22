# Exact stochastic action safety filter

## Purpose

The simulator now includes a small, exact-rational one-step safety filter in
`nexlink_sim/safety_filter.py`. It takes a proposed finite action
distribution, an allowed action set, and an explicitly selected legal fallback.

For proposed probabilities p(a) and legal action set A, it computes:

```
Z = sum(p(a) for a in A)
p_safe(a) = p(a) / Z, if a is in A and Z > 0
            0,        if a is not in A and Z > 0
```

If Z is zero, the configured fallback receives probability one. All arithmetic
uses `fractions.Fraction`, so forbidden actions receive exactly zero
probability and the legal distribution sums exactly to one.

## What this establishes

- A forbidden action cannot be emitted by this filter if the supplied
  admissible-action set is correct.
- Legal proposed probability ratios are preserved under conditioning.
- If no proposed probability mass is legal, behavior is deterministic and
  explicit rather than silently returning an invalid distribution.
- Inputs with missing actions, negative probabilities, non-normalized mass,
  invalid legal sets, or an illegal fallback are rejected.

## What this does not establish

This is a **one-step action shield**, not a system safety proof. It does not
establish that the admissible-action set is correct, that the fallback is
available in the physical system, or that a sequence of individually legal
actions preserves a temporal invariant. It does not prove deadlock freedom,
starvation freedom, bounded latency, packet ordering, resource ownership, or
recovery from faults.

A fabric-level safety case still needs a state model, invariant definition,
transition-system analysis, reachable-state exploration, and a verified
mapping from abstract actions to implementation behavior. For wormhole routing,
VC allocation and channel-dependency constraints must be analyzed separately.

## Next research steps

1. Define a finite router/resource state with explicit buffer, VC, credit and
   packet-ownership semantics.
2. Define legal transitions from the protocol state machine—not from learned
   preferences.
3. Derive an invariant-preserving action set and prove closure under every
   modeled transition.
4. Model escape/recovery actions and prove their availability under resource
   exhaustion.
5. Only then allow an adaptive or stochastic policy to rank actions inside
   the certified legal set.
6. Differentially test the shield and state machine against the integrated
   VC-router simulator.

The governing architecture is: **formal constraints determine what is legal;
adaptation chooses among legal actions; observation and verification determine
whether the model matches the implementation.**
