#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Draw a 4 x 4 grid at work.  run.sh <picture.svg> [seed]        Seed 4 gives docs/images/grid.svg.
set -eu
OUT=$(realpath -m "${1:-picture.svg}"); SEED=${2:-4}; cd "$(dirname "$0")"; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
cp ../../rtl/*.sv picture.cpp "$T"; cd "$T"
verilator --cc --exe --build -j 0 -Wno-lint --public-flat-rw --Mdir . --top nx_mesh -CFLAGS "-std=c++17 -O1" *.sv picture.cpp -o t > "$T/log" 2>&1 \
  || { grep -m5 -i error "$T/log"; exit 1; }
"$T/t" "$SEED" > "$OUT"
