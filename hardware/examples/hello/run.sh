#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Right only if the simulation ends by itself and every letter arrives in its own clock.
set -eu
cd "$(dirname "$0")"; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
verilator --binary --timing -j 0 -O0 -MAKEFLAGS "OPT_FAST=-O0 OPT_SLOW=-O0 OPT_GLOBAL=-O0" -Wno-lint --Mdir "$T" --top hello hello.sv ../../rtl/*.sv > "$T/log" 2>&1 || { grep -m5 -i error "$T/log"; exit 1; }
rc=0; "$T/Vhello" > "$T/out" 2>&1 || rc=$?
grep '^clock' "$T/out" || true
[ $rc = 0 ] || { echo "FAILED: the simulation stopped with code $rc"; tail -2 "$T/out"; exit $rc; }
n=8; for c in H E L L O; do printf "clock %2d: node 8 received '%s'\n" $n $c; n=$((n + 1)); done > "$T/want"
grep '^clock' "$T/out" | cmp -s - "$T/want" || { echo "FAILED: this is not HELLO in clocks 8 to 12"; exit 1; }
