// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 SILICONA (Pty) Ltd. NEXLINK, an open on-chip network by SILICONA.
//
// The smallest useful example: node 0 sends a word, letter by letter, to the far corner of a 3 x 3 grid.
module hello;
    localparam int COLS = 3, ROWS = 3, NODES = COLS * ROWS, FAR = NODES - 1, LETTERS = 5;
    localparam bit [8*LETTERS-1:0] TEXT = "HELLO";

    logic clk = 0, rst = 1;
    always #1 clk = !clk;

    logic [NODES-1:0]       in_valid = '0, in_ready, in_tail = '0, out_valid, out_tail, strayed;
    logic [NODES-1:0][31:0] in_data = '0, out_data;
    logic [NODES-1:0]       out_vc;
    nx_mesh #(.COLS(COLS), .ROWS(ROWS)) grid (
        .clk, .rst, .in_valid, .in_ready, .in_tail, .in_data, .in_vc('0), .in_room(),
        .out_valid, .out_ready('1), .out_tail, .out_data, .out_want('1), .out_vc, .strayed);

    // The lowest bits of every flit say where it goes: x in 2 bits, then y in 2 bits. The rest is ours: one letter.
    wire [3:0] far = {2'(ROWS - 1), 2'(COLS - 1)};
    int sent = 0, clocks = 0;
    always_comb begin
        in_valid[0] = !rst && sent < LETTERS;
        in_tail[0]  = sent == LETTERS - 1;
        in_data[0]  = {20'b0, TEXT[8*(LETTERS-1-sent) +: 8], far};
    end
    always_ff @(posedge clk) begin
        rst    <= 0;
        clocks <= clocks + 1;
        if (in_valid[0] && in_ready[0]) sent <= sent + 1;
        if (out_valid[FAR]) begin
            $display("clock %2d: node %0d received '%c'", clocks, FAR, out_data[FAR][11:4]);
            if (out_tail[FAR]) $finish;               // the last flit of the packet
        end
        if (clocks > 100) $fatal(1, "nothing arrived");
    end
endmodule
