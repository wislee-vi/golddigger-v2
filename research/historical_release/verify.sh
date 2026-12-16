#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
v=/srv/gdv2-research/validation
u=/srv/gdv2-research/unified-golddigger-v2.VzqsRA
sha256sum --check --status code.sha256
paths="$PWD:$u"
for n in 044 053 057 059 063 064 065 066 067 070 071 072 073 074; do
 for d in "$v"/"$n"-*; do paths="$paths:$d"; done
done
for d in "$v"/00[3-9]* "$v"/01[0-9]* "$v"/02[0-9]* "$v"/03[0-8]*; do paths="$paths:$d"; done
export PYTHONPATH="$paths" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
/usr/bin/python3 -B -m unittest -v test_historical
/usr/bin/python3 -B -m historical
