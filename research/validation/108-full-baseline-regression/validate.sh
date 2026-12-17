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
echo "Composing approved policy and cutoff patches"
patch --batch --fuzz=0 -p1 < validation/041-*/policy-revision.patch
for f in inputs/research/*/code/selective.py; do cmp "$b/selective.py" "$f"; done
diff -r inputs/wp01-reviewed/config validation/003-*/config
cp validation/041-*/tests/test_policy_revision.py .
cp validation/026-*/tests/test_risk_stress.py original.py
sed -n '/^    def test_cutoff_reconciliation/,$p' original.py > candidate-method
sed -n '/^    def test_cutoff_reconciliation/,$p' "$r"/validation/026-*/tests/test_risk_stress.py | cmp candidate-method -
echo "041 with 035 reconciliation in default coordinators"
patch --batch --forward --fuzz=0 -p1 < "$r/validation/046-risk-cutoff-fix/risk-cutoff.patch"
cmp original.py validation/026-*/tests/test_risk_stress.py
cp "$r/validation/046-risk-cutoff-fix/tests/test_risk_cutoff.py" .
python3 -sB -m unittest -v test_risk_stress.Integration.test_cutoff_reconciliation
python3 -sB -m unittest test_policy_revision test_config test_risk test_players_v2 test_unified test_hardening test_risk_reconciliation
(cd "$b" && python3 -EsB -m unittest discover)
python3 -sB -m unittest test_risk_stress
python3 -sB -m unittest -v test_risk_cutoff
sha256sum --quiet -c inventory
