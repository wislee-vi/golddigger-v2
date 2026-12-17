#!/bin/bash
set -euo pipefail
[[ $(id -u) != 0 ]]
unset PYTHONOPTIMIZE PYTHONHOME
r=/srv/gdv2-research; t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
cd "$t"
for name in golddigger-v2-1m golddigger-fast-model golddigger-risk-profiles golddigger-ten-player; do
 b=inputs/research/$name/code; mkdir -p "$b"; cp "$r/$b/"*.py "$b/"
 echo "ORIGINAL $name"
 set +e
 (cd "$b" && python3 -EsB -m unittest test_selective.Test.test_valid -v) > "$name.original.log" 2>&1
 rc=$?; set -e; cat "$name.original.log"; [[ $rc == 1 ]]; grep -q 'FAIL: test_valid' "$name.original.log"
 (cd "$b" && python3 -EsB - <<'PY'
import test_selective
x=test_selective.Test();x.setUp();ok,why=test_selective.a.qualify(x.s,x.p,x.ctx,245,[],'2026-11-02');assert not ok and 'no_hunter_signal' in why;print('ROOT_CAUSE',why)
PY
 )
 done
patchfile="$r/validation/041-policy-revision/policy-revision.patch"
# Apply the exact approved selector hunks, and the approved replacement tests to v2.
python3 - "$patchfile" <<'PY'
import sys,pathlib
s=pathlib.Path(sys.argv[1]).read_text();parts=s.split('\n--- a/');out=[]
for i,p in enumerate(parts):
 p=p if i==0 else '--- a/'+p
 first=p.splitlines()[0]
 if first.startswith('--- a/inputs/research/') and (first.endswith('/selective.py') or first.endswith('/test_selective.py')):out.append(p.rstrip('\n')+'\n')
assert len(out)==5;pathlib.Path('approved-selector.patch').write_text(''.join(out))
PY
patch --batch --fuzz=0 -p1 < approved-selector.patch
for name in golddigger-v2-1m golddigger-fast-model golddigger-risk-profiles golddigger-ten-player; do
 b=inputs/research/$name/code
 cmp inputs/research/golddigger-v2-1m/code/selective.py "$b/selective.py"
 if [[ $name != golddigger-v2-1m ]]; then cp "$b/test_selective.py" "$name.original-test.py"; cp inputs/research/golddigger-v2-1m/code/test_selective.py "$b/test_selective.py"; fi
 echo "CORRECTED $name"
 (cd "$b" && python3 -EsB -m unittest discover -v)
 done
