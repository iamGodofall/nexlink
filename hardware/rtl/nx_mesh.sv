// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 SILICONA (Pty) Ltd. NEXLINK, an open on-chip network by SILICONA.
//
// nx_mesh: a grid of COLS x ROWS nodes, ready to use. Node number n stands at x = n % COLS, y = n / COLS.
//
//   VCS     virtual channels for each link         SLOTS   waiting slots for each VC
//   WIDTH   bits in a flit                         KEEP    1: packets stay on the VC that their sender names
//   WIRE    extra clocks on every link, for long wires
//
// See nx_node.sv for the rules at in_* and out_*. A packet for a node that does not exist (possible when COLS or ROWS is not
// a power of two) is dropped at the edge of the grid, and strayed says so.
`default_nettype none

// Everything one node says to the next, delayed by STAGES clocks.
module nx_wire #(parameter int BITS = 1, STAGES = 0) (
    input wire clk, rst, input wire [BITS-1:0] a, output wire [BITS-1:0] z
);
    generate
        if (STAGES == 0) begin : g_none
            assign z = a;
        end else begin : g_some
            logic [STAGES*BITS-1:0] r;
            always_ff @(posedge clk) if (rst) r <= '0; else r <= (STAGES * BITS)'({r, a});
            assign z = r[(STAGES-1)*BITS +: BITS];
        end
    endgenerate
endmodule

module nx_mesh #(
    parameter int COLS = 4, ROWS = 4, VCS = 2, SLOTS = 4, WIDTH = 32, KEEP = 0, WIRE = 0,
    localparam int NODES = COLS * ROWS,
    localparam int VW = VCS > 1 ? $clog2(VCS) : 1,
    localparam int XW = COLS > 1 ? $clog2(COLS) : 1, YW = ROWS > 1 ? $clog2(ROWS) : 1
) (
    input  wire                          clk, rst,
    input  wire  [NODES-1:0]             in_valid,
    output wire  [NODES-1:0]             in_ready,
    input  wire  [NODES-1:0]             in_tail,       // the last flit of a packet
    input  wire  [NODES-1:0][WIDTH-1:0]  in_data,       // bits XW+YW-1:0 of every flit: the receiver, y above x
    input  wire  [NODES-1:0][VW-1:0]     in_vc,         // only read with KEEP = 1
    output wire  [NODES-1:0][VCS-1:0]    in_room,       // the VCs into which a flit can go now
    output wire  [NODES-1:0]             out_valid,
    input  wire  [NODES-1:0]             out_ready,
    output wire  [NODES-1:0]             out_tail,
    output wire  [NODES-1:0][WIDTH-1:0]  out_data,
    input  wire  [NODES-1:0][VCS-1:0]    out_want,      // only read with KEEP = 1
    output wire  [NODES-1:0][VW-1:0]     out_vc,
    output wire  [NODES-1:0]             strayed        // one or more flits left the grid here: no such receiver
);
    generate
        if (COLS < 1 || ROWS < 1) begin : g_no_grid
            $error("a grid needs at least one column and one row");
        end
    endgenerate
    localparam int FB = 2 + VW + WIDTH, BB = 1 + VW;
    logic [NODES-1:0][4:1][FB-1:0] fo, fi;
    logic [NODES-1:0][4:1][BB-1:0] bo, bi;

    for (genvar n = 0; n < NODES; n++) begin : at
        localparam int X = n % COLS, Y = n / COLS;
        nx_node #(.XW(XW), .YW(YW), .VCS(VCS), .SLOTS(SLOTS), .WIDTH(WIDTH), .KEEP(KEEP)) node (
            .clk, .rst, .x(XW'(X)), .y(YW'(Y)), .fi(fi[n]), .fo(fo[n]), .bi(bi[n]), .bo(bo[n]),
            .in_valid(in_valid[n]), .in_ready(in_ready[n]), .in_tail(in_tail[n]), .in_data(in_data[n]), .in_vc(in_vc[n]), .in_room(in_room[n]),
            .out_valid(out_valid[n]), .out_ready(out_ready[n]), .out_tail(out_tail[n]), .out_data(out_data[n]),
            .out_want(out_want[n]), .out_vc(out_vc[n]));

        logic [4:1] off;
        assign strayed[n] = |off;
        for (genvar p = 1; p < 5; p++) begin : side
            // M: the neighbour on this side, or -1. My east side (1) hears its west side (2), and so on.
            localparam int M = p == 1 ? (X < COLS - 1 ? n + 1 : -1)
                             : p == 2 ? (X > 0 ? n - 1 : -1)
                             : p == 3 ? (Y < ROWS - 1 ? n + COLS : -1)
                             :          (Y > 0 ? n - COLS : -1);
            localparam int R = p == 1 ? 2 : p == 2 ? 1 : p == 3 ? 4 : 3;
            if (M >= 0) begin : g_link
                assign off[p] = 1'b0;
                nx_wire #(.BITS(FB), .STAGES(WIRE)) f (.clk, .rst, .a(fo[M][R]), .z(fi[n][p]));
                nx_wire #(.BITS(BB), .STAGES(WIRE)) b (.clk, .rst, .a(bo[M][R]), .z(bi[n][p]));
            end else begin : g_edge
                // the edge takes what comes and gives the credit back, so a wrong receiver blocks nobody
                assign fi[n][p] = '0;
                assign off[p]   = fo[n][p][FB-1];
                nx_wire #(.BITS(BB), .STAGES(1)) sink (.clk, .rst, .a(fo[n][p][FB-1 -: BB]), .z(bi[n][p]));
            end
        end
    end
endmodule
`default_nettype wire
