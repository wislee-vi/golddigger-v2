#!/bin/bash
set -eu -o pipefail
root=$(cd "$(dirname "$0")" && pwd)
r=/srv/gdv2-research
b=$r/inputs/research/golddigger-v2-1m/code
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
verify() {
    (cd "$b" && sed -n '/golddigger-v2-1m\/code\//s@/root/golddigger-v2-1m/code/@@p' "$r/inputs/research-baseline.sha256" | sha256sum -c - --quiet)
}
verify
cd "$tmp"
cp "$b"/*.py .
suite() { python3 -E -s -B -m unittest discover -v; }
echo "Original"
suite || echo "Original suite returned $?"
patch -p1 < "$r/validation/008-core-integration/BASELINE-FIX.patch"
echo "008 fixture only"
suite
cp "$b/test_selective.py" .
sed -i '/^ def q/i\  self.ctx["hunter"]={"CE":{"eligible":True,"route":"expansion"}}' test_selective.py
echo "Shared eligibility on original"
python3 -E -s -B -m unittest test_selective -v || echo "Shared fixture suite returned $?"
python3 -E -s -B - <<'PY'
from test_selective import Test, a
t = Test()
t.setUp()
for dist, prior, books in [(0.3, 245, []), (0.3, 245, [dict(date="2026-11-02", status="closed")]),
                           (2, 245, []), (.3, 255, []), (.3, None, [])]:
    t.ctx["vwap_dist_atr15"] = dist
    print(dist, prior, books, a.qualify(t.s, t.p, t.ctx, prior, books, "2026-11-02"))
PY
cp "$b/test_selective.py" .
patch -p1 < "$root/policy-regression.patch"
echo "Proposed tests"
status=0
suite || status=$?
verify
exit "$status"
