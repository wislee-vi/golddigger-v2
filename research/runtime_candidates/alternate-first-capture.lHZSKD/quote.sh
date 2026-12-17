#!/bin/bash
set -euo pipefail
(cd "/srv/gdv2-kite-depth.KV7gGF" && sha256sum -c --quiet source.sha256)
echo "77a3e161c8265374a330134c919b1339cb645b764f0ccdb83b5910751b4291fd  /opt/wmr/kite_feed.py" | sha256sum -c --quiet
export PYTHONPATH=/opt/wmr:/srv/gdv2-kite-depth.KV7gGF
exec /opt/trade-execution-webhook/venv/bin/python -B "/srv/gdv2-research/alternate-first-capture.lHZSKD/quote.py" "/var/lib/gdv2-kite-first.WvUvKD" "$1"
