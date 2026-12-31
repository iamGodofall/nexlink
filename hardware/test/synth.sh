#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Can the whole grid be turned into gates?  test/synth.sh [columns] [rows] [extra clocks on the wires] [KEEP]
# Yosys must read it, build it, and find no loop, no floating wire and no wire with two drivers.
set -eu
C=${1:-2}; R=${2:-2}; W=${3:-0}; K=${4:-0}; cd "$(dirname "$0")/../rtl"; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
yosys -q -l "$T/log" -p "read_verilog -sv nx_router.sv nx_node.sv nx_mesh.sv; chparam -set COLS $C -set ROWS $R -set WIRE $W -set KEEP $K nx_mesh; synth -top nx_mesh -noabc; check -assert; select -assert-none t:\$_DLATCH*; tee -o $T/stat stat" \
  < /dev/null > /dev/null 2>&1 || { grep -m3 -iE "error|warning" "$T/log"; exit 1; }
echo "grid ${C}x$R, wires +$W, KEEP $K: $(awk '/ cells$/ {n = $1} END {print n}' "$T/stat") cells, no loops, no latches"
