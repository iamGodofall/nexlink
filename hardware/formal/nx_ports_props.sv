// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 SILICONA (Pty) Ltd. NEXLINK, an open on-chip network by SILICONA.
//
// The promises of the entry and the exit of a node, for any neighbour that keeps the credit rules and any node. Two flits
// are followed, as in nx_router_check.svh: A (data 1) and the next flit on the same VC (data 2).
`default_nettype none
module nx_ports_props #(parameter int VCS = 2, D = 2, KEEP = 0, localparam int VW = VCS > 1 ? $clog2(VCS) : 1, CW = $clog2(D + 1), W = 4) (input wire clk);
    logic up = 1'b0; always_ff @(posedge clk) up <= 1'b1;
    wire rst = !up; (* anyconst *) logic [VW-1:0] wv; (* anyconst *) logic [W-3:0] pay;   // the rest of the data of A and B: any value
    // ---- the entry: the node offers anything; the router gives back credits for what it got
    (* anyseq *) logic ev, et, ecr, em; (* anyseq *) logic [VW-1:0] ecv, eon; logic er, ov, ot; logic [VCS-1:0] room; logic [VW-1:0] ovc; logic [W-1:0] ow; wire [1:0] od = ow[1:0];
    logic a_in, b_in, a_out, b_out, a_t; wire mine = KEEP == 0 || eon == wv;
    wire [1:0] ed = !mine ? 2'd0 : !a_in ? {1'b0, em} : !b_in ? 2'd2 : 2'd0;
    nx_entry #(.VCS(VCS), .SLOTS(D), .WIDTH(W), .KEEP(KEEP)) e (.clk, .rst, .valid(ev), .ready(er), .tail(et), .data({pay, ed}), .on(eon), .room(room), .o_valid(ov), .o_vc(ovc),
        .o_tail(ot), .o_data(ow), .cr(ecr), .cr_vc(ecv));
    logic [VCS-1:0][CW-1:0] far; logic mid; logic [VW-1:0] mid_vc;
    always_comb begin assume (int'(ecv) < VCS && int'(eon) < VCS && int'(wv) < VCS); if (rst) assume (!ecr); else if (ecr) assume (far[ecv] != '0 || (ov && ovc == ecv)); end
    always_ff @(posedge clk) if (rst) begin far <= '0; mid <= 1'b0; mid_vc <= '0; {a_in, b_in, a_out, b_out, a_t} <= '0; end else begin
        for (int v = 0; v < VCS; v++) far[v] <= far[v] + CW'(ov && int'(ovc) == v) - CW'(ecr && int'(ecv) == v);
        if (ov) begin mid <= !ot; mid_vc <= ovc; end
        if (ev && er && ed == 2'd1) begin a_in <= 1'b1; a_t <= et; end
        if (ev && er && ed == 2'd2) b_in <= 1'b1;
        if (ov && od == 2'd1) a_out <= 1'b1; if (ov && od == 2'd2) b_out <= 1'b1;
    end
    always_comb if (up) begin
        if (ov) assert (int'(far[ovc]) < D);                                     // never without a credit
        if (ov) assert (ow[W-1:2] == pay);                                       // the rest of the data is unchanged
        if (ov && mid && KEEP == 0) assert (ovc == mid_vc);                       // a packet stays on one VC
        if (ov && od != 2'd0 && KEEP != 0) assert (ovc == wv);                    // on the VC the node named
        for (int v = 0; v < VCS; v++)                                            // a VC has room whenever one of its slots is free,
            assert (room[v] == (int'(far[v]) + 32'(ov && int'(ovc) == v) < D));   // whatever happens on the others
        if (KEEP != 0) assert (er == room[eon]);                                 // and then a flit for it goes in
        if (ov && od == 2'd1) assert (a_in && !a_out && ot == a_t);
        if (ov && od == 2'd2) assert (b_in && a_out && !b_out);
        if (a_in && !a_out) assert (ov && od == 2'd1);                            // one clock, and out it is
        if (b_in && !b_out) assert (ov && od == 2'd2);
        if (KEEP == 0 && !(ov ? !ot : mid)) assert (er == (room != '0));         // a new packet goes in when any VC has room
        if (KEEP == 0 && (ov ? !ot : mid)) assert (er == room[ov ? ovc : mid_vc]);   // and goes on when its own VC has
    end
    // ---- the exit: the router sends anything it has credits for; the node takes when it likes
    (* anyseq *) logic iv, it, rdy, xm; (* anyseq *) logic [VW-1:0] ivc; (* anyseq *) logic [VCS-1:0] want; logic xc, xv, xt; logic [VW-1:0] xcv, xon; logic [W-1:0] xw; wire [1:0] xd = xw[1:0];
    logic xa_in, xb_in, xa_out, xb_out, xa_t; wire here = iv && ivc == wv;
    wire [1:0] id = !here ? 2'd0 : !xa_in ? {1'b0, xm} : !xb_in ? 2'd2 : 2'd0;
    nx_exit #(.VCS(VCS), .SLOTS(D), .WIDTH(W), .KEEP(KEEP)) x (.clk, .rst, .i_valid(iv), .i_vc(ivc), .i_tail(it), .i_data({pay, id}),
        .cr(xc), .cr_vc(xcv), .valid(xv), .ready(rdy), .tail(xt), .data(xw), .want, .on(xon));
    logic [VCS-1:0][CW-1:0] cred, stored; logic after_a, waited; logic [W:0] offer; logic x_mid; logic [VW-1:0] x_mid_vc; logic [VW-1:0] offer_on;
    always_comb begin assume (int'(ivc) < VCS); if (rst) assume (!iv); else if (iv) assume (cred[ivc] != '0 || (xc && xcv == ivc)); end
    always_ff @(posedge clk) if (rst) begin
        for (int v = 0; v < VCS; v++) cred[v] <= CW'(D); stored <= '0; {xa_in, xb_in, xa_out, xb_out, xa_t, after_a, waited, x_mid} <= '0; x_mid_vc <= '0; offer <= '0; offer_on <= '0;
    end else begin
        for (int v = 0; v < VCS; v++) begin
            cred[v]   <= cred[v] + CW'(xc && int'(xcv) == v) - CW'(iv && int'(ivc) == v);
            stored[v] <= stored[v] + CW'(iv && int'(ivc) == v) - CW'(xv && rdy && int'(xon) == v);
        end
        if (here && id == 2'd1) begin xa_in <= 1'b1; xa_t <= it; end
        if (here && id == 2'd2) xb_in <= 1'b1;
        if (xv && rdy && (KEEP == 0 || xon == wv)) after_a <= xd == 2'd1 && !xt;
        if (xv && rdy && xd == 2'd1) xa_out <= 1'b1; if (xv && rdy && xd == 2'd2) xb_out <= 1'b1;
        waited <= xv && !rdy; offer <= {xt, xw}; if (xv && rdy) begin x_mid <= !xt; x_mid_vc <= xon; end offer_on <= xon;
    end
    always_comb if (up) begin
        for (int v = 0; v < VCS; v++) assert (int'(cred[v]) + int'(stored[v]) + 32'(xc && int'(xcv) == v) == D);   // every slot is counted
        if (xv) assert (stored[xon] != '0 && (KEEP == 0 || want[xon]));           // only real flits, only from a VC the node wants
        if (xv && xd == 2'd1) assert (xa_in && !xa_out && xt == xa_t);
        if (xv && xd == 2'd2) assert (xb_in && xa_out && !xb_out);
        if (after_a && xv && (KEEP == 0 || xon == wv)) assert (xd == 2'd2);       // whole packets, in order
        if (waited && (KEEP == 0 || want[offer_on])) assert (xv && {xt, xw} == offer && xon == offer_on);      // an offer stays
        for (int v = 0; v < VCS; v++) if (KEEP != 0 && stored[v] != '0 && want[v]) assert (xv);     // no VC locks another out
        if (xv) assert (xw[W-1:2] == pay);
        if (KEEP == 0 && x_mid && xv) assert (xon == x_mid_vc);                   // one packet at a time
        if (KEEP == 0 && (x_mid ? stored[x_mid_vc] != '0 : stored != '0)) assert (xv);   // it offers a flit whenever it can
        cover (xb_out && b_out); cover (waited && xv && rdy && xd == 2'd2);
    end
endmodule
`default_nettype wire
