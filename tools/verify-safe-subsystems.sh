#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
root=$PWD
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT HUP INT TERM
(cp -R src/my_patterns "$temp/my_patterns")
(cd "$temp/my_patterns" && python3 -B - <<'PY'
import hashlib,json
from pathlib import Path
Path('owner-binding.json').write_text(json.dumps({'site':'wisleetrades.duckdns.org','owner_identity_sha256':hashlib.sha256(b'owner@example.test').hexdigest()}))
PY
python3 -B -m unittest -q)
(cd "$root/src/paper_admission" && python3 -B -m unittest -q)
(cd "$root/src/advisory" && python3 -B -m unittest -q)
