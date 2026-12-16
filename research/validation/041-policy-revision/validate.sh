#!/bin/bash
set -euo pipefail
[[ $(id -u) != 0 ]] || exit 2
here=$(cd "$(dirname "$0")" && pwd)
r=/srv/gdv2-research
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
b=inputs/research/golddigger-v2-1m/code
files=( "$r"/inputs/research/*/code/selective.py "$r"/"$b"/*.py "$r"/inputs/wp01-reviewed/config/*.yaml )
for n in 003 004 005 006 007 008 009 010 011 012 013 017 021 026 035; do
    for f in "$r"/validation/"$n"-*/*/*.py "$r"/validation/"$n"-*/config/*.yaml; do
        [[ -f $f ]] && files+=("$f")
    done
done
files+=("$r"/validation/014-*/policy-regression.patch)
sha256sum "${files[@]}" > inventory
for f in "${files[@]}"; do
    p=${f#"$r"/}
    mkdir -p "$(dirname "$p")"
    cat "$f" > "$p"
done
cp -r "$b" evidence
(
 cd evidence
 python3 -EsB - <<'PY'
import unittest
r=unittest.TextTestRunner().run(unittest.defaultTestLoader.discover('.'))
assert r.testsRun==22 and not r.errors and [t.id() for t,_ in r.failures]==['test_selective.Test.test_valid']
PY
 python3 -EsB - <<'PY'
import unittest, test_selective as t
setup=t.Test.setUp
def eligible(self):
    setup(self)
    self.ctx['hunter']={'CE':dict(eligible=True,route='expansion')}
t.Test.setUp=eligible
r=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromModule(t))
assert r.testsRun==7 and not r.errors and [x._testMethodName for x,_ in r.failures]==['test_daily','test_no_chase','test_premium']
PY
 patch --fuzz=0 -p1 < ../validation/014-*/policy-regression.patch
 python3 -EsB - <<'PY'
import unittest
r=unittest.TextTestRunner().run(unittest.defaultTestLoader.discover('.'))
assert r.testsRun==26 and not r.errors and [t.id().split('.')[-1] for t,_ in r.failures]==['test_no_chase','test_premium (prior=255)','test_premium (prior=None)']
PY
)
patch --batch --fuzz=0 -p1 < "$here/policy-revision.patch"
for f in inputs/research/*/code/selective.py; do cmp "$b/selective.py" "$f"; done
diff -r inputs/wp01-reviewed/config validation/003-*/config
cp "$here/tests/test_policy_revision.py" .
export PYTHONPATH="$tmp/$b"
for d in "$tmp"/validation/*; do
    PYTHONPATH+=":$d:$d/tests"
done
python3 -sB -m unittest test_policy_revision test_config test_risk test_players_v2 test_unified test_hardening test_risk_reconciliation
(cd "$b" && python3 -EsB -m unittest discover)
sha256sum --quiet -c inventory
python3 -sB -m unittest test_risk_stress
