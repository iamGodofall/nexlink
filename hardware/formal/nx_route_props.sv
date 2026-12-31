// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 SILICONA (Pty) Ltd. NEXLINK, an open on-chip network by SILICONA.
//
// Two steps of a flit, for any node, any receiver and any grid of up to 2^N x 2^N nodes. There is no clock and no assumption about
// traffic, so one look by the solver covers every case.
//
// Every link has a rank: eastward links count up with x, westward links count down, all of these come before the links along the
// columns, and the exit comes last. The rank of the next link is always higher. Links whose waiting follows a strict order cannot
// wait in a circle; and since the exit empties, the links empty one after the other, from the highest rank down.
`default_nettype none
module nx_route_props #(parameter int N = 8) (input wire [N-1:0] x, y, to_x, to_y, last_x, last_y);
    wire [2:0] first, second;
    // the next node, one bit wider so that a step over the edge shows
    wire [N:0] nx = {1'b0, x} + (N+1)'(first == 1) - (N+1)'(first == 2), ny = {1'b0, y} + (N+1)'(first == 3) - (N+1)'(first == 4);
    nx_route_xy #(.XW(N), .YW(N)) here  (.x, .y, .to_x, .to_y, .port(first));
    nx_route_xy #(.XW(N), .YW(N)) there (.x(nx[N-1:0]), .y(ny[N-1:0]), .to_x, .to_y, .port(second));

    function automatic [N+1:0] rank(input [2:0] port, input [N-1:0] at_x, at_y);
        case (port)
            3'd1:    rank = {2'b00, at_x};
            3'd2:    rank = {2'b00, ~at_x};
            3'd3:    rank = {2'b01, at_y};
            3'd4:    rank = {2'b01, ~at_y};
            default: rank = {2'b10, {N{1'b0}}};
        endcase
    endfunction
    function automatic [N+1:0] far(input [N-1:0] a_x, a_y);
        far = (N+2)'(a_x > to_x ? a_x - to_x : to_x - a_x) + (N+2)'(a_y > to_y ? a_y - to_y : to_y - a_y);
    endfunction

    always_comb begin
        assert (first <= 4);
        assert ((first == 0) == (x == to_x && y == to_y));                             // it stops at its receiver, and only there
        if (first != 0) begin
            assert (rank(second, nx[N-1:0], ny[N-1:0]) > rank(first, x, y));           // never a circle
            assert (far(nx[N-1:0], ny[N-1:0]) + 1 == far(x, y));                       // one step nearer, so never a detour
            if (x <= last_x && y <= last_y && to_x <= last_x && to_y <= last_y)
                assert (nx <= {1'b0, last_x} && ny <= {1'b0, last_y});                 // never over the edge of the grid
        end
    end
endmodule
`default_nettype wire
