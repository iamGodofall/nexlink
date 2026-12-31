// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 SILICONA (Pty) Ltd. NEXLINK, an open on-chip network by SILICONA.
//
// The formal checks of nx_router, read inside the module (router.sby runs them). WIDTH must be 3 or more: bits 1:0 of the data mark the
// two watched flits, the rest carries any payload.
//
// PROMISES (P) are what a neighbour can rely on. FACTS (F) are what is always true inside; they carry the promises from
// one clock to the next, so that a proof over one step holds for all time. The neighbours are free to do anything that
// the credit rules allow.

logic up = 1'b0;                                                    // after reset
always_ff @(posedge clk) up <= 1'b1;
always_comb if (!up) assume (rst);

// ---- the neighbours' books --------------------------------------------------------------------------------------------
logic [N-1:0][CW-1:0] n_cred;                                       // sender: credits it holds
logic [N-1:0]         n_mid;                                        // sender: a packet is under way ...
logic [N-1:0][PW-1:0] n_to;                                         // ... to this output
logic [PORTS-1:0][VCS-1:0][CW-1:0] r_room;                          // receiver: flits it has not given a credit for yet
always_comb for (int p = 0; p < PORTS; p++) begin
    assume ((!in_valid[p] || (int'(in_vc[p]) < VCS && int'(in_to[p]) < PORTS)) && (!out_cr[p] || int'(out_cr_vc[p]) < VCS));
    if (!rst) begin
        if (out_cr[p]) assume (r_room[p][out_cr_vc[p]] != '0 || (out_valid[p] && out_vc[p] == out_cr_vc[p]));
        for (int v = 0; v < VCS; v++) if (here[p*VCS+v]) begin
            assume (n_cred[p*VCS+v] != '0 || (in_cr[p] && in_cr_vc[p] == VW'(v)));
            assume (!n_mid[p*VCS+v] || in_to[p] == n_to[p*VCS+v]);
        end
    end
end
always_ff @(posedge clk) for (int p = 0; p < PORTS; p++) for (int v = 0; v < VCS; v++)
    if (rst) begin n_cred[p*VCS+v] <= CW'(DEPTH); n_mid[p*VCS+v] <= 1'b0; n_to[p*VCS+v] <= '0; r_room[p][v] <= '0; end
    else begin
        n_cred[p*VCS+v] <= n_cred[p*VCS+v] + CW'(in_cr[p] && in_cr_vc[p] == VW'(v)) - CW'(here[p*VCS+v]);
        if (here[p*VCS+v]) begin n_mid[p*VCS+v] <= !in_tail[p]; n_to[p*VCS+v] <= in_to[p]; end
        r_room[p][v] <= r_room[p][v] + CW'(out_valid[p] && out_vc[p] == VW'(v)) - CW'(out_cr[p] && out_cr_vc[p] == VW'(v));
    end

logic [PORTS-1:0][VCS-1:0] r_mid;                                    // receiver: a packet is open on this VC
always_ff @(posedge clk) for (int p = 0; p < PORTS; p++) for (int v = 0; v < VCS; v++)
    if (rst) r_mid[p][v] <= 1'b0; else if (out_valid[p] && out_vc[p] == VW'(v)) r_mid[p][v] <= !out_tail[p];
// ---- a queue seen by age: place 0 is the front -----------------------------------------------------------------------
logic [N-1:0][DEPTH-1:0][AW-1:0]    at;
logic [N-1:0][DEPTH-1:0]            in_use, a_t;                     // in use; tail
logic [N-1:0][DEPTH-1:0][PW-1:0]    a_o;                             // output
logic [N-1:0][DEPTH-1:0][WIDTH-1:0] a_w;                             // data
logic [N-1:0][DEPTH-1:0][1:0]       a_d;                             // the mark in the data
(* anyconst *) logic [WIDTH-1:2]    pay;                             // the payload of flit A
logic [N-1:0][PW-1:0] g_to;                                         // where the packet at the front goes
always_comb for (int q = 0; q < N; q++) for (int i = 0; i < DEPTH; i++) begin
    at[q][i] = int'(rd[q]) + i >= DEPTH ? AW'(int'(rd[q]) + i - DEPTH) : AW'(int'(rd[q]) + i);
    in_use[q][i] = i < int'(len[q]);
    {a_t[q][i], a_o[q][i], a_w[q][i]} = mem[q][at[q][i]]; a_d[q][i] = a_w[q][i][1:0];
end
always_ff @(posedge clk) for (int q = 0; q < N; q++) if (pop[q]) g_to[q] <= f_to[q];
logic [PORTS-1:0][VCS-1:0] owned;                                   // VCs of the next links that a queue says it has
always_comb begin
    owned = '0;
    for (int q = 0; q < N; q++) for (int o = 0; o < PORTS; o++) for (int v = 0; v < VCS; v++)
        if (has_vc[q] && int'(g_to[q]) == o && int'(its_vc[q]) == v) owned[o][v] = 1'b1;
end

// ---- two flits, chosen by the solver ----------------------------------------------------------------------------------
// Flit A is any flit of any sender. If its packet goes on, flit B is the next flit of that sender on that VC. A carries
// the data 1, B the data 2, all others 0: the router cannot know which flits are being watched. The promise is order within
// a packet; packets on different VCs may overtake each other.
(* anyconst *) logic [QW-1:0] wq; (* anyseq *) logic mark;
logic a_in, a_out, a_tail, b_in, b_out, b_tail; logic [PW-1:0] a_to; logic [VW-1:0] a_vc;
always_comb begin
    assume (int'(wq) < N);
    for (int p = 0; p < PORTS; p++) if (in_valid[p])
        assume (in_data[p][1:0] == (!here[wq] || int'(wq) / VCS != p ? 2'd0 : !a_in ? {1'b0, mark} : !a_tail && !b_in ? 2'd2 : 2'd0));
end
always_comb for (int p = 0; p < PORTS; p++) if (in_valid[p] && in_data[p][1:0] == 2'd1) assume (in_data[p][WIDTH-1:2] == pay);
always_ff @(posedge clk)
    if (rst) begin a_in <= 0; a_out <= 0; a_tail <= 0; b_in <= 0; b_out <= 0; b_tail <= 0; a_to <= '0; a_vc <= '0; end
    else for (int p = 0; p < PORTS; p++) begin
        if (in_valid[p] && in_data[p][1:0] == 2'd1) begin a_in <= 1; a_tail <= in_tail[p]; a_to <= in_to[p]; end
        if (in_valid[p] && in_data[p][1:0] == 2'd2) begin b_in <= 1; b_tail <= in_tail[p]; end
        if (out_valid[p] && out_data[p][1:0] == 2'd1) begin a_out <= 1; a_vc <= out_vc[p]; end
        if (out_valid[p] && out_data[p][1:0] == 2'd2) b_out <= 1;
    end
logic [1:0] in_q, in_reg; logic [31:0] a_at, b_at;                  // where A and B are
always_comb begin
    in_q = '0; in_reg = '0; a_at = 0; b_at = 0;
    for (int i = 0; i < DEPTH; i++) begin
        if (in_use[wq][i] && a_d[wq][i] == 2'd1) begin in_q[0] = 1'b1; a_at = i; end
        if (in_use[wq][i] && a_d[wq][i] == 2'd2) begin in_q[1] = 1'b1; b_at = i; end
    end
    for (int o = 0; o < PORTS; o++) for (int k = 0; k < 2; k++) if (out_valid[o] && out_data[o][1:0] == 2'(k + 1)) in_reg[k] = 1'b1;
end
wire a_left = a_in && !in_q[0];                                     // A has left the queue
wire [VW-1:0] a_on = a_out ? a_vc : out_vc[a_to];                   // the VC it left on

// ---- turns --------------------------------------------------------------------------------------------------------------
(* anyconst *) logic [PW-1:0] wo; logic [QW:0] lost, passed;
always_comb begin
    assume (int'(wo) < PORTS);
    passed = '0;
    for (int r = 0; r < N; r++) if (r != int'(wq)) passed += (QW + 1)'(older[wo][wq][r]);
end
always_ff @(posedge clk)
    if (rst || win[wo][wq]) lost <= '0; else if (could[wq] && t_to[wq] == wo && go[wo]) lost <= lost + 1'b1;

// ---- progress -----------------------------------------------------------------------------------------------------------
logic [N-1:0][PW-1:0] t_to;                                         // where the front flit goes, by the checker's own reading
logic [N-1:0] could;                                                // the front flit has all it needs to leave
always_comb for (int q = 0; q < N; q++) begin
    could[q] = 1'b0; t_to[q] = len[q] != '0 ? a_o[q][0] : in_to[q / VCS];
    for (int o = 0; o < PORTS; o++) for (int v = 0; v < VCS; v++)
        if ((len[q] != '0 || (PASS != 0 && here[q])) && int'(t_to[q]) == o
            && int'(r_room[o][v]) + 32'(out_valid[o] && int'(out_vc[o]) == v) < DEPTH
            && (has_vc[q] ? int'(its_vc[q]) == v : !owned[o][v] && (KEEP == 0 || v == q % VCS))) could[q] = 1'b1;
end
logic [VW:0] kept_back;                                             // clocks that a credit owed to the watched queue waited
wire [31:0] v_turn = 32'(vc_turn[int'(wq) / VCS]), v_own = 32'(wq) % VCS;
wire [31:0] v_far  = v_own >= v_turn ? v_own - v_turn : v_own + VCS - v_turn;
always_ff @(posedge clk)
    if (rst || send_cr[wq] || owed[wq] == '0) kept_back <= '0;
    else kept_back <= kept_back + 1'b1;

always_comb if (up && !rst) begin
    // P6. An output never idles while a flit could leave through it, and nothing else ever leaves. (With KEEP, a packet
    //     that waits for its own VC could not leave.)
    for (int q = 0; q < N; q++) begin
        for (int o = 0; o < PORTS; o++) assert (can[o][q] == (could[q] && int'(t_to[q]) == o));
        if (could[q]) assert (go[t_to[q]]);
        if (pop[q]) assert (could[q]);
    end
    // P7. A credit that is owed goes back within VCS clocks.
    assert (int'(kept_back) < VCS);
    assert (kept_back == '0 || 32'(kept_back) + v_far < VCS);

    // P1. It never sends without a credit.
    for (int o = 0; o < PORTS; o++) if (out_valid[o]) assert (int'(r_room[o][out_vc[o]]) < DEPTH);
    // P2. Every flit comes out once, at its output, unchanged; until then it is inside.
    for (int o = 0; o < PORTS; o++) if (out_valid[o]) begin
        if (out_data[o][1:0] == 2'd1) begin
            assert (a_in && !a_out && int'(a_to) == o && out_tail[o] == a_tail);
            assert (out_data[o][WIDTH-1:2] == pay);
        end
        if (out_data[o][1:0] == 2'd2) assert (b_in && !b_out && int'(a_to) == o && out_tail[o] == b_tail);
        assert (out_data[o][1:0] != 2'd3);
    end
    assert ((in_q[0] || in_reg[0]) == (a_in && !a_out));
    assert ((in_q[1] || in_reg[1]) == (b_in && !b_out));
    // P3. After A, the next flit on that VC is B: in order, and no other packet in between.
    if (a_out && !a_tail && !b_out && out_valid[a_to] && out_vc[a_to] == a_vc) assert (out_data[a_to][1:0] == 2'd2);
    for (int o = 0; o < PORTS; o++) if (out_valid[o] && out_data[o][1:0] == 2'd2) assert (a_out && out_vc[o] == a_vc);
    // P3a. With KEEP a packet leaves on the VC it came on.
    if (KEEP != 0) for (int o = 0; o < PORTS; o++) if (out_valid[o] && (out_data[o][1:0] == 2'd1 || out_data[o][1:0] == 2'd2))
        assert (int'(out_vc[o]) == int'(wq) % VCS);
    // P4. Turns are fair: a queue whose front flit could go loses to at most N - 1 others before its turn. (Whether a VC
    //     with room ever comes free depends on the receiver, so this is no promise about time.)
    assert (int'(lost) < N);
    // P4a. One winner for each output.
    for (int o = 0; o < PORTS; o++) assert ((win[o] & (win[o] - 1'b1)) == '0);
    // P5. A flit that arrives finds room.
    for (int q = 0; q < N; q++) if (here[q]) assert (int'(len[q]) < DEPTH);

    // F1. slots and credits add up
    for (int p = 0; p < PORTS; p++) for (int v = 0; v < VCS; v++) begin
        assert (32'(len[p*VCS+v]) + 32'(owed[p*VCS+v]) + 32'(n_cred[p*VCS+v]) + 32'(in_cr[p] && in_cr_vc[p] == VW'(v)) == DEPTH);
        assert (32'(cred[p][v]) + 32'(r_room[p][v]) + 32'(out_valid[p] && out_vc[p] == VW'(v)) == DEPTH);
    end
    for (int p = 0; p < PORTS; p++) begin
        assert ((!in_cr[p] || int'(in_cr_vc[p]) < VCS) && (!out_valid[p] || int'(out_vc[p]) < VCS));
        assert (int'(vc_turn[p]) < VCS);
    end
    // F2. every queue is a row of whole packets
    for (int q = 0; q < N; q++) begin
        assert (int'(rd[q]) < DEPTH && int'(wr[q]) < DEPTH);
        assert ((int'(rd[q]) + int'(len[q])) % DEPTH == int'(wr[q]));
        for (int i = 0; i < DEPTH; i++) if (in_use[q][i]) begin
            assert (int'(a_o[q][i]) < PORTS && a_d[q][i] != 2'd3);
            if (i + 1 < DEPTH && in_use[q][(i + 1) % DEPTH] && !a_t[q][i]) assert (a_o[q][(i + 1) % DEPTH] == a_o[q][i]);
            if (i + 1 == int'(len[q])) assert (n_mid[q] == !a_t[q][i] && (a_t[q][i] || n_to[q] == a_o[q][i]));
            if (a_d[q][i] == 2'd1) begin
                assert (QW'(q) == wq && i == a_at && a_t[q][i] == a_tail && a_o[q][i] == a_to);
                assert (a_w[q][i][WIDTH-1:2] == pay);
            end
            if (a_d[q][i] == 2'd2) assert (QW'(q) == wq && i == b_at && a_t[q][i] == b_tail && a_o[q][i] == a_to);
        end
        if (len[q] != '0) assert (!has_vc[q] || g_to[q] == a_o[q][0]);
        else assert (n_mid[q] == has_vc[q] && (!n_mid[q] || n_to[q] == g_to[q]));
    // F3. a VC of the next link is taken by exactly one packet
        if (has_vc[q]) assert (int'(g_to[q]) < PORTS && int'(its_vc[q]) < VCS);
        if (KEEP != 0 && has_vc[q]) assert (int'(its_vc[q]) == q % VCS);
        for (int r = 0; r < q; r++) if (has_vc[q] && has_vc[r]) assert (g_to[q] != g_to[r] || its_vc[q] != its_vc[r]);
    end
    for (int o = 0; o < PORTS; o++) assert (taken[o] == owned[o]);
    for (int o = 0; o < PORTS; o++) for (int v = 0; v < VCS; v++)
        assert (taken[o][v] == (out_valid[o] && out_vc[o] == VW'(v) ? !out_tail[o] : r_mid[o][v]));
    // F4. "longest ago" is an order
    for (int o = 0; o < PORTS; o++) for (int a = 0; a < N; a++) for (int b = 0; b < N; b++) if (a != b) begin
        assert (older[o][a][b] != older[o][b][a]);
        for (int c = 0; c < N; c++) if (c != a && c != b && older[o][a][b] && older[o][b][c]) assert (older[o][a][c]);
    end
    assert (lost <= passed);
    // F5. where A and B are
    assert (!(in_q[0] && in_reg[0]) && !(in_q[1] && in_reg[1]) && (!a_out || a_in) && (!b_out || (b_in && a_out)));
    if (a_in) assert (int'(a_to) < PORTS);
    if (!a_in) assert (!b_in);
    if (b_in) assert (a_in && !a_tail);
    if (a_in && !a_tail && !b_in) assert (n_mid[wq] && n_to[wq] == a_to && (a_left ? len[wq] == '0 : 32'(len[wq]) == a_at + 1));
    if (in_q[0] && b_in) assert (in_q[1] && b_at == a_at + 1);
    if (a_left && !a_tail && (!b_in || in_q[1])) assert (has_vc[wq] && its_vc[wq] == a_on && g_to[wq] == a_to);
    if (a_left && in_q[1]) assert (b_at == 0);
    if (a_in && !a_out && a_left) assert (out_valid[a_to] && out_data[a_to][1:0] == 2'd1);
    if (b_in && !b_out && !in_q[1]) assert (a_out && out_valid[a_to] && out_data[a_to][1:0] == 2'd2 && out_vc[a_to] == a_vc);
end

// The interesting situations do occur.
always_comb if (up && !rst) begin
    cover (b_out); cover (int'(lost) == N - 1); cover (int'(len[wq]) == DEPTH && int'(len[0]) == DEPTH);
    cover (a_out && !b_in && !a_tail && int'(r_room[a_to][a_vc]) == DEPTH); cover (|(pop & here));
end
