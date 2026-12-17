#!/bin/bash
set -euo pipefail
home=/srv/gdv2-research/ml01-04-native-input.mZYTB8
export PYTHONPATH="$home"
# env.sh sets the approved GD093/registry imports; load the native adapter explicitly.
exec "$home/env.sh" -c 'import runpy,sys; sys.path.insert(0,sys.argv[1]); sys.argv=sys.argv[2:]; runpy.run_path(sys.argv[0],run_name="__main__")' "$home" "$(dirname "$0")/baseline.py" "$1"
