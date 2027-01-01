#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Do the scripts notice a simulation that goes wrong? A stand-in for Verilator "builds" programs that print what a right run
# prints and then stop with code 42, or end well but print too little. Every script must fail, with that code where there is one.
set -eu
cd "$(dirname "$0")/.."; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT; export STAND_IN=$T
cat > "$T/verilator" <<'FAKE'
#!/usr/bin/env bash
set -eu; while [ "$1" != --Mdir ]; do shift; done; mkdir -p "$2"; cp "$STAND_IN/program" "$2/Vhello"; cp "$STAND_IN/program" "$2/t"
FAKE
chmod +x "$T/verilator"; bad=0
try() { # <what> <the code it must end with> <script> [arguments]
  local what=$1 want=$2 rc=0; shift 2; chmod +x "$T/program"; PATH="$T:$PATH" timeout 60 bash "$@" > "$T/log" 2>&1 || rc=$?
  if [ $rc = "$want" ]; then echo "noticed: $1, $what"; else echo "NOT NOTICED: $1, $what: code $rc, not $want"; bad=1; fi
}
{ echo '#!/bin/sh'; n=8; for c in H E L L O; do echo "echo \"clock $(printf %2d $n): node 8 received '$c'\""; n=$((n + 1)); done; } > "$T/hello"
cp "$T/hello" "$T/program"; try "a right run" 0 examples/hello/run.sh
{ cat "$T/hello"; echo 'exit 42'; } > "$T/program"; try "everything printed, then an error" 42 examples/hello/run.sh
head -4 "$T/hello" > "$T/program"; try "two letters missing" 1 examples/hello/run.sh
printf '#!/bin/sh\necho some figures\nexit 42\n' > "$T/program"; try "an error after the figures" 42 cost/speed.sh
try "an error in every run" 1 test/run.sh 2 2
try "an error after the picture" 42 examples/picture/run.sh "$T/p.svg"
exit $bad
