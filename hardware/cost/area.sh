#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Area and slowest path of the router and of a whole node (32-bit flits), on the cells of a Liberty file, before placing and wiring.
#   area.sh <cells.lib> [aim in picoseconds] [jobs]
# The library is part of the open SkyWater PDK: https://github.com/google/skywater-pdk (or get it with volare or ciel).
# The figures in the README: sky130_fd_sc_hd__tt_025C_1v80.lib, 3000. A tool version may move them by a few per cent.
set -eu
LIB=$(realpath "$1"); AIM=${2:-3000}; JOBS=${3:-2}; RTL=$(cd "$(dirname "$0")/../rtl" && pwd); W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; cp "$RTL"/*.sv "$W"; cp "$LIB" "$W/cells.lib"; RTL=$W; LIB=$W/cells.lib; cd "$W"
printf 'strash\nifraig\nscorr\ndc2\ndch -f\nmap -B 0.9 -D %s\ntopo\nbuffer -c -N 12\nupsize -D %s\ndnsize -D %s\nstime -p\n' "$AIM" "$AIM" "$AIM" > s.abc
one() { # name file top parameters
  mkdir "$1"; cd "$1"
  yosys -p "read_verilog -sv $RTL/$2 ${EXTRA:-}; ${4:+chparam $4 $3;} synth -flatten -top $3; dfflibmap -liberty $LIB; abc -liberty $LIB -script ../s.abc; opt_clean -purge; tee -o area.txt stat -liberty $LIB" > log.txt 2>&1 </dev/null || { echo "$1 FAILED"; tail -2 log.txt; exit 1; }
  printf '%-22s %9.0f square micrometres  %5.2f ns\n' "$1" "$(grep -i 'chip area' area.txt | tail -1 | awk '{print $NF}')" "$(grep -oE 'Delay = *[0-9.]+' log.txt | tail -1 | awk '{print $NF / 1000}')"
}
export -f one; export RTL LIB
xargs -P "$JOBS" -d '\n' -I{} bash -c 'IFS="|" read -r a b c d <<< "$1"; [ "$c" = nx_node ] && export EXTRA=$RTL/nx_router.sv; one "$a" "$b" "$c" "$d"' _ {} <<'L'
router-4-slots|nx_router.sv|nx_router|
router-8-slots|nx_router.sv|nx_router|-set DEPTH 8
node-4-slots|nx_node.sv|nx_node|
node-8-slots|nx_node.sv|nx_node|-set SLOTS 8
L
