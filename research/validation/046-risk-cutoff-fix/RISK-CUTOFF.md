# Risk cutoff reconciliation

Run `./validate.sh` as an ordinary user with the staged tree at
`/srv/gdv2-research`, Bash, GNU patch, coreutils, sed, diffutils and Python
3.11 with the staged dependencies including PyYAML. The runner rejects root,
uses private temporary copies, disables bytecode writes, verifies source
hashes and removes its copies on exit. Synthetic research only. No deployment.

## Failure evidence

Both pristine 026 and 026 with the approved 041 patch pass 16 of 17 tests.
The sole failure is `test_risk_stress.Integration.test_cutoff_reconciliation`.
On the 041 copy, line 188 reports

```
self.assertEqual(s.book.position.state.status, c.Status.UNRESOLVED)
AssertionError: <Status.OPEN: 'OPEN'> != <Status.UNRESOLVED: 'UNRESOLVED'>
```

The validator prints both tracebacks and checks the failing identity, assertion
and status mismatch. It also reproduces the original 041 selector evidence
in a separate copy (test_valid, the three hunter-enabled failures, then the
014 no_chase and two premium subtest failures). These expected failures
remain visible. The corrected suites must exit successfully.

## Change and scope

At an entry-only cutoff there is no later observation to update the holding.
Settlement blocks the engine and flags the player unresolved while the risk
record still says OPEN. The incremental patch runs the 035 reconciliation
inside the default 017 and 021 settlement paths before commit, including
journal replay. The 035 adapter classes inherit that behavior once. The local
imports avoid a cycle with those adapters. All three packages must be present.

The existing 035 freeze validates the position and clock, records MISSING_QUOTE
at the last book boundary and invalidates the mark. A real missing held quote
already observed by WP04 keeps its original timestamp and source hash. Neither
case invents an exit, P&L, mark or cooldown reset. A breached fill remains
EXIT_PENDING. No strategy, profile, sizing, loss or entry rule changes are
included in risk-cutoff.patch. The approved 041 policy remains in force.

## Non-root results

The runner compares the cutoff method with pristine 026 and the entire stress
file with its 041 copy after applying the fix. The original method passes
individually and again in the full stress suite.

| Corrected suite | Passed |
| --- | ---: |
| 041 policy, config, risk, players, unified, hardening and 035 | 106/106 |
| v2 selector and baseline discovery | 26/26 |
| 026 stress | 17/17 |
| Additional default-coordinator cutoff tests | 3/3 |

The suites cover single exposure, reservations, seventh entries under 041,
side losses, strategy streaks, 15/30-minute cooldowns, budgets, absent entry
quotes and gap breaches. The additional tests check retained exposure and
provenance, idempotent restart and blocked reentry with a later opening quote.
Restart coverage uses synthetic journal replay with the same input availability.
