# NEXLINK roadmap

A phase is finished when its result can be shown, not when its document is written. Phases may overlap: the router in phase 4 began
early because a small working circuit teaches us things that a plan cannot. There are no dates here, because we would be guessing.

| Phase | In a sentence | State |
| --- | --- | --- |
| 0 | Set the scope, the requirements and the rules of evidence | in progress |
| 0.5 | Map the field and talk to users | in progress |
| 1 | Model networks and workloads | early models in [sim](../../sim/README.md) |
| 2 | Design the protocol | to do; first [requirements](../protocol/requirements.md) written |
| 3 | Simulate it packet by packet | early models in [sim](../../sim/README.md) |
| 4 | Build it as a circuit | started: router and grid in [hardware](../../hardware/README.md) |
| 5 | Run it on an FPGA | to do |
| 6 | Silicon, partners and community | to do |

## Phase 0: foundation

- [x] Project identity and scope
- [x] First layered architecture
- [x] Protocol requirements
- [x] Method for benchmarks
- [x] Rules for evidence and contributions
- [ ] Complete, versioned survey of prior art
- [ ] Table that links each requirement to its test

**Done when** the scope is reviewed, every requirement can be measured, and it is clear what we will not do.

## Phase 0.5: the field and its users

- [ ] Keep a dated map of today's systems, standards, optical links and research prototypes, by level and by use
- [ ] Talk to people who design accelerators, run cloud and high-performance systems, do research and integrate systems
- [ ] Find one costly problem that keeps coming back, with someone who has the budget to solve it
- [ ] Define a pilot in software that is useful without NEXLINK silicon
- [ ] Set measurable goals, and the results that would make us stop or change direction
- [ ] Record licence, patent, compliance and access terms before we implement anything

**Done when** we have a sound map, measurable requirements, representative workloads, and experiments anyone can repeat that show
where a better design is possible.

## Phase 1: networks and workloads

- Define models for endpoints and workloads.
- Describe topologies so that every run gives the same result.
- Model delay, bandwidth, buffers and flow control of links.
- Check small cases by hand.
- Publish baseline reports that can be re-run.

**Done when** the simulator agrees with the calculated answer in controlled cases.

## Phase 2: protocol

- Choose the kinds of transaction and the smallest useful set of operations.
- Specify packets and messages.
- Define order, completion and errors.
- Design how devices find each other and agree on what they support.
- Complete the study of threats and of deadlock.

**Done when** there is a draft that others can review, with state machines and test vectors.

## Phase 3: simulator

- Simulate packets and flits event by event.
- Try out routing and congestion control.
- Add AI and high-performance workloads.
- Publish raw data and confidence intervals.
- Compare topologies under equal conditions.

**Done when** someone outside the project has reproduced the results.

## Phase 4: circuit

- [x] Router and grid in synthesizable SystemVerilog
- [x] Directed and random traffic tests
- [x] Formal checks of the router, the entry and the exit, at the sizes listed in the [hardware guide](../../hardware/README.md)
- [x] Estimates of area and speed from synthesis, before wiring
- [ ] Estimate of power
- [ ] Layout, with area and speed after wiring
- [ ] Design of a complete endpoint and a larger switch

**Done when** a bounded prototype has passed its checks, with area, speed and power written down together with their assumptions.

## Phase 5: FPGA

- Choose a board and an available physical link.
- Move data from one endpoint to another.
- Measure throughput, delay, processor load and reliability.
- Publish the hardware set-up and the raw results.

**Done when** someone else can repeat the measurements. A good place to join in: [CONTRIBUTING.md](../../CONTRIBUTING.md).

## Phase 6: silicon and community

- Look for partners for packages and physical links.
- Plan compliance and working together with other systems.
- Develop software kits and links to existing runtimes.
- Study commercial designs and a path to silicon.
- Grow a community of contributors and partners.

**Done when** there are justified product requirements and a funded plan that can be manufactured.

## How we choose

We do not copy an existing design, and we do not accept one as the ceiling. Different topologies, switches, endpoints, group
operations, physical links and packages are all open to study. Existing systems and standards are baselines and teachers. Each idea
moves from calculation to simulation, to a checked circuit, to a physical result. The mission is to go beyond what exists today;
the evidence decides which ideas survive.

## Resources

Everything so far can be done on one computer, offline, with free tools. Buying hardware or paid services needs its own decision
about cost and benefit.
