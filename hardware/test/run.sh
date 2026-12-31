#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Build a grid and test it with all kinds of traffic.
#   test/run.sh [columns] [rows] [VCs] [slots] [extra clocks on the wires] [KEEP]        for example: test/run.sh 4 4 2 4 0 1
# QUIET=1 prints only failures and the last line.
set -eu
C=${1:-4}; R=${2:-4}; V=${3:-2}; S=${4:-4}; W=${5:-0}; K=${6:-0}
cd "$(dirname "$0")/.."; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
cp rtl/*.sv test/mesh_test.cpp "$T"; cd "$T"          # a space in the path of the repository then does no harm
verilator --cc --exe --build -j 2 -O3 -Wno-lint --Mdir . --top nx_mesh -CFLAGS "-std=c++17 -O2 -DCOLS=$C -DROWS=$R -DVCS=$V -DKEEP=$K" \
  -GCOLS="$C" -GROWS="$R" -GVCS="$V" -GSLOTS="$S" -GWIRE="$W" -GKEEP="$K" *.sv mesh_test.cpp -o t > "$T/log" 2>&1 \
  || { grep -m5 -i error "$T/log"; exit 1; }
ok=0; bad=0
run() { if timeout 120 "$T/t" "$@" > "$T/out" 2>&1; then ok=$((ok + 1)); [ -n "${QUIET:-}" ] || cat "$T/out"; else bad=$((bad + 1)); echo "FAILED $*: $(tail -1 "$T/out")"; fi; }
for t in uniform transpose opposite hotspot neighbour burst; do for load in 10 40 90; do run $t $load 3000 1; run $t $load 3000 2 lazy > "$T/lazy"; grep FAILED "$T/lazy" || true; done; done
for seed in 1 2 3; do
  run mixed 0 12000 $seed
  if [ "$K" = 1 ] && [ "$V" -gt 1 ]; then run replies 0 12000 $seed; fi
  n=1; while [ $n -lt "$C" ]; do n=$((n * 2)); done; if [ $n != "$C" ]; then run stray 0 0 $seed; fi
done
echo "grid ${C}x$R, $V VCs, $S slots, wires +$W, KEEP $K: $ok runs right, $bad wrong"; [ $bad = 0 ]
