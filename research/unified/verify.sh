#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
w=$PWD
v=/srv/gdv2-research/validation
export PYTHONPATH="$w:$v/003-wp01-contracts:$v/005-wp03-execution:$v/005-wp03-execution/tests:$v/036-ml-unification:$v/053-unf-direct-foundation:$v/057-unf-atomic-cycle:$v/059-regime-router:$v/063-causal-feature-store:$v/064-causal-neural-integration"
python3 -B -m unittest -v test_unified_project test_native_handoff test_execution test_receipt_evidence
python3 -B -m unified_project
