# Spacetime emergence, positive geometry and Markov kernels

**Status:** interdisciplinary research note; mathematical results and ontological hypotheses are kept separate.

## 1. The physics claim

"Spacetime is doomed" is a research slogan for the possibility that spacetime is not a fundamental ingredient of the ultimate description of nature. It is motivated by tensions between quantum theory and gravity, limitations on operationally probing arbitrarily short distances, and concrete research programmes in which familiar spacetime concepts emerge from more primitive structures.

Nima Arkani-Hamed's 2017 lecture describes spacetime and quantum mechanics as potentially approximate principles that may emerge together from deeper structures. This is not a claim that spacetime is experimentally disproved, nor that one unique replacement theory has been established.

Reference: Nima Arkani-Hamed, *The Doom of Spacetime*, Philosophical Society of Washington (2017), https://pswscience.org/meeting/the-doom-of-spacetime/

## 2. What positive geometry actually contributes

The amplituhedron is a positive geometry obtained from a positive Grassmannian construction. In the planar limit of N=4 supersymmetric Yang-Mills theory, its canonical form encodes scattering-amplitude integrands. The foundational paper explicitly presents locality and unitarity as consequences emerging from a different geometric starting point.

This is not generally equivalent to saying that a multidimensional shape's ordinary Euclidean volume directly equals every particle-collision probability. The relevant object is a canonical differential form, together with its integration and physical kinematic interpretation. The scope of the original construction is specific; generalisation to other theories is an active research question.

References:
- Arkani-Hamed and Trnka, *The Amplituhedron* (2014), https://doi.org/10.1007/JHEP10(2014)030
- Arkani-Hamed, Bai and Lam, *Positive Geometries and Canonical Forms* (2017), https://doi.org/10.1007/JHEP11(2017)039

## 3. Hoffman's conscious-agent proposal

Hoffman, Prakash and Prentner's 2023 paper *Fusions of Consciousness* proposes a mathematical model in which conscious agents are described using Markovian dynamics. It proposes that spacetime and scattering processes are projections or data structures coding those dynamics. The paper introduces an n-agent Markov polytope with dimension n(n-1) and n^n deterministic vertices, and an (n-1)-dimensional fusion simplex.

These are mathematical constructions within the authors' model. Their existence does not establish the ontological premise that the underlying entities are conscious, nor does it establish that the model reproduces the full Standard Model, general relativity or all observed scattering data. The paper itself frames the connection between decorated permutations, agent dynamics and physical scattering as a proposal/conjectural programme.

Reference: Hoffman, Prakash and Prentner, *Fusions of Consciousness*, Entropy 25(1), 129 (2023), https://doi.org/10.3390/e25010129

## 4. A precise distinction: stochastic dynamics are not consciousness

A finite Markov kernel is an ordinary stochastic transition rule:
`K(j|i) >= 0`, with `sum_j K(j|i) = 1` for each state `i`.

For n states, each row lies in an (n-1)-simplex. The full space of row-stochastic n-by-n matrices is a product of n simplices, of dimension n(n-1). Its vertices are deterministic transition functions, of which there are n^n.

This gives a clean mathematical bridge to finite-state controllers and distributed systems. It does not make a router, Markov chain or AI model conscious.

## 5. NEXLINK implementation

`sim/nexlink_sim/markov_kernel.py` implements exact finite Markov kernels using `fractions.Fraction`:
- exact row-stochastic validation;
- exact one-step distribution propagation;
- enumeration of deterministic kernels (the vertices of the finite Markov-kernel polytope).

Tests are in `tests/test_markov_kernel.py`.

This is a reusable mathematical primitive, not yet an adaptive routing policy or a claim of new physics. The useful engineering question is whether a finite-state local controller can be designed as a constrained stochastic kernel, with its admissible policy space represented exactly and its safety properties verified independently.

## 6. Research questions

1. Can the Markov-kernel polytope be restricted by network safety invariants without losing useful policies?
2. Can local transition kernels adapt from congestion observations while preserving deterministic escape-routing guarantees?
3. Can positive-geometry boundary structure represent active capacity and resource constraints in the policy space?
4. Can we derive a compact policy representation whose dimension or structure is better than enumerating deterministic policies?
5. Does any geometry-aware policy search outperform ordinary constrained optimisation on reproducible workloads?

A positive result requires comparisons against conventional finite-state control, linear programming, and established routing baselines. A negative result is useful if it shows that the geometric representation adds no computational or explanatory value.

## 7. Evidence discipline

- **Established mathematics:** finite Markov kernels, row-stochastic matrices, their product-of-simplices geometry and deterministic vertices.
- **Established within specific physics settings:** amplituhedron canonical forms encode scattering-amplitude information in the theories and kinematic regimes for which the construction is defined.
- **Open physics direction:** whether and how spacetime and quantum mechanics emerge from deeper structures.
- **Hoffman's proposal:** conscious realism and the identification of fundamental reality with interacting conscious agents.
- **Not established:** that positive geometry proves conscious realism, that Markov dynamics imply consciousness, or that NEXLINK's Markov-kernel primitive has any physical interpretation beyond a stochastic controller.


## 8. Constrained Markov policy polytopes

The finite-kernel primitive now accepts an allowed-transition relation. Probabilities assigned to forbidden transitions are rejected, and deterministic policy enumeration chooses only permitted successors.

If state i has k_i permitted successors, its policy row occupies a simplex of dimension k_i - 1. The full constrained policy space is their Cartesian product, with:

- dimension: `sum_i (k_i - 1)`;
- deterministic vertices: `product_i k_i`.

This is a product-of-simplices face of the unrestricted Markov-kernel polytope. It can encode a controller's locally permitted actions. It does not by itself prove that the resulting multi-step system is safe: reachability, temporal invariants, resource ownership, deadlock and fairness require separate analysis.
