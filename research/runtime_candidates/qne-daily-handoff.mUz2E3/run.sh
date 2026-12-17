#!/bin/bash
set -euo pipefail
D=/srv/gdv2-research
V=$D/validation
P=$D/unified-golddigger-v2.VzqsRA
P=$P:$V/003-wp01-contracts:$V/005-wp03-execution:$V/010-neural-advanced:$V/036-ml-unification:$V/044-predictive-validation:$V/053-unf-direct-foundation:$V/057-unf-atomic-cycle:$V/059-regime-router:$V/060-analytical-test-manager:$V/061-execution-framework:$V/063-causal-feature-store:$V/064-causal-neural-integration:$V/065-evidence-tiered-learning:$V/072-calibrated-fusion:$V/077-sorted-research-cache:$V/078-incremental-memory-cache:$V/080-local-testing-machine:$V/081-shared-causal-indicators:$V/083-canonical-daily-increment:$V/084-persistent-feature-partitions:$V/085r1-persistent-integration:$V/086-continuous-backfill:$V/088-daily-qne-handoff:$V/089-prospective-evidence-store:$V/092r1-qne-persistent-mainline:$V/106-multiposition-accounting:$V/107-provider-evidence-adapter:$V/109-model-provenance:$V/110-persistent-job-recovery:$V/111-integrated-system-validation
export PYTHONPATH=$P PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
exec /usr/bin/python3 -B "$(dirname "$0")/daily_qne.py" "$@"
