# NEXLINK hardware guide

## The files

| File | What it is |
| --- | --- |
| [rtl/nx_mesh.sv](rtl/nx_mesh.sv) | `nx_mesh`: a grid of any size, ready to use |
| [rtl/nx_node.sv](rtl/nx_node.sv) | `nx_node`: one place in the grid, with the entry and exit for your block |
| [rtl/nx_router.sv](rtl/nx_router.sv) | `nx_router`: the router, with any number of ports |

Each file begins with its rules. Read those of `nx_node.sv` before you connect a block.

## Connecting it

Everything runs on `clk`. `rst` is synchronous and active high; one clock is enough, and it clears the grid. During a reset
nothing is taken and nothing is offered. Give all nodes the same reset.

| Port of `nx_mesh`, one for each node | Meaning |
| --- | --- |
| `in_valid`, `in_ready` | a flit goes in when both are high. With `KEEP = 0`, keep what you offer until it is taken |
| `in_data`, `in_tail` | the flit, and whether it is the last of its packet |
| `in_vc` | with `KEEP = 1`: the VC of this flit, below `VCS`. With `KEEP = 0` it is not read |
| `in_room` | one bit for each VC: a flit for it can go in now |
| `out_valid`, `out_ready`, `out_data`, `out_tail` | the same on the way out |
| `out_want` | with `KEEP = 1`: one bit for each VC from which you take flits now. With `KEEP = 0` it is not read |
| `out_vc` | the VC of the flit that is offered |
| `strayed` | one or more flits for a node that does not exist were dropped here |

- With `KEEP = 1`, offer flits for a VC with room. **Never let a flit for a full VC keep back a flit for another VC**: change or
  withdraw the offer. If blocks hold on to it, they can wait for each other for ever.
- Finish every packet you begin, without waiting for anything that you receive.
- To refuse a VC for a while, close it with `out_want`. Holding `out_ready` low stops all of them.
- A **packet** is one or more **flits** of `WIDTH` bits. **Every** flit carries the receiver in its lowest bits: x in the lowest
  `XW`, y in the next `YW`. `XW` is the number of bits needed for `COLS`, at least 1, also when there is one column; `YW` the
  same for `ROWS`. Node n stands at x = n % `COLS`, y = n / `COLS`. `WIDTH` must be at least `XW + YW`.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `COLS`, `ROWS` | 4, 4 | size of the grid |
| `WIDTH` | 32 | bits in a flit |
| `VCS` | 2 | virtual channels for each link |
| `SLOTS` | 4 | waiting slots for each VC. For one stream at full speed on one VC: 4, and with `WIRE` of 1 or more 3 + 2 x `WIRE` |
| `KEEP` | 0 | 0 carries the most, but packets may overtake each other. 1 keeps the order on each VC and lets you separate kinds of traffic |
| `WIRE` | 0 | extra clocks on every link |

**Tools.** Verilator 5 and the Yosys of the OSS CAD Suite read these files (tried: 5.051 and 0.68). Much older versions of Yosys do not.

**Requests and replies.** If a block takes no new request before its reply is sent, use `KEEP = 1`, with one VC for requests and
another for replies. Always take replies. Close the VC for requests with `out_want` while you owe a reply. Send a reply as soon
as `in_room` shows room for it, also when a request of your own is waiting or half sent. With everything on one road, such
blocks can wait for each other for ever.

## What is checked

1 January 2027: `check.sh full` passes 36 of 36. `check.sh quick` is 16 of them. One of the checks plants failures in the scripts
themselves, to see that they notice ([stops.sh](test/stops.sh)).

**Formal checks** ([formal](formal)). They hold from reset for all time, for any neighbour that keeps the credit rules, at these sizes:

| Router: ports, VCs, slots | Mode |
| --- | --- |
| 5, 2, 4: the router of a node | `KEEP` 0 and 1 |
| 4, 2, 2 | `KEEP` 0 and 1 |
| 2, 3, 2 | `KEEP` 1 |
| 2, 2, 2 | `KEEP` 0, with and without the path that skips the slots |
| 3, 2, 3 and 2, 3, 3 and 3, 1, 1 | `KEEP` 0 |

Entry and exit: 2 VCs with 2 slots, and 3 VCs with 3 slots, both modes.

1. A flit is never sent without a free slot at the other end.
2. Every flit comes out once, at its own output, unchanged.
3. The flits of a packet stay in order and are never mixed with others on their VC.
4. Turns are fair: a queue that could send loses to at most (number of queues - 1) others before its turn.
5. An output never idles while a flit could use it.
6. What the exit offers to a block stays offered until it is taken (with `KEEP = 1`: or until the block no longer wants that VC).

**The grid never stands still.** This is an argument in three steps; a solver checks the first two on the circuit.

1. Put all links in one order: the rows first, each direction in the order of travel, then the columns, and the exits last. The
   next link of a flit always comes later in that order, for every grid of up to 256 x 256 nodes ([route.sby](formal/route.sby)).
2. A router that has a flit and a free slot ahead sends, and every queue gets its turn (points 4 and 5 above).
3. So the exits empty, because your blocks take what they are offered. Then the links just before them can empty, and so on
   back to the first. No circle can form in which everyone waits for someone else.

It needs what the rules ask of your blocks: they take what they are offered, and they finish every packet they begin.

**Synthesis** ([synth.sh](test/synth.sh)). Yosys turns whole grids into gates, without loops, latches or floating wires.

**Traffic** ([test](test)). Grids up to 8 x 8, both modes: six patterns at three loads, long packets, slow receivers, sudden resets,
receivers that do not exist, and blocks that hold back requests until they have replied.

## What it costs

Cells of the open sky130 process (typical corner), 32-bit flits, aimed at 3 ns, before placing and wiring. Re-run with
`cost/area.sh <cells.lib>`.

| Part | Area in square micrometres | Slowest path |
| --- | --- | --- |
| router, 4 slots | 100,221 | 3.00 ns |
| router, 8 slots | 157,566 | 3.00 ns |
| whole node, 4 slots | 110,199 | 3.02 ns: misses the aim |
| whole node, 8 slots | 192,892 | 3.13 ns: misses the aim |

## How fast it is

A 4 x 4 grid, 2 VCs, 4 slots, average of three seeds. Re-run with `cost/speed.sh`. Delay is the average in clocks from the moment a packet
is offered. Load is what each node offers for each clock; "carried" is what arrived.

| Traffic | Load | `KEEP = 0`: carried, delay | `KEEP = 1`: carried, delay |
| --- | --- | --- | --- |
| any node to any other node | 10% | 10.0%, 9.7 | 10.0%, 9.5 |
| any node to any other node | 40% | 39.9%, 16.7 | 39.9%, 16.5 |
| any node to any other node | 90% | 62.4%, overloaded | 60.4%, overloaded |
| one packet in four to the same node | 10% | 10.0%, 10.7 | 10.0%, 9.9 |
| one packet in four to the same node | 40% | 23.4%, overloaded | 23.5%, overloaded |

Overloaded means that more is offered than can arrive, so queues, and with them the delay, grow for as long as it lasts. In the
last row one exit is the limit: a node can take one flit in each clock, whatever the network does.

## Limits

- No chip, FPGA or layout yet. Area and speed will change with wiring.
- The formal checks cover the sizes above. Larger routers, and the wiring of the grid as a whole, are tested with traffic only.
- The formal checks use flits of 4 bits, of which two mark the flits being followed. For wider flits, [data.sh](formal/data.sh)
  checks on the wiring that each data bit can only ever reach the same bit on the way out, and steers nothing.
- Turns are fair for each queue, not for each sender. Near a busy node, close senders get more than distant ones.
- Wires are trusted. A flit that is damaged between two routers is not noticed.
- The parts (routers, credits, virtual channels) are long known. The value is in a small, readable, checked circuit.
