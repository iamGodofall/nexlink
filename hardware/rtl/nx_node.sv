// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 SILICONA (Pty) Ltd. NEXLINK, an open on-chip network by SILICONA.
//
// nx_node: one place in the grid. A router, with an entry where your block sends and an exit where it receives.
//
// Your block sees two ordinary valid/ready streams. Every flit of a packet carries the number of the receiving node in its
// lowest bits: x in the lowest XW bits, y above it. The rest of the flit is yours.
//
// Rules for your block
//   - With KEEP = 0: once in_valid is up, keep it and the flit unchanged until in_ready. You send and receive one whole packet
//     at a time, and packets may overtake each other.
//   - With KEEP = 1 you name a VC with every flit (in_vc, always below VCS). Packets with the same sender, receiver and VC
//     arrive in the order they were sent. Packets on different VCs may be mixed flit by flit, at both ends. in_room says into
//     which VCs a flit can go now. Offer a flit for a VC with room. NEVER LET A FLIT FOR A FULL VC KEEP BACK A FLIT FOR ANOTHER:
//     an offer that is not taken may be changed or withdrawn. If you hold on to it instead, two blocks can wait for each other for ever.
//   - out_vc tells the packets apart, and out_want says from which VCs you will take flits now. To refuse a VC for a while, close
//     it with out_want, not with out_ready: that one stops them all.
//   - Finish every packet you begin, without waiting for anything that you receive.
//   - Take what is offered to you sooner or later, whatever you are waiting for yourself. If you cannot (you take no new
//     request before your reply is sent), use KEEP = 1 with a VC for requests and a VC for replies. Always take replies, and
//     send a reply that has room also when a request is waiting or half sent.
`default_nettype none

// First along the row, then along the column. A packet never turns back from a column into a row, so the links can never
// wait for each other in a circle.
module nx_route_xy #(parameter int XW = 2, YW = 2) (
    input  wire [XW-1:0] x, input wire [YW-1:0] y,
    input  wire [XW-1:0] to_x, input wire [YW-1:0] to_y,
    output logic [2:0]   port                         // 0 here, 1 east, 2 west, 3 north, 4 south
);
    always_comb
        if      (to_x > x) port = 3'd1;
        else if (to_x < x) port = 3'd2;
        else if (to_y > y) port = 3'd3;
        else if (to_y < y) port = 3'd4;
        else               port = 3'd0;
endmodule

// The entry turns valid/ready into the credit conversation with the router.
module nx_entry #(
    parameter int VCS = 2, SLOTS = 4, WIDTH = 32, KEEP = 0,
    localparam int VW = VCS > 1 ? $clog2(VCS) : 1
) (
    input  wire  clk, rst,
    input  wire  valid, output logic ready, input wire tail, input wire [WIDTH-1:0] data, input wire [VW-1:0] on,
    output logic [VCS-1:0] room,
    output logic o_valid, output logic [VW-1:0] o_vc, output logic o_tail, output logic [WIDTH-1:0] o_data,
    input  wire  cr, input wire [VW-1:0] cr_vc
);
    localparam int CW = $clog2(SLOTS + 1);
    logic [VCS-1:0][CW-1:0] cred;
    logic                   in_packet;
    logic [VW-1:0]          vc, best, use_vc;

    always_comb begin
        best = '0;
        for (int v = 1; v < VCS; v++) if (cred[v] > cred[best]) best = VW'(v);
    end
    // a new packet takes the VC with the most credits; with KEEP the block names the VC of every flit
    assign use_vc = KEEP != 0 ? on : in_packet ? vc : best;
    always_comb begin                                 // a VC number that does not exist has no room
        ready = 1'b0;
        for (int v = 0; v < VCS; v++) begin
            room[v] = cred[v] != '0 && !rst;
            if (use_vc == VW'(v) && room[v]) ready = 1'b1;
        end
    end
    wire   go     = valid && ready;

    always_ff @(posedge clk) begin
        o_vc   <= use_vc;
        o_tail <= tail;
        o_data <= data;
        if (rst) begin
            o_valid <= 1'b0; in_packet <= 1'b0; vc <= '0;
            for (int v = 0; v < VCS; v++) cred[v] <= CW'(SLOTS);
        end else begin
            o_valid <= go;
            if (go) begin in_packet <= !tail; vc <= use_vc; end
            for (int v = 0; v < VCS; v++)
                cred[v] <= cred[v] + CW'(cr && cr_vc == VW'(v)) - CW'(go && use_vc == VW'(v));
        end
    end
endmodule

// The exit keeps what the router sends until the block takes it. What it offers stays offered until it is taken, or
// (with KEEP) until the block no longer wants that VC.
module nx_exit #(
    parameter int VCS = 2, SLOTS = 4, WIDTH = 32, KEEP = 0,
    localparam int VW = VCS > 1 ? $clog2(VCS) : 1
) (
    input  wire  clk, rst,
    input  wire  i_valid, input wire [VW-1:0] i_vc, input wire i_tail, input wire [WIDTH-1:0] i_data,
    output logic cr, output logic [VW-1:0] cr_vc,
    output wire  valid, input wire ready, output logic tail, output logic [WIDTH-1:0] data,
    input  wire  [VCS-1:0] want, output wire [VW-1:0] on
);
    localparam int AW = SLOTS > 1 ? $clog2(SLOTS) : 1, CW = $clog2(SLOTS + 1);
    logic [VCS-1:0][SLOTS-1:0][WIDTH:0] mem;          // {tail, data}
    logic [VCS-1:0][AW-1:0] rd, wr;
    logic [VCS-1:0][CW-1:0] n;
    logic                   in_packet;
    logic [VW-1:0]          cur, sel;

    always_comb begin
        sel = cur;
        if (KEEP != 0) begin                          // stay with a VC while it can go on, else let another one pass
            if (!in_packet || n[cur] == '0 || !want[cur])
                for (int k = VCS; k >= 1; k--)
                    if (n[(int'(cur) + k) % VCS] != '0 && want[(int'(cur) + k) % VCS]) sel = VW'((int'(cur) + k) % VCS);
        end else if (!in_packet)                      // finish a packet before starting the next one
            for (int k = VCS; k >= 1; k--)
                if (n[(int'(cur) + k) % VCS] != '0) sel = VW'((int'(cur) + k) % VCS);
    end
    assign on           = sel;
    assign valid        = n[sel] != '0 && !rst && (KEEP == 0 || want[sel]);
    always_comb begin                                 // the front flit of that VC
        {tail, data} = '0;
        for (int v = 0; v < VCS; v++) for (int i = 0; i < SLOTS; i++)
            if (int'(sel) == v && int'(rd[v]) == i) {tail, data} |= mem[v][i];
    end
    wire   go           = valid && ready;

    always_ff @(posedge clk) begin
        for (int v = 0; v < VCS; v++) for (int i = 0; i < SLOTS; i++)
            if (i_valid && int'(i_vc) == v && int'(wr[v]) == i) mem[v][i] <= {i_tail, i_data};
        cr_vc <= sel;
        if (rst) begin
            rd <= '0; wr <= '0; n <= '0; in_packet <= 1'b0; cur <= '0; cr <= 1'b0;
        end else begin
            cr <= go;
            if (valid) begin in_packet <= !(ready && tail); cur <= sel; end
            for (int v = 0; v < VCS; v++) begin
                n[v] <= n[v] + CW'(i_valid && i_vc == VW'(v)) - CW'(go && sel == VW'(v));
                if (go && sel == VW'(v))       rd[v] <= int'(rd[v]) == SLOTS - 1 ? '0 : rd[v] + AW'(1);
                if (i_valid && i_vc == VW'(v)) wr[v] <= int'(wr[v]) == SLOTS - 1 ? '0 : wr[v] + AW'(1);
            end
        end
    end
endmodule

// x and y say where the node stands. The neighbours are 1 east, 2 west, 3 north, 4 south. On a link, f is what goes with
// the flits, {valid, vc, tail, data}, and b is the credit that comes back, {credit, vc}.
module nx_node #(
    parameter int XW = 2, YW = 2, VCS = 2, SLOTS = 4, WIDTH = 32, KEEP = 0,
    localparam int VW = VCS > 1 ? $clog2(VCS) : 1,
    localparam int FB = 2 + VW + WIDTH, BB = 1 + VW
) (
    input  wire clk, rst, input wire [XW-1:0] x, input wire [YW-1:0] y,
    input  wire [4:1][FB-1:0] fi, output wire [4:1][FB-1:0] fo,
    input  wire [4:1][BB-1:0] bi, output wire [4:1][BB-1:0] bo,
    // your block sends
    input  wire in_valid, output wire in_ready, input wire in_tail, input wire [WIDTH-1:0] in_data, input wire [VW-1:0] in_vc,
    output wire [VCS-1:0] in_room,
    // and receives
    output wire out_valid, input wire out_ready, output wire out_tail, output wire [WIDTH-1:0] out_data,
    input  wire [VCS-1:0] out_want, output wire [VW-1:0] out_vc
);
    generate
        if (WIDTH < XW + YW) begin : g_narrow
            $error("a flit must hold the number of the receiver: WIDTH >= XW + YW");
        end
    endgenerate
    localparam int P = 5;
    logic [P-1:0]            v, t, cr, ov, ot, oc;
    logic [P-1:0][VW-1:0]    vc, cv, ovc, ocv;
    logic [P-1:0][2:0]       to;
    logic [P-1:0][WIDTH-1:0] d, od;

    for (genvar p = 0; p < P; p++) begin : port
        nx_route_xy #(.XW(XW), .YW(YW)) route (.x, .y, .to_x(d[p][XW-1:0]), .to_y(d[p][XW+:YW]), .port(to[p]));
        if (p > 0) begin : g_side
            assign {v[p], vc[p], t[p], d[p]} = fi[p];
            assign fo[p]                     = {ov[p], ovc[p], ot[p], od[p]};
            assign bo[p]                     = {cr[p], cv[p]};
            assign {oc[p], ocv[p]}           = bi[p];
        end
    end
    nx_router #(.PORTS(P), .VCS(VCS), .DEPTH(SLOTS), .WIDTH(WIDTH), .KEEP(KEEP)) router (
        .clk, .rst,
        .in_valid(v), .in_vc(vc), .in_tail(t), .in_to(to), .in_data(d), .in_cr(cr), .in_cr_vc(cv),
        .out_valid(ov), .out_vc(ovc), .out_tail(ot), .out_data(od), .out_cr(oc), .out_cr_vc(ocv));
    nx_entry #(.VCS(VCS), .SLOTS(SLOTS), .WIDTH(WIDTH), .KEEP(KEEP)) entry (
        .clk, .rst, .valid(in_valid), .ready(in_ready), .tail(in_tail), .data(in_data), .on(in_vc), .room(in_room),
        .o_valid(v[0]), .o_vc(vc[0]), .o_tail(t[0]), .o_data(d[0]), .cr(cr[0]), .cr_vc(cv[0]));
    nx_exit #(.VCS(VCS), .SLOTS(SLOTS), .WIDTH(WIDTH), .KEEP(KEEP)) exit (
        .clk, .rst, .i_valid(ov[0]), .i_vc(ovc[0]), .i_tail(ot[0]), .i_data(od[0]), .cr(oc[0]), .cr_vc(ocv[0]),
        .valid(out_valid), .ready(out_ready), .tail(out_tail), .data(out_data), .want(out_want), .on(out_vc));
endmodule
`default_nettype wire
