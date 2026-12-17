#!/bin/bash
set -eu
V=/srv/gdv2-research/validation
export PYTHONPATH=$(find "$V" -maxdepth 1 -type d | grep -E '/(036|044|053|057|059|063|064|065|093|094|095|096|098|104|105)-' | sort | paste -sd:)
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
exec timeout 100 /srv/gdv2-research/deps/gd102/venv/bin/python "$V/119-hybrid-directional-extension/hybrid.py"
