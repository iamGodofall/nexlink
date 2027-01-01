#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# How fast a 4 x 4 grid is, in both modes, at three loads, with three seeds: a few minutes.
set -eu
H=$(cd "$(dirname "$0")/.." && pwd); W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
cp "$H"/rtl/*.sv "$H/test/mesh_test.cpp" "$W"; cd "$W"         # a space in the path of the repository then does no harm
for keep in 0 1; do
  verilator --cc --exe --build -j 2 -O3 -Wno-lint --Mdir k$keep --top nx_mesh -CFLAGS "-std=c++17 -O2 -DCOLS=4 -DROWS=4 -DVCS=2 -DKEEP=$keep" -GKEEP=$keep \
    *.sv mesh_test.cpp -o t > "$W/log" 2>&1 || { tail -5 "$W/log"; exit 1; }
  for traffic in uniform hotspot; do for load in 10 40 90; do for seed in 1 2 3; do
    line=$(k$keep/t $traffic $load 20000 $seed) || { rc=$?; echo "FAILED: KEEP $keep $traffic $load seed $seed: $line"; exit $rc; }
    echo "KEEP $keep  $line"
  done; done; done
done
