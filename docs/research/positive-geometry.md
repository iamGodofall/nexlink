# Positive Geometry for NEXLINK

**Status:** exploratory mathematical research. The engineering connections below are hypotheses. NEXLINK does not claim that a routing polytope is automatically an amplituhedron, or that a canonical form is a network optimizer.

## 1. What positive geometry actually contributes

A positive geometry is not merely a region with non-negative coordinates. In the standard framework it consists of an algebraic ambient space together with an oriented positive real region and a distinguished canonical differential form. Its boundary components are themselves positive geometries; the canonical form has logarithmic singularities on the boundaries, and the residue on a boundary is the canonical form of that boundary. Triangulation and push-forward are important construction tools.

This recursive boundary structure is the key idea worth investigating for NEXLINK: a high-dimensional space of valid configurations may have a structured family of lower-dimensional boundary cases, and the mathematical object can retain information about those boundaries.

Primary reference:
- Arkani-Hamed, Bai, Lam, *Positive Geometries and Canonical Forms*, JHEP 11 (2017) 039, https://doi.org/10.1007/JHEP11(2017)039; preprint https://arxiv.org/abs/1703.04541.
- Lam, *An Invitation to Positive Geometries*, https://www.samuelfhopkins.com/OPAC/files/proceedings/lam.pdf.
- Review, *Positive Geometries and Canonical Forms*, J. Phys. A 54 (2021) 033001, https://doi.org/10.1088/1751-8121/abd21d.

## 2. The first NEXLINK candidate: feasible resource-allocation geometry

Start with a deliberately simple model. Suppose a router has a fixed total normalized allocation budget across n outgoing ports. Let x_i be the share assigned to port i:

```
x_i >= 0
sum_i x_i = 1
```

The feasible set is an (n-1)-simplex. In affine coordinates x_1,...,x_(n-1), with x_n = 1 - sum_{i<n} x_i, its canonical form (up to orientation convention) is:

```
Omega = dx_1 ^ ... ^ dx_(n-1) / (x_1 ... x_(n-1) x_n)
```

For n=2 this reduces to the interval form dx/[x(1-x)]. Its poles sit on the two endpoints; the residues are the canonical forms of those zero-dimensional boundaries.

This is a mathematical reference case, not yet a useful router algorithm. It gives us a controlled setting to test:
- how a feasible resource-allocation region is represented;
- how boundary strata correspond to a port receiving zero allocation;
- how triangulations or coordinate changes affect representations;
- whether boundary information helps enumerate, compare, or sample valid configurations.

## 3. Generalisation: a constrained network-flow polytope

For a fixed directed graph, let f_e be flow on directed edge e, A the node-edge incidence matrix, b the supply/demand vector, and c_e an edge capacity.

A basic feasible-flow region is:

```
P = { f : A f = b, 0 <= f_e <= c_e }
```

For multi-commodity flow, introduce f_(e,k), with commodity-specific conservation and shared edge capacity:

```
A f_k = b_k                 for each commodity k
f_(e,k) >= 0
sum_k f_(e,k) <= c_e        for each edge e
```

After eliminating equality constraints and restricting to a bounded feasible region, these inequalities define a polytope when the model is linear. Its facets have direct engineering interpretations:
- a flow variable reaches zero;
- a link reaches capacity;
- a demand or conservation constraint becomes tight;
- a shared resource becomes the bottleneck.

A genuine positive-geometry treatment would still require specifying the ambient algebraic variety, orientation, positive region, boundary stratification, and canonical form. A linear programming feasible polytope is a promising starting point, not an automatic amplituhedron.

## 4. The more ambitious question: geometry of legal fabric configurations

Move beyond flow allocation. Candidate variables could include:
- route or path-selection weights;
- link bandwidth shares;
- buffer and VC reservations;
- schedule fractions;
- collective-operation decomposition weights;
- redundancy and failure-domain allocations.

The central challenge is to encode constraints without losing their semantics. Some are linear (capacity and conservation), some are discrete (route selection, VC assignment), and some are nonlinear or temporal (latency, stability, deadlock constraints, thermal limits). A mixed discrete/continuous state space is not automatically one convex polytope.

Research tracks:

### PG-01 — Exact feasible-flow geometry
Build small directed network examples, derive their bounded flow polytopes, enumerate facets and vertices, and validate all constraints independently. Start with one commodity, then two commodities sharing a bottleneck.

### PG-02 — Boundary semantics
Map each facet to an engineering event: saturated link, exhausted buffer budget, zero allocation, or active demand constraint. Determine which boundary intersections represent physically meaningful simultaneous bottlenecks and which are impossible.

### PG-03 — Canonical-form recursion
For low-dimensional examples, derive canonical forms from boundary residues and verify triangulation independence. Compare direct and triangulated constructions. Do not substitute an arbitrary product of constraint denominators and call it a canonical form.

### PG-04 — Positive Grassmannian and matroid structure
Investigate whether route families, path systems, or network transfer structures admit useful totally non-negative Grassmannian or positroid representations. This is an open mathematical question for our target models, not an assumed correspondence.

### PG-05 — Geometry-to-runtime bridge
Only after PG-01 through PG-03 are correct, test whether the geometry supports efficient feasibility checks, boundary-aware search, configuration enumeration, or sampling. Compare against LP/MILP, SAT/SMT, and conventional heuristics.

### PG-06 — Robust feasible regions
Add uncertainty sets for fluctuating traffic and link availability. Study the subset of configurations that remains feasible under a specified family of perturbations. Distinguish robust feasibility from probabilistic reliability.

## 5. Why canonical forms might matter—and what they do not do

Potential value:
- **Recursive decomposition:** boundary residues may expose how a complex configuration space factors into simpler subproblems.
- **Triangulation:** partition a complicated region into simpler pieces, potentially creating independent search or integration tasks.
- **Push-forward:** map a simple parameter space into a more complicated observable space while tracking the induced form.
- **Combinatorial insight:** boundary lattices, positroids, oriented matroids and cluster structures may reveal structure hidden by raw constraint lists.
- **Sampling and integration:** canonical forms may support mathematically principled integrals over configuration spaces, but a useful probability distribution requires a separate interpretation and normalization.

Not established:
- A canonical form is not inherently a performance objective, routing policy, or optimizer.
- Positivity does not by itself guarantee deadlock freedom, fairness, stability, or hardware correctness.
- A geometric representation does not remove the computational complexity of discrete topology and scheduling problems.
- The amplituhedron's role in scattering amplitudes does not imply that it directly models a compute network.

## 6. A first falsifiable experiment

Use two small topologies with the same source/sink demands:
1. A diamond graph with two parallel paths.
2. A two-commodity graph where both commodities share one capacity-limited edge.

For each:
- derive the exact feasible-flow polytope by hand;
- independently enumerate vertices and facets with a small exact-rational script;
- verify conservation and capacity at every vertex;
- compute a canonical form for the resulting low-dimensional polytope using boundary recursion or a verified triangulation;
- compare boundary residues with the canonical forms of the corresponding facets;
- test whether geometry-derived structure improves a concrete search task over LP/MILP baselines.

Success criteria are mathematical correctness, reproducibility, and measurable improvement on a specified task—not visual elegance.

## 7. Broader mathematical connections to investigate

- **Oriented matroids:** encode sign patterns and combinatorial structure of arrangements; potentially useful for understanding feasible regions and degeneracies.
- **Total positivity and positroids:** structured non-negative minors and cells of the positive Grassmannian.
- **Cluster algebras:** coordinate systems and combinatorial mutations that may provide compact charts for certain geometries.
- **Tropical geometry:** piecewise-linear limits and combinatorial shadows of algebraic geometry; potentially useful for large-scale constraint structure.
- **Electrical network geometry:** there are mathematical connections between network response maps and positive Grassmannian structures in special settings. This is a particularly interesting bridge to interconnect research, but its scope and assumptions must be checked case by case.

The goal is not to force every network problem into positive geometry. It is to identify the subproblems where geometry gives us a genuinely stronger language or computational method.

## 8. Evidence discipline

Every result must be labelled as one of:
- **Established mathematics:** theorem or published result under stated assumptions.
- **Derived NEXLINK model:** derivation with assumptions and proof or exact verification.
- **Computational experiment:** reproducible code, inputs, outputs, and baselines.
- **Hypothesis:** proposed connection without validation.
- **Rejected:** tested idea that failed, with reason and counterexample.

NEXLINK's positive-geometry programme begins with exact small cases. No claims of an amplituhedron-based network, novel canonical network form, or performance advantage until the mathematics and experiments justify them.


## 9. Executable exact-rational prototype (December 2026)

The first implementation is in `sim/nexlink_sim/positive_geometry.py`.

It accepts a small H-representation:

```
E x = e
G x <= h
```

and enumerates candidate vertices by choosing enough active inequalities to complete the rank of the equality constraints. Candidate systems are solved with Python's `fractions.Fraction`; every candidate is checked against every original equality and inequality exactly. Redundant equalities are reduced, while inconsistent dependent equalities produce no vertices.

Two fixtures are included:

- **Diamond path split:** `path_a + path_b = 1`, with both shares nonnegative. The exact vertices are (1,0) and (0,1), the endpoints of a 1-simplex.
- **Two-commodity shared bottleneck:** each commodity sends a share over a shared link and the remainder over a private path. The shared-link capacity gives `a_shared + b_shared <= 1`. The exact feasible region is the triangle with vertices (0,0), (1,0), and (0,1). The shared-capacity boundary is active at the latter two vertices.

The implementation reports active input inequalities at each vertex. It does **not** yet compute the full facet lattice, canonical forms, residues, triangulations, or a general affine-hull basis. It is exponential in the number of inequalities because it enumerates active-set combinations, so it is intended only for tiny research examples. Boundedness is a caller precondition, not currently proven by the tool. It is not a general polyhedral solver.

### Exact prototype validation target

Tests in `tests/test_positive_geometry.py` cover the two hand-derived examples, capacity-boundary incidence, preservation of a fractional 1/3 coordinate, and malformed constraints. These tests must pass in CI before the prototype is described as validated.

This is a derived computational geometry primitive, not yet a positive-geometry construction. In particular, the shared-bottleneck triangle has the standard simplex canonical form in its natural coordinates,

```
Omega = dx ^ dy / (x y (1 - x - y))
```

up to orientation, but the code does not calculate or certify that form. The next mathematical step is an independent residue check on each of its three edges, followed by a triangulation-independence test on a non-simplex polygon.
