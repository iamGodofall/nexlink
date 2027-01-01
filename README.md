<picture><source media="(prefers-color-scheme: dark)" srcset="brand/silicona-on-dark.svg"><img src="brand/silicona-on-light.svg" alt="SILICONA" width="300"></picture>

# NEXLINK

**An open on-chip network by [SILICONA](https://silicona.dev).** It carries packets between the blocks of a chip. You get the
circuit, the tests, the formal checks and the measured cost, and you can re-run every number on your own computer with free
tools.

<p align="center"><img src="docs/images/grid.svg" alt="A 4 x 4 NEXLINK grid carrying packets" width="460"></p>

<p align="center"><sub>Not an artist's impression: every dot is a flit crossing a real wire of the simulated circuit.
<a href="hardware/examples/picture">Make your own.</a></sub></p>

## Try it

You need Linux and [Verilator 5](https://verilator.org). The [OSS CAD Suite](https://github.com/YosysHQ/oss-cad-suite-build) has it, and
the tools for the formal checks as well.

```
git clone https://github.com/iamGodofall/nexlink && cd nexlink
hardware/examples/hello/run.sh
```

Node 0 sends a word to the far corner of a 3 x 3 grid, one letter in each clock:

```
clock  8: node 8 received 'H'
clock  9: node 8 received 'E'
clock 10: node 8 received 'L'
clock 11: node 8 received 'L'
clock 12: node 8 received 'O'
```

## Put it in your chip

```systemverilog
nx_mesh #(.COLS(4), .ROWS(4)) grid (
    .clk, .rst,
    // each block sends here ...
    .in_valid, .in_ready, .in_tail, .in_data, .in_vc('0), .in_room(),
    // ... and receives here
    .out_valid, .out_ready, .out_tail, .out_data, .out_want('1), .out_vc(),
    .strayed());
```

Every block gets two plain valid/ready streams. The lowest bits of a flit say where it goes; the rest is yours. Three
SystemVerilog files, no dependencies: [hardware/rtl](hardware/rtl). The [hardware guide](hardware/README.md) has the details.

## What you get

- **A router** with virtual channels, credits and fair turns. A flit leaves one clock after it arrives if nothing is in its way.
- **A grid of any size**, with an entry and an exit for your block at every node.
- **Two modes.** One lets a packet change queues at every router, which carried a little more in our test with evenly spread heavy
  traffic. The other keeps packets in order and keeps requests out of the way of replies. Measure both with your own traffic.
- **Checks that hold for all time** for the router, the entry and the exit, for any traffic, at the sizes listed in the guide: no flit lost, doubled or changed, order kept inside a
  packet, no send without a free slot, every queue gets its turn.
- **A simulator in Python** for larger questions about topologies, buffers and routing: [sim](sim/README.md).

## Re-run it yourself

```
hardware/check.sh quick       # hello, traffic, formal checks at small sizes: a few minutes
hardware/check.sh full        # everything: up to an hour
pip install .                 # the simulator, as nexlink-sim
PYTHONPATH=sim python3 -m unittest discover -s tests
```

## What it is not, yet

NEXLINK has been simulated, checked and synthesized. It has not been made into a chip, put on an FPGA or laid out, and nobody
outside SILICONA has repeated the results. If you do, whatever comes out, please
[tell us](https://github.com/iamGodofall/nexlink/issues). A result that proves us wrong is as welcome as one that does not.

## Join in

Good places to begin: run a grid on an FPGA, add a wrapper for a bus you use, try another topology, or find traffic that hurts.
Read [CONTRIBUTING.md](CONTRIBUTING.md), and see the [roadmap](docs/roadmap/README.md) and the
[research programme](docs/programme.md) for where this is going.

## Licence and names

[Apache License 2.0](LICENSE): use it, change it and sell products with it. If you pass it on, include the licence and the [NOTICE](NOTICE), and mark
the files that you changed.
Does your work contain NEXLINK? You are welcome to [show it](TRADEMARKS.md):

[![Built with NEXLINK by SILICONA](brand/built-with-nexlink.svg)](TRADEMARKS.md)

SILICONA builds a platform on which AI proposes chip designs and real tools measure them. [silicona.dev](https://silicona.dev)

*AI proposes. Tools measure. Verification decides. The engineer approves.*
