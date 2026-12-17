#!/bin/sh
# Runs the archived research test suites WITHOUT editing any hash-pinned file.
# The research code hard-codes /srv/gdv2-research/...; this maps the repo copy there
# inside a private mount namespace (no root needed, host /srv is untouched).
# Usage: [VERBOSE=1] [PATCHED=1] tools/run-research-tests.sh      (needs Linux 'unshare', python3)
set -eu
ROOT=$(cd "$(dirname "$0")/.." && pwd)
export ROOT VERBOSE=${VERBOSE:-} PATCHED=${PATCHED:-}
exec unshare -rm sh -eu -c '
  mount -t tmpfs tmpfs /srv
  mkdir -p /srv/gdv2-research/inputs
  bind(){ mkdir -p "$2"; mount --bind "$1" "$2"; }
  # Optional PATCHED=1: run on a private copy with the documented 041 + 046 fix patches applied
  # (the repo keeps the unpatched originals as evidence; validators apply these on copies too).
  if [ -n "${PATCHED:-}" ]; then
    PV=$(mktemp -d); cp -r "$ROOT/research/validation" "$PV/validation"; (cd "$PV"
      patch --batch --forward --fuzz=0 -p1 -s < validation/041-policy-revision/policy-revision.patch >/dev/null 2>&1 || true
      patch --batch --forward --fuzz=0 -p1 -s < validation/046-risk-cutoff-fix/risk-cutoff.patch >/dev/null 2>&1 || true)
    bind "$PV/validation" /srv/gdv2-research/validation
  else
    bind "$ROOT/research/validation" /srv/gdv2-research/validation
  fi
  bind "$ROOT/research/unified" /srv/gdv2-research/unified-golddigger-v2.VzqsRA
  for d in "$ROOT"/research/runtime_candidates/*/; do bind "$d" "/srv/gdv2-research/$(basename "$d")"; done
  [ -d "${GDV2_INPUTS:-}" ] && bind "$GDV2_INPUTS" /srv/gdv2-research/inputs || true
  export PYTHONDONTWRITEBYTECODE=1
  V=/srv/gdv2-research/validation
  ALL="$ROOT/research/unified:$ROOT/research/historical_release:$ROOT/research/model_build:$ROOT/src/forecast:$ROOT/src/canonical"
  for d in "$V"/*/; do ALL="$ALL:${d%/}"; [ -d "${d}tests" ] && ALL="$ALL:${d}tests"; done
  pass=0; fail=0
  for t in $(cd "$ROOT" && git ls-files | grep -E "(^|/)test_[^/]*\.py$" | xargs -n1 dirname | sort -u); do
    d="$ROOT/$t"; [ -n "${PATCHED:-}" ] && case $t in research/validation/*) d="/srv/gdv2-research/validation/${t#research/validation/}";; esac
    case $t in */tests) base=$(dirname "$d");; *) base=$d;; esac
    # per-suite dependency overrides where two archived dirs ship a module of the same name
    EXTRA=""; case $t in research/validation/103-*) EXTRA="/srv/gdv2-research/validation/102-vectorized-native-review";; esac
    if out=$(cd "$d" && PYTHONPATH="${EXTRA:+$EXTRA:}$base:$d:$ALL" timeout 180 python3 -B -m unittest discover -p "test_*.py" 2>&1); then pass=$((pass+1)); [ -n "$VERBOSE" ] && echo "PASS $t"
    else fail=$((fail+1)); echo "FAIL $t :: $(echo "$out" | grep -E "^[A-Za-z.]*(Error|Exception)" | tail -1 | cut -c1-140)"; fi
  done
  echo "pass=$pass fail=$fail"
'
