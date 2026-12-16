#!/bin/bash
set -euo pipefail
unset PYTHONOPTIMIZE PYTHONHOME
umask 077
[[ $(id -u) != 0 ]] || exit 2
local_dir=$(cd "$(dirname "$0")" && pwd)
here=/srv/gdv2-research/validation/041-policy-revision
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
files+=("$here/policy-revision.patch" "$here/tests/test_policy_revision.py")
sha256sum "${files[@]}" > inventory
for f in "${files[@]}"; do
    p=${f#"$r"/}
    mkdir -p "$(dirname "$p")"
    cat "$f" > "$p"
done
export PYTHONPATH="$tmp/$b"
for d in "$tmp"/validation/*; do
    PYTHONPATH+=":$d:$d/tests"
done
check_original_failure() {
python3 -sB - <<'PY'
import unittest
suite = unittest.defaultTestLoader.loadTestsFromName("test_risk_stress")
r = unittest.TextTestRunner().run(suite)
assert r.testsRun == 17 and not (r.errors or r.skipped or r.expectedFailures)
(t, trace), = r.failures
assert t.id() == "test_risk_stress.Integration.test_cutoff_reconciliation"
assert "self.assertEqual(s.book.position.state.status, c.Status.UNRESOLVED)" in trace
assert "AssertionError: <Status.OPEN:" in trace and "!= <Status.UNRESOLVED:" in trace
PY
}
echo "Pristine 026 (expected failure)"
check_original_failure
echo "Historical selector evidence (expected failures)"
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
echo "041 only (expected cutoff failure)"
patch --batch --fuzz=0 -p1 < validation/041-*/policy-revision.patch
for f in inputs/research/*/code/selective.py; do cmp "$b/selective.py" "$f"; done
diff -r inputs/wp01-reviewed/config validation/003-*/config
cp validation/041-*/tests/test_policy_revision.py .
python3 -sB -m unittest test_policy_revision test_config test_risk test_players_v2 test_unified test_hardening test_risk_reconciliation
(cd "$b" && python3 -EsB -m unittest discover)
cp validation/026-*/tests/test_risk_stress.py original.py
sed -n '/^    def test_cutoff_reconciliation/,$p' original.py > candidate-method
sed -n '/^    def test_cutoff_reconciliation/,$p' "$r"/validation/026-*/tests/test_risk_stress.py | cmp candidate-method -
check_original_failure
echo "041 with 035 reconciliation in default coordinators"
patch --batch --forward --fuzz=0 -p1 < "$local_dir/risk-cutoff.patch"
cmp original.py validation/026-*/tests/test_risk_stress.py
cp "$local_dir/tests/test_risk_cutoff.py" .
python3 -sB -m unittest -v test_risk_stress.Integration.test_cutoff_reconciliation
python3 -sB -m unittest test_policy_revision test_config test_risk test_players_v2 test_unified test_hardening test_risk_reconciliation
(cd "$b" && python3 -EsB -m unittest discover)
python3 -sB -m unittest test_risk_stress
python3 -sB -m unittest -v test_risk_cutoff
sha256sum --quiet -c inventory
