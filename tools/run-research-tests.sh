#!/bin/sh
# Runs the archived research test suites WITHOUT editing any hash-pinned file.
# The research code hard-codes /srv/gdv2-research/...; this maps the repo copy there
# inside a private mount namespace (no root needed, host /srv is untouched).
# Usage: tools/run-research-tests.sh [-v]      (needs Linux 'unshare', python3)
set -eu
ROOT=$(cd "$(dirname "$0")/.." && pwd)
export ROOT VERBOSE=${1:-}
exec unshare -rm sh -eu -c '
  mount -t tmpfs tmpfs /srv
  mkdir -p /srv/gdv2-research/inputs
  bind(){ mkdir -p "$2"; mount --bind "$1" "$2"; }
  bind "$ROOT/research/validation" /srv/gdv2-research/validation
  bind "$ROOT/research/unified" /srv/gdv2-research/unified-golddigger-v2.VzqsRA
  for d in "$ROOT"/research/runtime_candidates/*/; do bind "$d" "/srv/gdv2-research/$(basename "$d")"; done
  [ -d "${GDV2_INPUTS:-}" ] && bind "$GDV2_INPUTS" /srv/gdv2-research/inputs || true
  export PYTHONDONTWRITEBYTECODE=1
  V=/srv/gdv2-research/validation
  ALL="$ROOT/research/unified:$ROOT/research/historical_release:$ROOT/research/model_build:$ROOT/src/forecast:$ROOT/src/canonical"
  for d in "$V"/*/; do ALL="$ALL:${d%/}"; [ -d "${d}tests" ] && ALL="$ALL:${d}tests"; done
  pass=0; fail=0
  for t in $(cd "$ROOT" && git ls-files | grep -E "(^|/)test_[^/]*\.py$" | xargs -n1 dirname | sort -u); do
    d="$ROOT/$t"; case $t in */tests) base=$(dirname "$d");; *) base=$d;; esac
    if out=$(cd "$d" && PYTHONPATH="$base:$d:$ALL" timeout 180 python3 -B -m unittest discover -p "test_*.py" 2>&1); then pass=$((pass+1)); [ -n "$VERBOSE" ] && echo "PASS $t"
    else fail=$((fail+1)); echo "FAIL $t :: $(echo "$out" | grep -E "^[A-Za-z.]*(Error|Exception)" | tail -1 | cut -c1-140)"; fi
  done
  echo "pass=$pass fail=$fail"
'
