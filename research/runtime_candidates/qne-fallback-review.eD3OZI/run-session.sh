#!/bin/bash
set -euo pipefail
export LC_ALL=C
umask 077
d=$(dirname "$0")
out=$1
session=$2
[[ $session =~ ^20[0-9]{2}-[0-9]{2}-[0-9]{2}$ ]]
home=/srv/gdv2-research
daily=$home/qne-daily-handoff.mUz2E3
native=$home/ml01-04-native-input.mZYTB8
option=/srv/gdv2-ml05-08.YI7DEs
(cd "$daily" && sha256sum -c --quiet snapshot.sha256)
(cd "$native" && sha256sum -c --quiet snapshot.sha256)
(cd "$option" && sha256sum -c --quiet source.sha256)
tmp=$(mktemp -d "$out/.staging.XXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
mkdir -p "$out/daily"
"$daily/run.sh" "$out/daily" --session "$session" > "$tmp/daily.json"
"$native/env.sh" "$native/adapter.py" --session "$session" > "$tmp/native.json"
"$d/baseline.sh" "$session" > "$tmp/baseline.json"
learning=$home/validation/120-ml09-12-typed.Ahg6jt
(cd "$learning" && sha256sum -c --quiet source.sha256)
PYTHONPATH="$option:$learning:$home/validation/036-ml-unification" /usr/bin/python3 -B - "$tmp" "$session" <<'PYCODE'
import json,sys,datetime as dt,hashlib
from pathlib import Path
from ml0912 import evaluate_actual
from typed_options import actual_gate
p=Path(sys.argv[1]); session=sys.argv[2]; read=lambda f:json.loads((p/f).read_bytes())
daily=read('daily.json')['record']; local=dt.timezone(dt.timedelta(hours=5,minutes=30))
close=int(dt.datetime.combine(dt.date.fromisoformat(session),dt.time(15,30),local).timestamp())
# Session-scoped eligibility only. Mutable store counts are verified separately
# by the lane auditor, never made part of an immutable replay input.
learning=evaluate_actual({'session':session,'asof':close,'view_sha256':daily['view_sha256']},check_stores=False)
r=Path('/var/lib/gdv2-test/123-ml09-12-alternative.Rh5ljb/report.json').read_bytes()
if hashlib.sha256(r).hexdigest()!='45f0f2b6c92f69c0309d5c8e24689ca10ad3c519976ff7c3256edc995efd847e':
    raise ValueError('descriptive evidence hash changed')
a={'descriptive':json.loads(r),'session':session,'daily':daily,'direction':read('native.json'),'fallback':read('baseline.json'),'option_gate':actual_gate(),'learning_gate':learning}
(p/'input.json').write_text(json.dumps(a,sort_keys=True,allow_nan=False))
PYCODE
"$d/run.sh" "$out" index --source "$tmp/input.json"
