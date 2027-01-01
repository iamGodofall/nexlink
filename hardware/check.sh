#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Re-run the checks yourself.
#   check.sh quick [jobs]   the hello example, traffic on two grids, formal checks at small sizes: a few minutes
#   check.sh full  [jobs]   also the size that is built, odd sizes and more grids: up to an hour
# Needs Linux and the OSS CAD Suite. The last line says PASS or FAIL. Anything that did not finish counts as a failure.
set -u
MODE=${1:-quick}; JOBS=${2:-2}; [[ $MODE == quick || $MODE == full ]] || { sed -n 3,6p "$0"; exit 2; }
cd "$(dirname "$0")"; ROOT=$PWD; W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; export ROOT W
for t in yosys sby yosys-abc bitwuzla verilator python3 timeout; do
  command -v $t > /dev/null || { echo "missing: $t. The OSS CAD Suite has it: https://github.com/YosysHQ/oss-cad-suite-build"; exit 2; }
done
one() {
  local log rc kind a; log="$W/$(tr -c 'a-z0-9\n' _ <<< "$1")"; read -r kind a <<< "$1"
  if [ "$kind" = formal ]; then
    cd "$ROOT/formal"; timeout 5400 sby -f -d "$log.d" ${a/ /.sby } > "$log" 2>&1 < /dev/null; rc=$?; rm -rf "$log.d"
  else cd "$ROOT"; QUIET=1 timeout 1800 bash $a > "$log" 2>&1 < /dev/null; rc=$?; fi
  if [ $rc = 0 ]; then echo "ok      $1"; else echo "FAILED  $1"; tail -4 "$log"; fi
}
export -f one
QUICK='run examples/hello/run.sh
run test/synth.sh 2 2 0 0
run test/synth.sh 3 2 1 1
run test/run.sh 3 3 2 4 0 0
run test/run.sh 4 4 2 4 0 1
run formal/data.sh
run test/stops.sh
formal route any
formal ports free
formal ports keep
formal ports cover
formal router small_base
formal router small_step
formal router small_cover
formal router keep_step
formal router nopass_step'
FULL='formal router full_base
formal router full_step
formal router keepfull_step
formal router odd_step
formal router four_step
formal router keepfour_step
formal router three_step
formal router one_step
formal ports free3
formal ports keep3
run test/run.sh 2 2 2 4 0 0
run test/run.sh 2 2 4 2 0 1
run test/run.sh 3 3 1 4 0 0
run test/run.sh 5 3 3 3 2 1
run test/run.sh 4 4 2 1 0 0
run test/run.sh 4 4 4 4 2 0
run test/run.sh 5 5 2 4 0 1
run test/run.sh 8 8 2 4 0 0
run test/run.sh 8 8 2 4 0 1
run test/run.sh 3 3 2 32 0 0'
[ "$MODE" = quick ] && LIST=$QUICK || LIST="$QUICK"$'\n'"$FULL"
xargs -P "$JOBS" -d '\n' -I{} bash -c 'one "$1"' _ {} <<< "$LIST" | tee "$W/all"
want=$(wc -l <<< "$LIST"); ok=$(grep -c '^ok ' "$W/all")
if [ "$ok" -eq "$want" ]; then echo "PASS: $ok of $want checks"; else echo "FAIL: $ok of $want checks passed"; exit 1; fi
