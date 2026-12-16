# Golddigger V2 | WP00 inventory candidate

Previous attempt failed. No acceptance decision. Scope is the read-only input snapshot under /srv/gdv2-research/inputs. The workspace initially contained only hidden infrastructure entries. No checkout lineage is established by that observation.

## Evidence inspected

- OPUS-BRIEF-extracted.txt (20 page markers), MILESTONES.md and the eleven extension files indexed in requirements-traceability.md describe intended behavior. No separate master PR or original PDF supplied.
- baseline-commit.txt names `55ef0fc624759521ce99eb3470cd938d40472e88`. No independent link to a champion binary, configuration, data revision or signed release. branch-plan.md specifies isolated work, one commit per WP, before/after protected checks and retention of failures. No branch or commit created here.
- protected-skills.sha256 has 74 distinct Markdown paths. §3 refers to 65 skills/rules. File and rule counts may differ. A rule-to-file map, protected contents, backup and independent before/after comparison are unavailable. No original path followed.
- research-baseline.sha256 has 79 unique paths. Static check with Python 3 (-B) replaced the manifest's original home prefix with local research/, hashed the copied bytes with SHA-256 and compared each digest. All 79 matched the supplied list, with 31 distinct contents. Parsed each distinct source with ast.parse without imports or execution. This establishes copy consistency only. The initial python command was unavailable.

## Copied source map

Each row is under research/golddigger-<suffix>/code/. Names omit .py. Inclusion means matching filenames only. Use the manifest per path because paper, risk5 and sim4 vary between trees.

|Suffix|Files|Contents|
|---|---:|---|
|v2-1m|16|hunter, indicators, intelligence, ml_shadow, nifty_desk, paper, research, reverse_star, risk5, selective, sim4, trend, test_hunter, test_intelligence, test_reverse_star, test_selective|
|ten-player|18|v2-1m names plus players, test_players|
|risk-profiles|20|ten-player names plus profiles, test_profiles|
|fast-model|22|risk-profiles names plus cache_engine, test_cache|
|learning|3|deep_mining, memory, test_memory|

Static review pointers in fast-model/code (line numbers refer to this copy)

- players.py 35–48 increments count when an intent is created and expires pending state by time. Verify confirmed switches separately, clearing on fill/invalidation and entry caps across books.
- risk5.py 36–42 resets the same-day side streak on a non-loss. Verify cumulative side limits separately from consecutive losses, fees in R and marked equity.
- sim4.py 475 and 558 show a stop fill branch and paper.step call. Neither establishes exact held-contract continuity, next-price timing or complete reconciliation. Check date mapping, stop timing and stale paths.
- cache_engine.py 6 initializes SQLite and counters. Missing proof includes warmup and feature-key isolation, exception-score calibration, cache parity, measured runtime and subprocess exit status.

## Reported history and gaps

§15 is historical. progress.json records zero verified milestone and NOT_CERTIFIED. Its service note and MILESTONES.md baseline note are supplied assertions. No current process list, scheduler state, logs or service health evidence for nifty-desk or trade-platform was obtained.

|Historical reference|Evidence still absent|
|---|---|
|Unified 15m benchmark and full-test-4 archive|Source snapshots, immutable results and champion reconciliation|
|1m four-strategy batch launched|Completion records and corrected ledger. progress.json invalidates the 28-session replay for missing held quotes|
|Ten-player pilot and prior test counts|Independent test logs, full sample, confirmed handovers. §2 pilots establish no edge|
|Profile comparison queued|Queue outcome, comparable sessions and separate risk-only attribution|
|Learning audit and fast benchmark launched/reported|Audit output, database, cold/warm logs, equality and incremental chain partitions|
|Operations and historical archive|daily.py, OPERATIONS.md, collection and health reports, day maps, contract masters, entitlement records and data files|

No supplied minute observations establish coverage from 2017. progress.json reports incomplete option history before November 2026. Later completeness is also unknown. No external source vintages, forward sample, independent review, delegation evidence or architecture PDF supplied. No current job status inferred from source presence.
