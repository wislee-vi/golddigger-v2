#!/bin/bash
set -euo pipefail
v=/srv/gdv2-research/validation
export PYTHONPATH=/srv/gdv2-research/unified-golddigger-v2.VzqsRA:$v/003-wp01-contracts:$v/005-wp03-execution:$v/010-neural-advanced:$v/036-ml-unification:$v/036-ml-unification/tests:$v/044-predictive-validation:$v/053-unf-direct-foundation:$v/057-unf-atomic-cycle:$v/059-regime-router:$v/063-causal-feature-store:$v/064-causal-neural-integration:$v/065-evidence-tiered-learning
exec /usr/bin/python3 -B "$(dirname "$0")/router.py" "$@"
