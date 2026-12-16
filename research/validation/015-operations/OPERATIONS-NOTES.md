# WP10 manual research candidate · NOT_CERTIFIED

Read the extracted Opus brief, especially §§3, 13, 17, 19–21, and the
staged 008 coordinator and 012 proposal/store contracts. The five local
files are operations/__init__.py, operations/workflow.py, operations/releases.py,
tests/test_operations.py and this note. No commits or changes to other tracks.

## Manual drill

Use one new private SQLite file per synthetic study. Supply a stable study
identifier covering session, input vintage, configuration and code. Reusing
the same identifier for changed inputs would reuse completed work. Use one
connection per operator and trusted nondecreasing integer seconds across
restarts. No timers, workers, commands or external probes run in the library.

1. Open Workflow(path, study). Call observe with current health, resource
   headroom, reconciliation and unresolved count. Treat 008 blocked,
   exit_pending, unresolved and exceptions as requiring investigation.
   A missing net alone cannot distinguish abstention from exposure.
   Verify the ledger independently before declaring it reconciled.
2. Call claim(stage, now) explicitly in DAG order. Features and reconciliation
   both require archive and must both finish before mining. None means no
   work authorized. Keep the token private. Call finish with that token
   and explicit success. False means the completion was refused. The final
   risk_review is a recorded research step only.
3. Inspect status(now) for report, observation time, readiness, job states
   and the last 256 local events. Status also checkpoints expired leases.
   Chosen limits are one active lease per file, 60 seconds per attempt,
   120 seconds of observation validity, three attempts and 5/10 seconds
   of retry delay. Expiry is recognized on manual access. Unsafe observations
   interrupt active work. Exhaustion quarantines descendants. Retain failures
   and use a distinct study for corrected inputs.
4. After interruption reopen the same file. Wait for expiry and backoff,
   recheck inputs and any partial results by task ID before retrying.
   Use backup(new_path) only while idle. Keep the original snapshot and
   verify a disposable copy offline. Fence all writers before restoring,
   compare subsequent events against independent evidence and re-observe
   health. A stale snapshot can lose later completions. Never overwrite a
   ledger or clear unresolved exposure to restart.

## Review and rollback

Release and Rollback are frozen local value objects. Retain the release
digest independently. Use sorted unique dependency pairs with numeric
versions. Test and proposal fields reference evidence by SHA-256. For
validate_rollback supply the pinned digest, trusted previous release digest,
and actual prior artifact, backup and inverse migration bytes. A mismatch
blocks the drill. No migration or artifact is executed. To undo this
candidate, stop using it and remove only the five new files, preserving
study records separately.

Use an unchanged 012 Store.read proposal row and bind its full fingerprint
to Release.proposal. check_review requires a matching release digest,
allowlisted human, explicit approval, independent validation, risk clearance
and answered concerns. It leaves review_pending intact. Caller supplies
trusted identities, timestamps, evidence and attestations. No authentication,
signature verification, gate adjudication or production authorization.
These records are separate from the WP01 wire schema.

## Verification

Ran `python3 -B -m unittest discover -s tests -v` with Python 3.12.3.
Initial seven tests passed. Final run reported `Ran 8 tests in 0.382s`
and `OK`. Synthetic cases cover the join, duplicate completion, contention
between connections, restart, stale tokens, backoff, quarantine, health,
backup recovery, manifest tampering and refusal of invalid reviews.
An additional in-memory smoke check with staged 012 on PYTHONPATH used
propose, Store.read and check_review and returned `research_review_checked`.

| Gates | Status | Evidence |
|---|---|---|
| G01 | NOT_MET | 008 INTEGRATION-NOTES.md reports baseline regression failure |
| G02–G10 | UNTESTED | No market data or performance evaluation here |
| G11 | UNTESTED | Partial local recovery drills only, no system kill switch or deployment recovery |
| G12 | NOT_MET | Research scope only |
| G13–G15 | UNTESTED | No Opus integration or forward study |

No network, automatic scheduling, deployment, order handling or production
edits. Limits govern admission and result acceptance only. They cannot
interrupt outside work or enforce host CPU/RAM quotas. The checkpoint
assumes trusted local storage and is neither tamper-proof nor a durable
external audit trail. No real service, disaster recovery or load test.
