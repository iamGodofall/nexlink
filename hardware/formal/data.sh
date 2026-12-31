#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Data never steers anything: bit number b of a flit can only reach bit number b of a flit, and no other output.
# The proofs follow every value of a few data bits. With this, what they say holds for flits of any width.
set -eu
cd "$(dirname "$0")/../rtl"; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT; W=${1:-32}
one() { # <top> <data in> <data out> <copies> <files> <parameters>
  { echo "read_verilog -sv $5; chparam -set WIDTH $W $6 $1; synth -flatten -top $1; splitnets -ports -format __; opt_clean"
    for ((b = 0; b < W; b++)); do
      i=; o=; for ((p = 0; p < $4; p++)); do i+=" w:$2_$((p * W + b))_"; o+=" w:$3_$((p * W + b))_"; done
      echo "select -set i$b$i"; echo "select -set o$b$o"; echo "select -assert-count $4 @i$b"; echo "select -assert-count $4 @o$b"
      echo "select -assert-none @i$b %co* o:* %i @o$b %d"; echo "select -assert-count $4 @i$b %co* o:* %i"
    done; } > "$T/$1.ys"
  yosys -q -l "$T/log" "$T/$1.ys" < /dev/null > /dev/null 2>&1 || { echo "$1 $6: FAILED"; grep -m2 ERROR "$T/log"; exit 1; }
  echo "$1 $6: $W bits, each reaches only its own place"
}
for keep in 0 1; do
  one nx_router in_data out_data 5 nx_router.sv "-set KEEP $keep"
  one nx_entry data o_data 1 nx_node.sv "-set KEEP $keep"
  one nx_exit i_data data 1 nx_node.sv "-set KEEP $keep"
done
