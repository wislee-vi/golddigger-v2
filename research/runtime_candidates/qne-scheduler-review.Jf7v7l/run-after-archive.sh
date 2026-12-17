#!/bin/bash
set -euo pipefail
export TZ=Asia/Kolkata
day=$(date +%F)
state=/var/lib/gdv2-index-replay-cycle/status.json
/bin/python3 -B - "$state" "$day" <<'PY'
import datetime,json,sys
p=json.load(open(sys.argv[1])); expected=sys.argv[2]
t=datetime.datetime.fromisoformat(p['as_of'])
if (t.date().isoformat()!=expected or t.time()<datetime.time(15,39)
 or p['target']!=expected or p['last_finalized']!=expected
 or p['status']!='checked' or p['exception'] is not None or p['target_finalized'] is not True):
    raise SystemExit('No sealed archive for the current session; research handoff refused.')
PY
candidate=/srv/gdv2-research/qne-daily-handoff.mUz2E3
(cd "$candidate" && /usr/bin/sha256sum -c --quiet snapshot.sha256)
umask 077
exec /usr/bin/flock -n -E 75 "$1/handoff.lock" "$candidate/run.sh" "$1" --expected-session "$day"
