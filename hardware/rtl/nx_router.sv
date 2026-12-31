// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 SILICONA (Pty) Ltd. NEXLINK, an open on-chip network by SILICONA.
//
// nx_router: the crossing where packets change direction.
//
// Words used here
//   flit     one word on the wires. A packet is one or more flits; the last one has "tail" set.
//   VC       virtual channel. The VCs of a link share its wires but have their own waiting slots, so a packet that has to
//            wait on one VC does not block the packets on another.
//   credit   the right to send one flit. A sender starts with DEPTH credits for each VC, spends one for each flit, and gets
//            it back when the slot at the other end is free again. So a flit always finds a free slot.
//
// What it does
//   A flit leaves one clock after it arrives if nothing is in its way (PASS = 1), else it waits in its slot. Each output
//   serves the queue that it served longest ago, so every queue gets its turn. All outputs come straight from registers.
//
//   KEEP = 0  a packet takes any free VC of the next link. This carries the most, but two packets with the same sender and
//             receiver may overtake each other.
//   KEEP = 1  a packet stays on the VC it came on. Packets on one VC keep their order all the way, and one kind of traffic
//             (say requests) on one VC never blocks another kind (say replies) on another.
//
// Rules for the neighbours
//   Send only with a credit. in_vc must be below VCS and in_to below PORTS. Keep in_to the same for every flit of a packet. Finish a packet before starting another on
//   the same VC. Give one credit back for every flit received, when its slot is free.
`default_nettype none
module nx_router #(
    parameter int PORTS = 5, VCS = 2, DEPTH = 4, WIDTH = 32, PASS = 1, KEEP = 0,
    localparam int PW = $clog2(PORTS),
    localparam int VW = VCS > 1 ? $clog2(VCS) : 1
) (
    input  wire                         clk, rst,
    // from the neighbours, and the credits that go back to them
    input  wire  [PORTS-1:0]            in_valid,
    input  wire  [PORTS-1:0][VW-1:0]    in_vc,
    input  wire  [PORTS-1:0]            in_tail,
    input  wire  [PORTS-1:0][PW-1:0]    in_to,        // the output that this flit wants
    input  wire  [PORTS-1:0][WIDTH-1:0] in_data,
    output logic [PORTS-1:0]            in_cr,
    output logic [PORTS-1:0][VW-1:0]    in_cr_vc,
    // to the neighbours, and the credits that come back from them
    output logic [PORTS-1:0]            out_valid,
    output logic [PORTS-1:0][VW-1:0]    out_vc,
    output logic [PORTS-1:0]            out_tail,
    output logic [PORTS-1:0][WIDTH-1:0] out_data,
    input  wire  [PORTS-1:0]            out_cr,
    input  wire  [PORTS-1:0][VW-1:0]    out_cr_vc
);
    generate
        if (PORTS < 2 || DEPTH < 1 || VCS < 1) begin : g_bad
            $error("nx_router needs 2 ports, 1 VC and 1 slot or more");
        end
    endgenerate

    localparam int N  = PORTS * VCS;                  // queues: number p * VCS + v belongs to port p, VC v
    localparam int QW = $clog2(N), AW = DEPTH > 1 ? $clog2(DEPTH) : 1, CW = $clog2(DEPTH + 1);

    // ---- the queues --------------------------------------------------------------------------------------------------
    logic [N-1:0][DEPTH-1:0][WIDTH+PW:0] mem;         // {tail, output, data}
    logic [N-1:0][AW-1:0]    rd, wr;
    logic [N-1:0][CW-1:0]    len;                     // flits waiting
    logic [N-1:0]            here;                    // a flit arrives for this queue now
    logic [N-1:0]            ready, f_tail;           // the flit at the front
    logic [N-1:0][PW-1:0]    f_to;
    logic [N-1:0][WIDTH-1:0] f_data;
    logic [N-1:0]            pop;                     // the front flit leaves now

    always_comb
        for (int p = 0; p < PORTS; p++) for (int v = 0; v < VCS; v++) begin
            here[p*VCS+v]  = in_valid[p] && in_vc[p] == VW'(v);
            ready[p*VCS+v] = len[p*VCS+v] != '0 || (PASS != 0 && here[p*VCS+v]);
            // if the queue is empty, the flit that arrives now is at the front already
            {f_tail[p*VCS+v], f_to[p*VCS+v], f_data[p*VCS+v]} =
                PASS != 0 && len[p*VCS+v] == '0 ? {in_tail[p], in_to[p], in_data[p]} : mem[p*VCS+v][rd[p*VCS+v]];
        end

    // ---- who may leave, and who does ---------------------------------------------------------------------------------
    logic [N-1:0]                    has_vc;          // the packet of this queue holds a VC of the next link ...
    logic [N-1:0][VW-1:0]            its_vc;          // ... this one
    logic [PORTS-1:0][VCS-1:0]       taken;           // that VC of the next link is held by some packet
    logic [PORTS-1:0][VCS-1:0][CW-1:0] cred;          // credits for the next link
    logic [PORTS-1:0][N-1:0][N-1:0]  older;           // older[o][a][b]: output o served queue a longer ago than b
    logic [PORTS-1:0][N-1:0]         can, win;
    logic [PORTS-1:0]                vc_free, go;
    logic [PORTS-1:0][VW-1:0]        vc_pick, go_vc;
    logic [PORTS-1:0][QW-1:0]        go_q;

    for (genvar o = 0; o < PORTS; o++) begin : g_out
        always_comb begin
            // a VC for a new packet: the lowest one that is free and has a credit
            vc_free[o] = 1'b0;
            vc_pick[o] = '0;
            for (int v = VCS - 1; v >= 0; v--)
                if (!taken[o][v] && cred[o][v] != '0) begin
                    vc_free[o] = 1'b1;
                    vc_pick[o] = VW'(v);
                end
            // who can leave through this output now
            for (int q = 0; q < N; q++)
                can[o][q] = ready[q] && f_to[q] == PW'(o)
                    && (has_vc[q] ? cred[o][its_vc[q]] != '0 :
                        KEEP != 0 ? !taken[o][q % VCS] && cred[o][q % VCS] != '0 :
                                    vc_free[o]);
            // the one that was served longest ago wins
            for (int q = 0; q < N; q++) begin
                win[o][q] = can[o][q];
                for (int r = 0; r < N; r++)
                    if (r != q && can[o][r] && older[o][r][q]) win[o][q] = 1'b0;
            end
        end
    end

    always_comb begin
        pop = '0;
        for (int o = 0; o < PORTS; o++) begin
            go[o]   = |win[o];
            go_q[o] = '0;
            for (int q = 0; q < N; q++) if (win[o][q]) go_q[o] |= QW'(q);
            go_vc[o] = has_vc[go_q[o]] ? its_vc[go_q[o]] : KEEP != 0 ? VW'(int'(go_q[o]) % VCS) : vc_pick[o];
            pop |= win[o];
        end
    end

    // ---- credits that go back: one for each port and clock, the VCs take turns ---------------------------------------
    logic [N-1:0][CW-1:0]     owed;                   // credits not given back yet
    logic [N-1:0]             send_cr;
    logic [PORTS-1:0][VW-1:0] vc_turn;

    always_comb begin
        send_cr = '0;
        for (int p = 0; p < PORTS; p++) begin : wire_back
            logic done;
            done = 1'b0;
            for (int k = 0; k < VCS; k++) begin
                int q;
                q = p * VCS + (int'(vc_turn[p]) + k) % VCS;
                if (!done && (owed[q] != '0 || pop[q])) begin
                    send_cr[q] = 1'b1;
                    done = 1'b1;
                end
            end
        end
    end

    // ---- registers ---------------------------------------------------------------------------------------------------
    always_ff @(posedge clk) begin                    // data needs no reset
        for (int p = 0; p < PORTS; p++) for (int v = 0; v < VCS; v++) for (int i = 0; i < DEPTH; i++)
            if (here[p*VCS+v] && int'(wr[p*VCS+v]) == i) mem[p*VCS+v][i] <= {in_tail[p], in_to[p], in_data[p]};
        for (int o = 0; o < PORTS; o++) begin
            out_vc[o]   <= go_vc[o];
            out_tail[o] <= f_tail[go_q[o]];
            out_data[o] <= f_data[go_q[o]];
            if (go[o] && !has_vc[go_q[o]]) its_vc[go_q[o]] <= go_vc[o];
            in_cr_vc[o] <= '0;
            for (int v = 0; v < VCS; v++) if (send_cr[o*VCS+v]) in_cr_vc[o] <= VW'(v);
        end
    end

    always_ff @(posedge clk)
        if (rst) begin
            rd <= '0; wr <= '0; len <= '0; owed <= '0; has_vc <= '0; taken <= '0; vc_turn <= '0;
            out_valid <= '0; in_cr <= '0;
            for (int o = 0; o < PORTS; o++) begin
                for (int v = 0; v < VCS; v++) cred[o][v] <= CW'(DEPTH);
                for (int a = 0; a < N; a++) for (int b = 0; b < N; b++) older[o][a][b] <= a < b;
            end
        end else begin
            out_valid <= go;
            for (int q = 0; q < N; q++) begin
                len[q]  <= len[q] + CW'(here[q]) - CW'(pop[q]);
                owed[q] <= owed[q] + CW'(pop[q]) - CW'(send_cr[q]);
                if (here[q]) wr[q] <= int'(wr[q]) == DEPTH - 1 ? '0 : wr[q] + AW'(1);
                if (pop[q]) begin
                    rd[q]     <= int'(rd[q]) == DEPTH - 1 ? '0 : rd[q] + AW'(1);
                    has_vc[q] <= !f_tail[q];
                end
            end
            for (int p = 0; p < PORTS; p++) begin
                in_cr[p] <= |send_cr[p*VCS +: VCS];
                vc_turn[p] <= int'(vc_turn[p]) == VCS - 1 ? '0 : vc_turn[p] + VW'(1);
                for (int v = 0; v < VCS; v++) begin
                    if (go[p] && go_vc[p] == VW'(v)) taken[p][v] <= !f_tail[go_q[p]];
                    cred[p][v] <= cred[p][v] + CW'(out_cr[p] && out_cr_vc[p] == VW'(v))
                                             - CW'(go[p] && go_vc[p] == VW'(v));
                end
                // the winner becomes the one that was served last
                for (int a = 0; a < N; a++) for (int b = 0; b < N; b++)
                    if (win[p][a]) older[p][a][b] <= 1'b0;
                    else if (win[p][b] && a != b) older[p][a][b] <= 1'b1;
            end
        end

`ifdef NX_ROUTER_CHECK
`include "nx_router_check.svh"
`endif
endmodule
`default_nettype wire
