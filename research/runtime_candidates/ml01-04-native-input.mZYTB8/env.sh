#!/bin/bash
set -euo pipefail
D=/srv/gdv2-research/validation
export PYTHONPATH=$D/036-ml-unification:$D/044-predictive-validation:$D/053-unf-direct-foundation:$D/057-unf-atomic-cycle:$D/059-regime-router:$D/063-causal-feature-store:$D/064-causal-neural-integration:$D/065-evidence-tiered-learning:$D/077-sorted-research-cache:$D/093-native-index-training
export PYTHONDONTWRITEBYTECODE=1
exec /usr/bin/python3 -B "$@"
