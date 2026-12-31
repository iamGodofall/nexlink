# NEXLINK Simulation Workbench

Install it with `pip install .` from the top folder and run `nexlink-sim --help`, or run it in place as shown below.

The workbench is an executable, deterministic network-modeling environment.

## Models

### Topology and offered-load estimator

Ring, 2-D mesh, 2-D torus, and fully connected graph constructors; deterministic breadth-first shortest paths; all-to-all and permutation traffic demands; and per-edge offered-flit load analysis.

### Packet-level store-and-forward model

Accounts for packet serialization, independent full-duplex directed links, deterministic demand-order contention, and per-hop router delay. A packet must finish serialization on one link before proceeding to the next.

### Channel-dependency analysis

The routing-analysis module converts route sequences into a directed channel-dependency graph and uses strongly connected components to flag cyclic dependencies. The CLI analysis mode now examines one deterministic shortest path for every ordered source-destination pair, rather than only the traffic sample. It still does not enumerate equal-cost alternatives or adaptive/fault-recovery routes. A cycle is a **potential** deadlock condition for common wormhole-style resource allocation, not proof that a specific implementation deadlocks. The analysis applies only to the supplied route set and does not yet model virtual-channel allocation or buffer/credit state.

### Finite-buffer / credit-backpressure model

The finite-buffer model adds bounded receiver input queues. Each flit reserves a downstream input-buffer slot when its link transmission launches. That credit remains occupied through propagation and queue residence, and is released when the router forwards the flit or the destination consumes it. If the next receiver buffer has no credit, the upstream link cannot launch another flit: this is explicit backpressure. Every launch reserves exactly one downstream slot; forwarding or destination consumption returns exactly one credit. The simulator enforces per-buffer bounds on every update and checks at completion that total reservations equal total returns and no credits remain outstanding. Results expose reservation/return counters and a `credit_conservation: passed` invariant marker. These are model invariants, not a substitute for a separately verified RTL credit-return protocol.

The model uses deterministic shortest paths, oldest-ready-first per-output arbitration, one flit/cycle per directed link, configurable link propagation and router delay. Endpoint injection queues are intentionally unbounded. The model assumes ideal crossbar connectivity and does not yet model input-allocator/output-allocator iterations, switch traversal contention, virtual channels, packet-level wormhole reservation, or a complete credit-return wire protocol. It is a bounded-buffer research model, not RTL or a deadlock-free design proof.

Run a bounded-buffer experiment:

```bash
PYTHONPATH=sim python -m nexlink_sim.cli --model finite-buffer --topology mesh --nodes 3 --traffic all-to-all --flits 8 --buffer-depth 4 --link-latency 2 --router-latency 1 --credit-return-latency 3 --analyze-dependencies
```

### Flit-pipelined model

The second simulator schedules individual flits through directed links. Each directed link serves one flit per cycle; propagation latency is modeled separately from serialization, so a packet's flits can pipeline across successive hops. Contention is deterministic, using event-ready time and insertion order.

This model intentionally has **no finite buffers or backpressure**. It is a flit-event timing model, not a cycle-accurate router/RTL implementation. It cannot establish achievable performance under congestion when buffers fill.


### Virtual-channel and switch-allocation primitives

The `router_resources.py` module introduces an executable resource-allocation contract separate from the current finite-buffer timing simulator. Each output port owns a configurable pool of downstream VCs. A granted VC is exclusively owned by one input-VC/packet request until an exact-owner release. Allocation rotates across free VC indices; switch arbitration uses an independent per-output round-robin cursor so persistent contenders cannot win every grant.


The allocator enforces that one input-VC packet request cannot own multiple output VCs at once. The wormhole lease manager also prevents two active packets from claiming the same input VC. The allocator also includes a packet-lifetime lease state machine: a HEAD acquires a downstream VC, BODY flits retain that lease, TAIL releases it, and a SINGLE flit acquires/releases atomically. Invalid body/tail ordering and duplicate active heads are rejected. This remains a resource-state primitive; the integrated router below supplies timing and queue behaviour.

### Adaptive-routing channel-dependency analysis

The `deadlock_analysis.py` module builds the union channel-dependency graph for every legal minimal-routing turn over a selected destination set. A dependency A → B means a packet can hold directed channel A while requesting directed channel B. Tarjan strongly connected components identify cyclic dependency sets. Run it alongside any simulator model with `--analyze-adaptive-dependencies`; the JSON result is emitted as `minimal_adaptive_channel_dependency_analysis`.

A cyclic component warns that the union routing relation contains a potential wormhole deadlock dependency cycle; it is not proof that a reachable traffic state will deadlock. An acyclic graph is a sufficient deadlock-avoidance condition only under the documented assumptions: the analyzed routing relation is complete, modeled resources are the only mutually held resources, and the channel/VC class transition rules match the analysis. The current analyzer does not yet model escape-VC classes, buffer state, allocator timing, or reachability. It is a conservative static analysis tool, not a formal proof of the complete router.

### Minimal adaptive routing policy primitive

The `routing.py` module introduces a first adaptive-routing experiment. At each router it enumerates only neighbors that reduce shortest-path distance by exactly one, then scores those minimal candidates using downstream buffer occupancy and free-VC availability. The lowest-pressure candidate wins; lexical tie-breaking makes identical telemetry snapshots deterministic. The policy cannot take a longer detour, and its decision record exposes every candidate's pressure components for analysis.

This is deliberately **not yet integrated** into the wormhole simulator. It is a local decision primitive, not a global routing protocol and not a deadlock-freedom or starvation proof. Minimal progress prevents route loops for a fixed destination, but does not by itself eliminate cyclic channel dependencies across packets with different destinations. Before integration, NEXLINK must establish and test a deadlock-avoidance discipline (including VC-class transitions/escape behavior), packet HEAD-to-TAIL output pinning, telemetry freshness, and starvation bounds. Never infer global safety from this policy's unit tests.

### Physarum-inspired conductance adaptation

The `physarum.py` module models a fixed graph with adaptive edge conductance for one source/sink pair. It solves a quasi-static pressure field, estimates edge flow, and updates conductance through flow reinforcement and decay. It is a network-design experiment, not a packet router; it does not model multiple simultaneous commodities, queueing, or physical link resizing. The final pressure field is recomputed against the final conductances before reporting flow. See [Biological Design Principles](../docs/research/biological-design-principles.md).

### Ant-inspired stigmergic routing policy primitive

The `bio_routing.py` module implements an ant-inspired route-learning experiment. It maintains bounded, destination-specific path signals; reinforces hops observed on successful paths using latency/congestion feedback; evaporates old signals; and selects among minimal next hops with a seeded softmax that also accounts for live buffer and VC pressure. The candidate set remains minimal and missing telemetry is treated pessimistically. This is a standalone policy primitive, not yet integrated into the wormhole simulator. It does not prove deadlock freedom, starvation freedom, or convergence. See [Biological Design Principles](../docs/research/biological-design-principles.md) for the broader Physarum, vascular, mycelial, and neural research programme and experiment plan.

### Integrated virtual-channel wormhole router

The `vc_router_simulator.py` model integrates finite per-VC input buffers, packet head/body/tail progression, downstream VC allocation, packet-scoped VC ownership, per-output round-robin arbitration, one-flit/cycle directed-link service, propagation delay, router readiness delay, and per-VC credit backpressure. Each packet receives its own unbounded endpoint injection queue, preventing artificial head-of-line blocking between independent egresses at the same source.

A HEAD acquires a downstream VC. BODY flits retain the same lease. TAIL releases the VC only when it leaves the downstream input buffer after being forwarded or consumed—not when it is launched or merely arrives. A one-flit SINGLE packet acquires a VC atomically and releases it on arrival. Every link launch reserves one downstream input-VC credit; forwarding or endpoint consumption returns it. Completion checks that all credits have been returned and all VC leases have been released. Credit return is now a separate timed reverse pipeline. A receiver consumption schedules a credit event; the sender cannot reuse that slot until the event arrives. Configure `credit_return_latency_cycles` independently from forward link propagation and router readiness. The default remains zero to preserve prior experiment behavior. The online invariant monitor reconstructs outstanding reservations from forward flits, receiver input FIFOs, and reverse credits in flight. It checks the sum against reserved occupancy and verifies exclusive ownership for active flits. Results expose invariant-check count, reverse-credit event count, and peak reverse-credit events in flight.

Use `--credit-return-latency 3` for a nonzero reverse path. The online invariant checks per-VC conservation across forward flits, receiver FIFOs, and reverse credits in flight. This remains an abstract timed credit return: it does not model credit-link arbitration, serialization, errors, or multi-hop credit routing, and is not a full state-by-state refinement proof against every transition of `credit_pipeline_model.py`.

Run:
```bash
PYTHONPATH=sim python -m nexlink_sim.cli --model vc-router --topology mesh --nodes 3 --traffic all-to-all --flits 8 --buffer-depth 4 --virtual-channels 2 --link-latency 2 --router-latency 1
```

**Model boundary:** deterministic shortest-path routes; unbounded endpoint injection; one flit per cycle per directed output; fixed per-link VC pools; no adaptive routing, packet reordering, separate VC allocator/switch allocator pipeline stages, crossbar internal speedup, credit-return wire latency, link-level retry/error handling, clock-domain crossing, PHY, power, area, or thermal model. It is an integrated executable research model, not a cycle-accurate commercial router or deadlock-freedom proof. Routing deadlock and starvation require additional adversarial workloads and formal analysis.

**Reported performance metrics:** packet latency percentiles use the nearest-rank definition over packet completion cycles, measured from cycle zero (all offered packets are injected at cycle zero in this model). `p50`, `p95`, and `p99` are completion-time distribution summaries, not per-flit latency percentiles. Throughput is delivered flits divided by the final packet completion cycle (zero when the makespan is zero). Per-output Jain fairness is computed over all input queues observed ready and requesting that directed output, including queues that receive zero grants: J = (sum(x_i))^2 / (n * sum(x_i^2)), where x_i is that queue's grant count and n is the number of observed contenders. The raw per-input grant counts are also emitted. Fairness is measured over observed contention windows, not an infinite-time starvation proof.

## Run

From the repository root:

```bash
PYTHONPATH=sim python -m unittest discover -s tests -v

# Packet store-and-forward
PYTHONPATH=sim python -m nexlink_sim.cli --model store-forward --topology ring --nodes 4 --traffic all-to-all --flits 4

# Flit pipeline: one flit/cycle/directed link
PYTHONPATH=sim python -m nexlink_sim.cli --model flit-pipeline --topology mesh --nodes 3 --traffic permutation --flits 8 --link-latency 2 --router-latency 1 --analyze-dependencies
```

The CLI emits JSON result bundles. Retain the exact command, source revision, model name, and configuration with every experiment.

## Current limitations

The store-and-forward and unbounded flit-pipeline models do not include finite buffers or backpressure. The finite-buffer model includes bounded receiver input queues and credit reservations, but not virtual channels, a realistic allocator/crossbar pipeline, adaptive routing, congestion feedback, retries, packet loss, link errors, clock-domain crossings, PHY overhead, power, area, or thermal effects. The separate channel-dependency analyzer flags cycles in supplied route sets; the CLI's all-pairs mode covers one deterministic shortest path per ordered pair, but does not prove implementation-level deadlock freedom. The flit model assumes one flit per cycle on every directed link and has no backpressure. Neither model is hardware evidence.

## Research sequence

1. Validate graph construction, routing, and deterministic scheduling.
2. Extend bounded input-buffer modeling with explicit allocator/crossbar timing and finite endpoint injection queues.
3. Add virtual channels, credit-return latency, and routing/VC deadlock analysis.
4. Integrate the minimal adaptive policy only after a deadlock-avoidance discipline is specified and validated; then add congestion feedback and workload traces.
5. Validate model behavior against analytical bounds and published systems.
6. Calibrate against FPGA measurements when a demonstrator exists.

Never interpret offered load as achieved throughput or simulation as physical hardware performance.


### Exact-rational positive-geometry prototype

`nexlink_sim/positive_geometry.py` contains a small exact-arithmetic vertex enumerator for bounded polytopes represented by equalities and inequalities (`E x = e`, `G x <= h`). It uses `fractions.Fraction`, checks every candidate against all original constraints, and reports which named inequalities are tight at each vertex.

The first fixtures are a two-path diamond (a 1-simplex) and a two-commodity shared-bottleneck allocation (a triangle). Run its tests with:

```bash
PYTHONPATH=sim python -m unittest discover -s tests -p 'test_positive_geometry.py' -v
```

This is intentionally a tiny-instance research prototype: active-set enumeration is combinatorial, boundedness is assumed rather than proved, and the implementation does not yet compute facets, canonical forms, residues, or triangulations. It is not a general polyhedral solver or a router.


### Physarum-inspired conductance adaptation

The fixed-topology single-source/single-sink model in `nexlink_sim/physarum.py` solves a quasi-static pressure field and updates edge conductance using sublinear flow reinforcement:

```
D_e(next) = clamp((1 - evaporation) * D_e
                  + reinforcement * |Q_e|^gamma)
Q_e = D_e * |p_u - p_v|
0 < gamma < 1
```

The sublinear exponent addresses a defect found in the original linear update: conductances grew exponentially and saturated the maximum bound even on a simple direct-versus-detour graph. The revised model is finite in that tested case; this is not a proof of global convergence or biological fidelity. It remains a network-design experiment, not a packet router.


### Constrained Markov policy geometry

`nexlink_sim/markov_kernel.py` supports an allowed-transition relation for finite Markov controllers. Forbidden transitions must have exactly zero probability. For state i with k_i allowed successors, the policy-space dimension is `sum_i(k_i - 1)` and the deterministic policy count is `product_i k_i`. This is a product of simplices and a constrained face of the unrestricted Markov-kernel polytope. It encodes local action admissibility only; global safety and liveness require separate verification.


### Exact stochastic action safety filter

`nexlink_sim/safety_filter.py` projects a finite proposed action distribution onto an explicit allowed-action set using exact rational arithmetic. Forbidden actions receive zero probability; remaining legal mass is renormalized exactly. If all proposed mass is forbidden, an explicitly configured legal fallback receives probability one. This is a one-step action shield only—not a proof of temporal invariants, deadlock freedom, starvation freedom, or correctness of the admissible-action set. See [the safety-filter research note](../docs/research/exact-action-safety-filter.md).


### Finite-state reachability checker

`nexlink_sim/finite_state.py` exhaustively explores an explicitly enumerated finite transition graph from one or more initial states. It checks state invariants, returns shortest counterexample traces, and reports reachable nonterminal deadlocks. Its result is exhaustive only for the supplied graph; it does not establish that the graph faithfully models the packet simulator or hardware. See [finite-state safety verification](../docs/research/finite-state-safety-verification.md).


### Exhaustive single-VC wormhole protocol model

`nexlink_sim/vc_model.py` generates the complete reachable state graph for a
bounded single downstream VC, receiver buffer, and small packet set. It checks
buffer bounds, derived credit bounds, packet exclusivity, and the rule that a
packet retains VC ownership until its tail is consumed from the receiver
buffer. Its negative-control mode injects early tail-arrival release and must
produce an invariant counterexample. This is an exhaustive result for the
explicit abstraction, not yet a refinement proof of the event-driven router.
See [the single-VC wormhole model note](../docs/research/single-vc-wormhole-model.md).


### Exhaustive multi-VC ownership and credit model

`nexlink_sim/multi_vc_model.py` enumerates bounded states for multiple
receiver VCs and competing packets. HEAD claims a free VC, BODY/TAIL remain
pinned to it, receiver consumption returns a derived per-VC credit, and TAIL
consumption releases ownership. Exhaustive invariants check buffer bounds,
credit bounds, exclusive ownership, packet-to-VC consistency and FIFO order.
A negative-control mode injects early tail release. This model has instantaneous
local credit return and is not a timed multi-router proof. See
[the multi-VC model note](../docs/research/multi-vc-credit-model.md).


### Explicit credit-pipeline model

`nexlink_sim/credit_pipeline_model.py` separates sender credits, forward flits
in flight, receiver-buffer occupancy, and reverse credits in flight. It
exhaustively checks the per-VC conservation equation
`capacity = sender credits + forward flits + receiver flits + returning credits`
under every reachable interleaving of launch, arrival, consume, and credit
return. It also checks VC exclusivity, FIFO order and tail-release timing, with
a negative-control fault injection. This remains a bounded abstract model,
not a timed or multi-router hardware proof. See
[the explicit credit-pipeline note](../docs/research/credit-pipeline-model.md).


### Scheduled and burst traffic

Demands support packet-specific `release_cycle` (default zero). Packet
latencies are measured from each packet's release, while completion timestamps
and experiment makespan remain absolute. Traffic helpers generate synchronized
incast, phase-aligned periodic streams and burst trains. These are open-loop
workloads; endpoint injection remains unbounded. See
[scheduled traffic experiments](../docs/research/scheduled-traffic.md).


### Shared receiver-buffer pool with protected VC guarantees

`nexlink_sim/shared_buffer_model.py` explores a shared physical-capacity abstraction with per-VC minimum guarantees. A new slot is admitted only if the grant leaves enough free capacity to satisfy every other VC's unmet minimum. This permits borrowing of otherwise unreserved capacity without consuming another VC's protected guarantee. Packet ownership remains exclusive per VC and TAIL releases only on receiver consumption. The model exhaustively checks total capacity, ownership, FIFO order and guarantee preservation. It is not yet integrated into the timed router and provides no measured throughput, SRAM area, timing, power or fairness advantage. See [shared buffer pool research](../docs/research/shared-buffer-pool.md).


### Integrated fixed versus shared VC buffer allocation

The integrated wormhole simulator supports `buffer_allocation_mode="fixed"`, `"shared"`, and `"banked"`. Both use the same aggregate per-directed-link slot budget (`input_buffer_depth * virtual_channels`). Shared mode admits a slot only when the grant preserves each other VC's unmet minimum guarantee. Banked mode partitions the same aggregate capacity and permits borrowing only among VCs assigned to the same bank; capacity in other banks can remain stranded. The model also limits buffered input reads using `buffer_bank_read_ports` per bank per cycle and reports `bank_read_stalls`; fixed mode maps each VC to a separate bank, shared mode maps all VCs to one bank, and banked mode uses VC-index modulo bank count. The reservation remains occupied through forward transit, receiver buffering and reverse-credit flight. Compare modes under identical workloads; this is a logical allocation experiment, not a physical SRAM banking or PPA model. See [integrated shared-buffer experiment](../docs/research/integrated-shared-buffer-experiment.md). Bank count is a logical partitioning parameter, not a physical SRAM port/timing model.
