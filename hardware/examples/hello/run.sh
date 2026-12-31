#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -eu
cd "$(dirname "$0")"; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
verilator --binary --timing -j 0 -O0 -MAKEFLAGS "OPT_FAST=-O0 OPT_SLOW=-O0 OPT_GLOBAL=-O0" -Wno-lint --Mdir "$T" --top hello hello.sv ../../rtl/*.sv > "$T/log" 2>&1 || { grep -m5 -i error "$T/log"; exit 1; }
"$T/Vhello" | grep clock
