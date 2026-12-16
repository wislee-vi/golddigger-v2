# Risk reconciliation candidate

Synthetic GD-001–GD-019 research only. No promotion or change to risk policy.
The local OPUS brief §§5.8, 7 and 9, the 30% milestone, data scope,
dynamic decision and what-if extensions require causal accounting and a
failed evaluation while exposure remains unresolved.

## Reproduction

The staged 026 RISK-STRESS.md failure record and 008, 017 and 021 notes
describe the same cutoff. No separate historical .log file was found in
the research tree. I reproduced the failure from the unchanged sources
with these Bash commands in a CPU-limited shell.

```bash
ulimit -t 30
v=/srv/gdv2-research/validation
(
  cd "$v/026-risk-stress" || exit 1
  export PYTHONPATH="$PWD:$(echo "$v"/0{03..17}-* | tr ' ' ':'):$v/009-strategy-players/tests:$v/013-candle-replay/tests:$v/017-unified-research/tests"
  python3 -B -m unittest discover -s tests -v
)
```

Original run, 17 tests in 0.622s, 16 passed and one failed.
Integration.test_cutoff_reconciliation reached test_risk_stress.py line 186.

```text
self.assertEqual(s.book.position.state.status, c.Status.UNRESOLVED)
AssertionError: <Status.OPEN: 'OPEN'> != <Status.UNRESOLVED: 'UNRESOLVED'>
```

008 and 021 call LittleRat.observe for missing evidence only when the
engine clock has advanced beyond book.last. At entry-only cutoff they
coincide. The 017 player freezes and the engine blocks, but matching
position identity and balances alone let OPEN survive. 021 journals that
same discrepancy.

## Transition and evidence

UnifiedCoordinator and HardenedCoordinator keep the staged constructors
and run methods. Their shared execution hook runs after settlement and
before journal capture, including during 021 replay. Only an unresolved
result with a matching held entry, block and player freeze qualifies.

006 Holding permits equal-time state transitions. LittleRat.observe
requires strictly increasing observation times. The public freeze_cutoff
function uses immutable dataclass replacement with WP01 PositionState
validation for OPEN → UNRESOLVED at the last consumed boundary. The
reason MISSING_QUOTE denotes absence of executable continuation within
the study. It makes no claim of a provider outage. Timestamp and availability
equal the book clock. The canonical SHA-256 digest binds cutoff-v1, candidate,
opportunity, entry source, prior state source, clock and requested horizon.
A later missing bar retains the staged observe timestamp and source.

The transition invalidates the mark without changing either equity curve,
position reference, entry, stop, plan, initial risk, fees or counters.
It emits no fill or P&L. Identical freezes are idempotent and conflicts
raise. EXIT_PENDING breaches bypass the transition. There is no automatic
unfreeze, inferred close or new entry. A real reconciliation procedure
remains outside this candidate.

## Verification and limits

From this workspace run `python3 -B -m unittest discover -s tests -v`.
35 passed in 2.407s, zero failures or errors. All 17 staged 026 tests
are inherited unchanged. Only the 017 fixture constructor is redirected
for integration tests. Standalone stress tests exercise the original WP04.
The suite also runs the 021 hardening tests against the candidate and
checks missing evidence, cutoff provenance, blocked retries, restart,
breaches, duplicate events and preservation of a prior mark and stop.

Tested with Python 3.12.3 and SQLite. New code uses standard library and
staged modules only. The loader adds validation trees 003–013, 017, 021
and 026 plus fixture directories. Unchanged 006 imports preinstalled
PyYAML 6.0.1 to read hash-pinned 003 profiles. No packages were installed.

The adapters depend on the staged private _execute hook. 017 has no durable
restart. 021 requires exact history and a fresh store. A legacy OPEN outcome
can fail the corrected replay digest check. No journal migration is attempted.
The original staged failure remains reproducible. These synthetic tests
provide no market performance, live execution or release evidence.
