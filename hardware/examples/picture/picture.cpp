// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 SILICONA (Pty) Ltd. NEXLINK, an open on-chip network by SILICONA.
//
// Runs a 4 x 4 grid and draws what its wires really did, as a moving SVG picture. Each dot is one flit; each colour a packet.
//   picture <seed> > picture.svg
#include "Vnx_mesh.h"
#include "Vnx_mesh___024root.h"
#include "verilated.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <map>
#include <random>
#include <vector>
constexpr int COLS = 4, ROWS = 4, NODES = 16, WIDTH = 32, FLIT = 2 + 1 + WIDTH, CLOCKS = 64, STEP = 150, EDGE = 75, SIDE = 60;
template <class Port> uint32_t field(const Port &port, int at, int width) {
    uint32_t words[96] = {0}, value = 0;
    memcpy(words, &port, sizeof port);
    for (int b = 0; b < width; b++) value |= (words[(at + b) / 32] >> ((at + b) % 32) & 1u) << b;
    return value;
}
struct Stop { double clock, x, y; };
int main(int argc, char **argv) {
    std::mt19937 random(argc > 1 ? atoi(argv[1]) : 1);
    Vnx_mesh mesh;
    struct Packet { int to, length, place; uint32_t number; };
    std::vector<std::deque<Packet>> waiting(NODES);
    std::map<uint32_t, std::vector<Stop>> way;     // where each flit was, and when
    uint32_t next = 0;
    auto X = [](int n) { return EDGE + n % COLS * STEP; };
    auto Y = [](int n) { return EDGE + (ROWS - 1 - n / COLS) * STEP; };   // north is up
    auto tick = [&] { mesh.eval(); mesh.clk = 1; mesh.eval(); mesh.clk = 0; mesh.eval(); };
    mesh.clk = 0; mesh.rst = 1; mesh.in_valid = 0; mesh.out_ready = 0xffff; mesh.out_want = ~0u; tick(); mesh.rst = 0;
    int busy = 0, arrived = 0;
    for (int t = 0; t < CLOCKS; t++) {
        for (int n = 0; n < NODES; n++) {
            if (t < CLOCKS - 20 && waiting[n].empty() && random() % (t ? 9 : 2) == 0) {
                int to = random() % NODES;
                if (to != n) waiting[n].push_back({to, 2 + int(random() % 5), 0, next++});
            }
            mesh.in_valid = (mesh.in_valid & ~(1 << n)) | (!waiting[n].empty() << n);
            if (waiting[n].empty()) continue;
            const Packet &p = waiting[n].front();
            mesh.in_tail = (mesh.in_tail & ~(1 << n)) | ((p.place == p.length - 1) << n);
            uint32_t flit = p.to | p.place << 4 | p.number << 8;            // on a 4 x 4 grid the node number is {y, x}
            mesh.in_data[n] = flit;
        }
        mesh.eval();
        for (int n = 0; n < NODES; n++) {
            if (mesh.in_valid >> n & mesh.in_ready >> n & 1) {
                Packet &p = waiting[n].front();
                way[p.number << 8 | p.place].push_back({double(t), double(X(n)), double(Y(n))});
                if (++p.place == p.length) waiting[n].pop_front();
            }
            if (mesh.out_valid >> n & 1) { way[mesh.out_data[n] >> 4 << 4 >> 8 << 8 | (mesh.out_data[n] >> 4 & 15)].push_back({t + 0.5, double(X(n)), double(Y(n))}); arrived++; }
            for (int p = 0; p < 4; p++) {                                    // the wires to the east, west, north and south
                int at = (n * 4 + p) * FLIT;
                if (!field(mesh.rootp->nx_mesh__DOT__fo, at + FLIT - 1, 1)) continue;
                uint32_t flit = field(mesh.rootp->nx_mesh__DOT__fo, at, WIDTH), key = flit >> 8 << 8 | (flit >> 4 & 15);
                int side[4][2] = {{9, 1}, {-9, 1}, {1, -9}, {1, 9}}, m = p == 0 ? n + 1 : p == 1 ? n - 1 : p == 2 ? n + COLS : n - COLS;
                int dx = p < 2 ? 0 : side[p][1] > 0 ? 9 : -9, dy = p < 2 ? (side[p][0] > 0 ? 9 : -9) : 0;   // each direction has its lane
                int ux = (X(m) - X(n)) / STEP * SIDE / 2, uy = (Y(m) - Y(n)) / STEP * SIDE / 2;       // from edge to edge of the boxes
                way[key].push_back({t + 0.08, double(X(n) + dx + ux), double(Y(n) + dy + uy)});
                way[key].push_back({t + 0.92, double(X(m) + dx - ux), double(Y(m) + dy - uy)});
                busy++;
            }
        }
        tick();
    }
    const double seconds = 16;
    const int size = 2 * EDGE + (COLS - 1) * STEP;
    printf("<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 %d %d\" role=\"img\"><title>A 4 x 4 NEXLINK grid carrying packets: %d flits crossing "
           "wires in %d clocks of the simulated circuit</title>\n", size, size, busy, CLOCKS);
    printf("<style>.w{stroke:#8a6a3c;stroke-opacity:.38;stroke-width:3}.n{fill:#17120c;stroke:#c98a2b;stroke-width:2}.t{font:600 15px ui-monospace,monospace;"
           "fill:#e9c88b;text-anchor:middle}@media (prefers-color-scheme:light){.n{fill:#fff8ec;stroke:#a86414}.t{fill:#7a4306}}</style>\n");
    for (int n = 0; n < NODES; n++) for (int d : {-9, 9}) {
        if (n % COLS < COLS - 1) printf("<path class=\"w\" d=\"M%d %dH%d\"/>\n", X(n), Y(n) + d, X(n + 1));
        if (n / COLS < ROWS - 1) printf("<path class=\"w\" d=\"M%d %dV%d\"/>\n", X(n) + d, Y(n), Y(n + COLS));
    }
    const char *colour[] = {"#f0a92e", "#2bb8a6", "#e8653a", "#5b9bf0", "#d65ba0", "#7fc24a"};
    for (auto &f : way) {
        auto &s = f.second;
        if (s.size() < 2) continue;
        printf("<circle r=\"6\" fill=\"%s\" opacity=\"0\">", colour[(f.first >> 8) % 6]);
        for (int axis = 0; axis < 2; axis++) {
            printf("<animate attributeName=\"c%c\" dur=\"%gs\" repeatCount=\"indefinite\" values=\"", "xy"[axis], seconds);
            for (size_t i = 0; i < s.size(); i++) printf("%s%g", i ? ";" : "", axis ? s[i].y : s[i].x);
            printf(";%g\" keyTimes=\"", axis ? s.back().y : s.back().x);
            for (size_t i = 0; i < s.size(); i++) printf("%s%.4f", i ? ";" : "", i ? s[i].clock / CLOCKS : 0.0);
            printf(";1\"/>");
        }
        printf("<animate attributeName=\"opacity\" dur=\"%gs\" repeatCount=\"indefinite\" calcMode=\"discrete\" values=\"0;1;0\" keyTimes=\"0;%.4f;%.4f\"/></circle>\n",
               seconds, std::max(0.0001, s[0].clock / CLOCKS), s.back().clock / CLOCKS);
    }
    for (int n = 0; n < NODES; n++)
        printf("<rect class=\"n\" x=\"%d\" y=\"%d\" width=\"%d\" height=\"%d\" rx=\"10\"/><text class=\"t\" x=\"%d\" y=\"%d\">%d</text>\n",
               X(n) - SIDE / 2, Y(n) - SIDE / 2, SIDE, SIDE, X(n), Y(n) + 5, n);
    puts("</svg>");
    fprintf(stderr, "%d flits crossed a wire and %d arrived in %d clocks\n", busy, arrived, CLOCKS);
}
