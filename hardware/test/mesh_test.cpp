// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 SILICONA (Pty) Ltd. NEXLINK, an open on-chip network by SILICONA.
//
// Sends packets through nx_mesh and checks every flit that comes out.
//
//   mesh_test <traffic> <load in %> <clocks> <seed> [lazy]
//
// Traffic for speed (load: flits offered for each node and clock, in %; lazy: receivers also pause now and then)
//   uniform transpose opposite hotspot neighbour burst
// Traffic for the rules (load is not used)
//   mixed     packets of 1 to 60 flits, also to the sender itself, pauses inside packets, slow receivers, sudden resets
//   stray     some packets go to a node that does not exist; every other packet must still arrive
//   replies   a node takes no request while a reply of its own is unsent; requests on VC 0, replies on VC 1 (KEEP = 1)
//
// Always checked: the right node, no flit lost, doubled or changed, the order inside a packet, no packets mixed on one VC,
// and that what is offered stays offered until it is taken. With KEEP = 1 also the order of the packets on each VC.
#include "Vnx_mesh.h"
#include "verilated.h"
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <random>
#include <string>
#include <vector>
using std::string;
using std::vector;

constexpr int bits(int n) { int b = 1; while ((1 << b) < n) b++; return b; }
constexpr int NODES = COLS * ROWS, XB = bits(COLS), YB = bits(ROWS), VB = bits(VCS);
constexpr int WAYS = KEEP ? VCS : 1;               // packets that a node can have under way at a time, in and out
constexpr int PLACE = XB + YB, NUMBER = PLACE + 6; // a flit: receiver, place in the packet (6 bits), number of the packet

// Read and write field number i of a packed port, whatever C++ type Verilator chose for it.
template <class Port> uint32_t get(const Port &port, int i, int width) {
    uint32_t words[80] = {0}, value = 0;
    memcpy(words, &port, sizeof port);
    for (int b = 0; b < width; b++) value |= (words[(i * width + b) / 32] >> ((i * width + b) % 32) & 1u) << b;
    return value;
}
template <class Port> void put(Port &port, int i, int width, uint32_t value) {
    uint32_t words[80] = {0};
    memcpy(words, &port, sizeof port);
    for (int b = 0; b < width; b++) {
        int at = i * width + b;
        words[at / 32] = (words[at / 32] & ~(1u << (at % 32))) | (value >> b & 1u) << (at % 32);
    }
    memcpy(&port, words, sizeof port);
}

struct Packet { int from, to, vc, length, order; long born; int arrived = 0; bool reply = false; };
struct Way { std::deque<uint32_t> waiting; int place = 0; long receiving = -1; };
struct Node { Way way[WAYS]; int chosen = 0, slow = 2, burst = 0, burst_to = 0; bool offered = false; uint32_t offer = 0; };

int main(int argc, char **argv) {
    if (argc < 5) { puts("mesh_test <traffic> <load in %> <clocks> <seed> [lazy]"); return 2; }
    const string traffic = argv[1];
    const double load = atof(argv[2]) / 100;
    const long clocks = atol(argv[3]), warm = clocks / 5;
    const bool lazy = argc > 5, mixed = traffic == "mixed", stray = traffic == "stray", replies = traffic == "replies";
    const bool speed = !mixed && !stray && !replies;
    std::mt19937 random(atoi(argv[4]) + 1);
    auto dice = [&](int n) { return int(random() % n); };

    Vnx_mesh mesh;
    vector<Packet> packets;
    vector<Node> nodes(NODES);
    vector<int> sent(NODES * NODES * VCS), seen(NODES * NODES * VCS, -1);
    long clock = 0, done = 0, strays = 0, stray_flits = 0, told = 0, quiet = 0, carried = 0;
    vector<long> delays;

    auto fail = [&](const char *what, int node) {
        printf("WRONG: %s, node %d, clock %ld (%s, seed %s)\n", what, node, clock, argv[1], argv[4]);
        exit(1);
    };
    auto tick = [&] { mesh.eval(); mesh.clk = 1; mesh.eval(); mesh.clk = 0; mesh.eval(); };
    auto send = [&](int from, int to, int length, bool reply = false) {
        int vc = replies ? int(reply) : dice(VCS);
        int order = to < NODES ? sent[(from * NODES + to) * VCS + vc]++ : 0;
        uint32_t number = packets.size();
        packets.push_back({from, to, vc, length, order, clock, 0, reply});
        nodes[from].way[KEEP ? vc : 0].waiting.push_back(number);
    };
    auto waiting = [&](int n) { size_t w = 0; for (auto &way : nodes[n].way) w += way.waiting.size(); return w; };

    mesh.clk = 0; mesh.rst = 1; mesh.in_valid = 0; mesh.out_ready = 0;
    tick();
    mesh.rst = 0;
    if (stray) {
        for (int i = 0; i < 12; i++) { int length = 1 + dice(40); send(i % NODES, NODES, length); strays++; stray_flits += length; }
        for (int i = 0; i < 20 * NODES; i++) send(i % NODES, dice(NODES), 1 + dice(4));
    }
    for (;; clock++) {
        const bool running = clock < clocks && !stray;
        // ---- new packets
        if (running) for (int n = 0; n < NODES; n++) {
            Node &node = nodes[n];
            int x = n % COLS, y = n / COLS;
            if (clock % 500 == 0) node.slow = dice(3) == 0 ? 40 : 1 + dice(3);
            if (mixed && waiting(n) < 6 && dice(2)) send(n, dice(4) ? dice(NODES) : 0, 1 + dice(dice(4) ? 6 : 60));
            if (replies && NODES > 1 && node.way[0].waiting.empty()) { int to = dice(NODES); if (to != n) send(n, to, 8); }
            if (!speed) continue;
            int length = dice(4) == 0 ? 8 : 1 + dice(4);                            // 3.875 flits on average
            if (random() / 4294967296.0 >= load / 3.875) continue;
            int to = NODES > 1 ? (n + 1 + dice(NODES - 1)) % NODES : n;                // any other node
            if (traffic == "transpose") to = (x % ROWS) * COLS + y % COLS;
            else if (traffic == "opposite") to = NODES - 1 - n;
            else if (traffic == "hotspot") to = n != NODES / 2 && dice(4) == 0 ? NODES / 2 : to;
            else if (traffic == "neighbour") to = y * COLS + (x + 1) % COLS;
            else if (traffic == "burst") {
                if (node.burst == 0) { node.burst = 1 + dice(16); node.burst_to = to; }
                node.burst--; to = node.burst_to;
            } else if (traffic != "uniform") { printf("unknown traffic: %s\n", argv[1]); return 2; }
            if (to != n) send(n, to, length);
        }
        // ---- a reset in full traffic: everything under way is gone, and the grid must start clean
        if (mixed && running && dice(4000) == 0) {
            mesh.rst = 1; tick(); mesh.rst = 0;
            packets.clear(); nodes.assign(NODES, Node()); done = 0;
            std::fill(sent.begin(), sent.end(), 0); std::fill(seen.begin(), seen.end(), -1);
            continue;
        }
        // ---- what the nodes say in this clock
        for (int n = 0; n < NODES; n++) {
            Node &node = nodes[n];
            int first = dice(WAYS);
            for (int k = 0; k < WAYS; k++)
                if (!node.way[(first + k) % WAYS].waiting.empty()) { node.chosen = (first + k) % WAYS; break; }
            // with KEEP, every other node looks where there is room; the rest try, and change an offer that is not taken
            bool room = true;
            if (KEEP && n % 2) {
                room = false;
                for (int k = 0; k < WAYS && !room; k++) {
                    int way = (first + k) % WAYS;
                    if (!node.way[way].waiting.empty() && get(mesh.in_room, n * VCS + way, 1)) { node.chosen = way; room = true; }
                }
            }
            Way &way = node.way[node.chosen];
            bool talk = room && !way.waiting.empty() && !(mixed && running && way.place && dice(4) == 0);
            put(mesh.in_valid, n, 1, talk);
            if (talk) {
                const Packet &p = packets[way.waiting.front()];
                int x = p.to < NODES ? p.to % COLS : COLS, y = p.to < NODES ? p.to / COLS : 0;
                put(mesh.in_tail, n, 1, way.place == p.length - 1);
                put(mesh.in_vc, n, VB, p.vc);
                put(mesh.in_data, n, 32, x | y << XB | uint32_t(way.place) << PLACE | way.waiting.front() << NUMBER);
            }
            bool take = !(running && ((mixed && dice(node.slow)) || (lazy && dice(8) <= clock / 1000 % 8)));
            put(mesh.out_ready, n, 1, take);
            bool no_requests = replies && !node.way[WAYS - 1].waiting.empty();
            put(mesh.out_want, n, VCS, (1u << VCS) - 1 - no_requests);
        }
        mesh.eval();
        // ---- what the grid answers
        bool moved = false;
        for (int n = 0; n < NODES; n++) {
            Node &node = nodes[n];
            if (KEEP && get(mesh.in_valid, n, 1) && get(mesh.in_ready, n, 1) != get(mesh.in_room, n * VCS + node.chosen, 1))
                fail("in_room and in_ready disagree", n);
            if (get(mesh.in_valid, n, 1) && get(mesh.in_ready, n, 1)) {
                Way &way = node.way[node.chosen];
                moved = true;
                if (++way.place == packets[way.waiting.front()].length) { way.place = 0; way.waiting.pop_front(); }
            }
            told += get(mesh.strayed, n, 1);
            bool offer = get(mesh.out_valid, n, 1), taken = offer && get(mesh.out_ready, n, 1);
            uint32_t flit = get(mesh.out_data, n, 32), number = flit >> NUMBER;
            // with KEEP a node may close a VC, and then the offer may change
            if (node.offered && !replies && (!offer || flit != node.offer)) fail("an offer changed before it was taken", n);
            node.offered = offer && !taken; node.offer = flit;
            if (!taken) continue;
            moved = true;
            if (number >= packets.size()) fail("a flit that nobody sent", n);
            Packet &p = packets[number];
            Way &way = node.way[KEEP ? get(mesh.out_vc, n, VB) : 0];
            if (p.to != n) fail("the wrong node", n);
            if (int(flit >> PLACE & 63) != p.arrived++) fail("the wrong order in a packet", n);
            if (way.receiving >= 0 && way.receiving != long(number)) fail("two packets mixed", n);
            bool last = p.arrived == p.length;
            if (last != bool(get(mesh.out_tail, n, 1))) fail("the wrong tail", n);
            way.receiving = last ? -1 : long(number);
            if (p.arrived == 1 && KEEP) {
                int &before = seen[(p.from * NODES + n) * VCS + p.vc];
                if (p.order != before + 1) fail("a packet overtook another on its VC", n);
                before = p.order;
            }
            if (clock >= warm && clock < clocks) carried++;
            if (!last) continue;
            done++;
            if (p.born >= warm && p.born < clocks) delays.push_back(clock - p.born);
            if (replies && !p.reply) send(n, p.from, 8, true);
        }
        tick();
        // ---- the end: everything that was sent must have arrived
        quiet = moved ? 0 : quiet + 1;
        if (!running && done == long(packets.size()) - strays && (!stray || quiet > 200)) break;
        if (quiet > 5000 || clock > clocks * 40 + 100000) {
            printf("STUCK: %ld of %zu packets arrived (%s, seed %s)\n", done, packets.size(), argv[1], argv[4]);
            return 1;
        }
    }
    if (told != stray_flits) { printf("WRONG: %ld flits left the grid, strayed told %ld\n", stray_flits, told); return 1; }
    if (!speed) { printf("ok  %-9s seed %s: %ld packets arrived\n", argv[1], argv[4], done); return 0; }
    std::sort(delays.begin(), delays.end());
    double sum = 0;
    for (long d : delays) sum += d;
    printf("ok  %-9s load %3.0f%%  carried %5.1f%%  delay %7.1f clocks on average, 99 of 100 within %ld  (%ld packets)\n", argv[1],
           load * 100, 100.0 * carried / (clocks - warm) / NODES, delays.empty() ? 0 : sum / delays.size(),
           delays.empty() ? 0 : delays[delays.size() * 99 / 100], done);
    return 0;
}
