# Shadow readiness · 16 December 2026

07:30 IST is a review target only. No deadline guarantee or automatic transition.
Research-only authority. No separate MANUAL policy file was accessible. Its contents
and any additional approvals remain unverified. No policy disputes were decided.

| Decision | Result | Evidence |
|---|---|---|
| Local synthetic research | GO | Pins matched and both fixture checks passed |
| Shadow on fresh data | NO_GO | No joint replay, trustworthy point-in-time labels or reconciled position inventory |
| Certification | NOT_CERTIFIED | 0 of 15 gates demonstrated |
| Real money | NO_GO | All gates block and explicit production approval is absent |

## Reproduce from this directory

Use the existing Python 3.12 environment with system PyYAML for 006, SQLite,
readable staged files and private disposable storage under /tmp.

```bash
python3 -B -m unittest discover -s tests -v
python3 -B -m shadow_release.readiness
```

Discovery passed 6/6 in 3.891s. The checker printed MATCH and GO_SYNTHETIC_ONLY
and exited **1** for release refusal. Exit 2 indicates a verification or smoke
error and also refuses local GO. Treat missing output, interruption or any
unexpected result as NO_GO. There is no release-success mode.

Separate component reruns from the exact staged copies also passed.

```bash
(cd /srv/gdv2-research/validation/035-risk-state-reconciliation && python3 -B -m unittest discover -s tests -v)
(cd /srv/gdv2-research/validation/036-ml-unification && python3 -B -m unittest discover -s tests -v)
```

035 passed 35/35 in 2.387s including corrected cutoff, retry and recovery.
036 passed 7/7 in 1.995s. Counts overlap fixture coverage and establish no
performance. Preserve the original 026 result recorded in 035 and 038, 16/17,
Integration.test_cutoff_reconciliation expected UNRESOLVED and got OPEN.
026 itself was not rerun here. 035 redirects the coordinator and leaves the
old failure intact. The 014 chase, premium and other baseline disputes remain open.

## Boundaries and evidence

SHADOW-MANIFEST.json records absolute paths, SHA-256 pins and the 038 gate
record including source references and gaps. The controlling text is
/srv/gdv2-research/inputs/OPUS-BRIEF-extracted.txt §§17 and 19.15.
The 038 findings predate credit for the corrected run. Its references are
historical annotations, not additional suites executed here. 037 and 038
were reviewed as reports. No archive, holdout or production ledger was queried.

The checker verifies exact manifest bytes and staged files before candidate
imports. It assumes immutable mounts and a trusted checker and Python runtime.
The embedded hash is no independent signature. Never regenerate pins to silence
drift. Retain errors for independent review. The isolated Python child uses
a minimal environment, temporary working directory, disabled bytecode writes
and an audit hook rejecting socket and process launches. This is no OS sandbox.

The 021 synthetic builder supplies a fresh journal to 035 HardenedCoordinator.
At entry-only cutoff the book retains UNRESOLVED, invalid mark and null net.
After separate 036 freeze/evaluate diagnostics for ML01–12, re-entry remains
blocked. ML12 stays manual-review only. No shared market clock, feature or
decision contract connects these fixtures. No model-to-risk integration,
fresh feed, advisory provider, broker, order permission, service or deployment.
The intentionally frozen fixture tests containment. Actual positions remain
unverified. Any unresolved, pending, unknown or inconsistent exposure requires
quarantine and independent reconciliation before further activity.

037 reports zero verified labels across twelve tasks. Direction windows lack
authenticated availability. The 13 previously inspected sessions cannot be
a final holdout. Provisional option identities, missing quotes and 99 unresolved
probes prevent treating hypothetical exits as actual outcomes. Before fresh
shadow work, verify permissions and vintages, clocks, exact contracts and mature
labels, freeze the procedure, demonstrate joint causal replay and reconcile
positions independently. This checker cannot authorize that transition.

## Blocking checklist

Every row requires independent evidence. UNTESTED blocks equally with NOT_MET.

| Gate | State | Required evidence still open |
|---|---|---|
| G01 | NOT_MET | Resolve baseline disputes and pass full unit, integration, causality, execution and operations regressions |
| G02 | NOT_MET | Authenticate provenance, completeness, availability, expiry, strike, lot and held quote continuity |
| G03 | UNTESTED | Reproducible end-to-end manifest and leakage audit with purging and embargo |
| G04 | UNTESTED | Positive independent stateful net expectancy with adequate sample and uncertainty |
| G05 | NOT_MET | Untouched chronological holdout without tuning |
| G06 | UNTESTED | Acceptable cost and latency stress with explicit spread and execution limits |
| G07 | UNTESTED | 100% planned risk, whole lots and exposure compliance plus realized breach and gap report |
| G08 | UNTESTED | Concentration and largest-winner removal showing no excessive dependence |
| G09 | UNTESTED | At least 30 forward paper sessions, more if insufficient |
| G10 | UNTESTED | At least 50 reconciled forward paper trades without forcing entries |
| G11 | NOT_MET | System reconciliation, kill switch, health, backup restore, restart and rollback beyond 015 local drills |
| G12 | NOT_MET | Explicit production promotion approval with live permissions unchanged |
| G13 | UNTESTED | Byte-identical ledgers, risk decisions and metrics on advisory absence or failure beyond 024 standalone checks |
| G14 | UNTESTED | Recorded resolution of every concern and independent disposition |
| G15 | UNTESTED | At least 30 forward flag sessions, precision and lift against base rate with uncertainty and independent approval before even restrictive use |

## Rollback

Stop the manual checker and retain output and failures. Withdraw only the five
039 deliverables. No service, permission, model or database migration needs
reversal. Never reuse, overwrite or upgrade older journals. Legacy OPEN records
can fail corrected replay. Preserve them for investigation and use fresh
disposable studies only. Keep advisory flags inert and release blocked.
