# NEXLINK: what we are trying to build, and how we will know

**Status:** research plan, not a statement about a product's performance
**Owner:** SILICONA
**Last reviewed:** 31 December 2026

## In short

NEXLINK asks how the parts of a computer should talk to each other: blocks on a chip, chips in a package, and machines in a rack.
We want to go further than today's designs, and we do not take their limits as ours. The ambition has no ceiling. The standard of
evidence has no exceptions.

> We study the best systems in the world, learn from their strengths, question their assumptions, and measure what we build.

Today NEXLINK is an open router and grid ([hardware](../../hardware/README.md)), a set of simulators ([sim](../../sim/README.md))
and the research plan on this page. There is no NEXLINK chip.

## 1. What matters to the person who has to choose

Nobody picks an interconnect because its design is elegant. They pick the system that does their work better, and that they can
build, run and pay for. So these are the things to measure:

- useful work done by the application, not the headline speed of a link;
- for AI: time to train, time to the first token, tokens per second, and cost per result;
- the slowest responses, and speed under heavy, mixed traffic and when something fails;
- cost per useful unit of work, with switches, cables, power, cooling and engineering included;
- how well it fits the processors, software and networks people already have;
- how hard it is to install, manage, repair and secure;
- choice of suppliers, length of support, and the risk of moving over.

Being open is a good start. It is not enough on its own.

## 2. What we learn from others

Three kinds of system set the baseline.

- **Tightly integrated systems**, in which one maker designs processors, switches, software and racks together. Their strength is
  the whole, not only the link. We treat their published results as a demanding baseline, and as their makers' claims until
  measured.
- **Open standards for linking accelerators.** They show how to agree on protocols, management, chiplets and shared operations
  between many companies. Their access, licence and patent terms must be respected.
- **Standard networks extended for AI.** They teach a lot about congestion, transport and computing inside the network.

These work at different levels: inside a package, between a processor and its devices, between accelerators, and between machines.
They are not interchangeable, and NEXLINK work must always say which level it is about. The technologies and their sources are
listed in [prior art and open questions](../research/prior-art-and-open-questions.md).

## 3. Research directions

These are questions, not advantages we claim to have. Each one comes with the result that would make us stop.

### A. A network that understands the work

Software that knows which parts of a job talk to each other, and uses that to place the work and choose the paths. It could
compare layouts before anything is built, and explain why a job is slow.

**We stop if** existing tools already give the same result with less complexity.

### B. Seeing what the network does

Measurements that connect what the application does with queues, link health, congestion, retries, path changes and power, in the
same way for different systems. That would allow like-for-like comparison and a real cause for a slowdown.

**We stop if** the systems do not expose enough detail. We begin with simulated and open systems, and never suggest that we
support hardware we do not.

### C. Moving data the same way everywhere

A software layer that picks a good method for the common group operations (all-reduce, all-gather, all-to-all and others) on
different hardware, and that keeps giving right answers, only more slowly, when something fails.

**We stop if** the cost of integration or of extra copies eats the gain.

### D. An open laboratory

A simulator, protocol tests, traffic generators and, in time, FPGA hardware that anyone can re-run. It should make experiments
cheaper for start-ups and universities, find design faults early, and give everyone the same place to compare ideas. The open
router and its checks are the first hardware part of this laboratory.

**It is not yet a tool for decisions if** its predictions do not match measured hardware within a stated margin.

### E. New protocols and new silicon, where there is a gap

NEXLINK may define a new protocol, switch or physical link when a measured need cannot be met by what exists, or when a new design
shows a clear advantage. Areas of interest: memory of different kinds, cheap group operations, containing faults, bridges from
chiplets to larger networks, combined optical and electrical paths, and switches made for one kind of work.

**We stop if** it adds complexity, power, cost or fragmentation without a benefit the application can measure.

## 4. A first tool: NEXLINK Fabric Intelligence (working name)

A proposal for an open tool that runs offline and does four things:

1. **Model** a network and the work that runs on it.
2. **Replay** traffic: group operations, mixtures of experts, all-to-all, cache movement, pipelines, and mixtures of these.
3. **Find** bottlenecks, hotspots, unfairness and causes of slow responses, and compare remedies.
4. **Record** every experiment: settings, version of the source, seed, raw results and the limits of the model.

Links to other open simulators and to real measurements can come later, where licences allow. No such product exists today, and
nothing here is connected to anyone's hardware.

## 5. What counts as better

First a baseline, then a target agreed with users. We do not pick a percentage in advance.

| Question | Evidence we need |
| --- | --- |
| Is the application faster? | the whole job, on the same hardware and software |
| Is it cheaper? | cost per finished job, network and power included |
| Are the slowest responses better? | p50, p95 and p99 under realistic mixed traffic |
| Is it fair? | useful throughput for each endpoint, and a named measure of fairness |
| Does it survive faults? | speed and recovery when links or switches fail |
| Is it portable? | the same work on at least two truly different systems |
| Does it save people time? | causes found faster, with less engineering effort |
| Can the model be trusted? | its error against measured hardware, with confidence intervals |

Every comparison states: topology, number of endpoints, link rate and encoding, oversubscription, message sizes, software versions,
routing, buffers, warm-up, repetitions, what the power figure includes, and whether the result was simulated, synthesized, reported by a
maker, or measured on hardware.

## 6. Rules we keep

- NEXLINK is its own project. It is not a copy of, or an answer to, any one product.
- We never invent figures for bandwidth, delay, power, cost or compatibility.
- An open standard can still carry patent, licence and compliance duties. We check.
- The ideal link rate of a simulator is not the speed an application gets.
- No physical link of our own before reach, channel, package, lanes, power and manufacturing are known.
- No computing inside the network before its meaning, precision, order, security and behaviour in failure are clear.
- No new software world where an adapter to an existing one would serve people sooner.
- A long list of features is not a reason to use something.

## 7. Who might need this

These are guesses to test in conversation and with real workloads:

1. start-ups designing accelerators, who want to test a network before they commit to silicon;
2. operators of cloud and high-performance systems with mixed hardware, who need to know why jobs are slow;
3. researchers and students working on topologies, group operations, optical links or chiplets;
4. integrators who must validate equipment from several suppliers;
5. chip companies that need simulation, exploration or network design work.

If you are one of them, [tell us what you need](https://github.com/iamGodofall/nexlink/issues).

## 8. The next steps

1. **Know the field.** Keep a dated map of standards and systems, split by level. Talk to users. Link each requirement to a test.
2. **Build realistic workloads.** Add fat-tree and dragonfly networks, the main group operations, failures and power estimates,
   with the assumptions visible. Check simple cases by hand and others against a second simulator.
3. **Show one result.** One workload, one real problem, at least two strong baselines and one NEXLINK idea under the same
   conditions. Publish it, whichever way it turns out.
4. **Decide on larger hardware.** The open router is a small, bounded design for learning and for use inside a chip. Larger
   switches, links or silicon follow only when the results show a gap that existing standards and software cannot close.

## 9. When an idea fails

An idea that cannot beat a simpler one, cannot be integrated, or brings more trouble than it removes is dropped or redesigned. We write
down what we learned and which assumption was wrong, then look for a stronger design. **The route changes. The ambition does not.**

We put more into network designs when several users confirm the same gap and NEXLINK shows a benefit that can be repeated. We
put money into silicon only after a bounded design has passed its checks, synthesis and a physical study, and a partner or
customer has confirmed the need.

## 10. Where we stand

NEXLINK is a SILICONA research and engineering programme. We explore the whole path, from the way an application communicates to
switches, links, software and silicon. We aim to make what comes next, and to earn every claim with results that you can re-run.

*This page is not legal advice and not an analysis of patent rights.*
