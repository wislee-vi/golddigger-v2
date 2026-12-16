# Golddigger V2 | WP00 traceability candidate

Previous attempt failed. NOT_CERTIFIED. No acceptance or milestone change. Section numbers refer to OPUS-BRIEF-extracted.txt. §3 takes precedence over §17, then §19, then remaining requirements. MILESTONES.md substitutes optional disabled Astra. Package and gate links below identify review responsibilities only. Inventory paths and symbols are source evidence, never pass evidence. All later packages remain outside this work.

## Brief crosswalk

|§ and subject|WP|Gates|Available reference|Missing evidence or review item|
|---|---|---|---|---|
|0 Operating rules|00, all|G01–15|branch-plan.md, open-decisions.md|Owner answers, lineage and protected comparison|
|1 Scope|00, 05–06, 13|G01, G12|architecture.md|Integrated ten-player demonstration|
|2 Evidence limits|00, 08, 13|G02, G04–05, G08|progress.json, §2 pilot caveat|Valid independent sample and reconciled ledger|
|3 Safety|00–13|G01, G07, G11–12|Protected manifest, branch plan|Rule mapping, isolation and safety regressions|
|4 Authority|01, 04–06, 11|G01, G07, G13|players.OperatorX, architecture.md|Contract tests for shared state and veto precedence|
|5 Ten players|04–06, 08–10|G01, G04, G07, G11|players, hunter, reverse_star, memory, deep_mining|Bull/Bear exits, grouped support, time windows, momentum, confirmed transfers and independent QA integration|
|6 Additions and deletions|05–06, 08, 13|G01–03, G07|§6 A01–18 and D01–12, indicators, selective|Per-ID disposition, source availability, ablations and removal regressions. Unknown inputs abstain|
|7 Risk and reward|01, 04, 13|G04, G06–08|risk5.plan/gate, profiles.limit|Net R, monotone stops, equity, loss limits, profile and risk-only comparisons|
|8 Point-in-time store|02, 07|G02–03|§8, progress.json gap report|Licensed minute partitions, exact masters, quarantine and revision lineage|
|9 Execution|03–04, 06|G01–03, G06–07|sim4, paper.step|Next fills, gaps, ambiguity, held quotes, end-of-day and restart reconciliation|
|10 ML Researcher|07–09, 13|G03–05, G08|memory.analog, ml_shadow|Mature labels, four core families, five libraries, calibration and embargoed folds|
|11 Deep Mining|08, 13|G01–11|deep_mining.audit, test_memory|DT01–10 results, daily audits, counterfactuals and T01–15 evidence|
|12 Fast engine|07, 13|G01, G03, G11|cache_engine.Cache, test_cache|Partition invalidation, checkpoint parity, cold/warm timing and hit rates|
|13 Operations|10, 12|G01, G11–12|§13 schedule, historical §15 notes|Calendar jobs, locks, resource separation, health, backup and rollback drills|
|14 Suggested tree|01–12|G01, G11|inventory.md copy map|Actual integration layout, dependencies and dashboard provenance labels|
|15 Existing inventory|00|G02, G03, G11|inventory.md and both manifests|Champion, jobs, batch exits, service state and missing archives|
|16 Phased checklist|00–13|G01–15|MILESTONES.md|Phase evidence and independent dependency review|
|17 Blocking gates|13, all contributors|G01–15|Gate register below|Independent gate artifacts and decisions|
|18 Definition of done|00, 12–13|G01–15|branch-plan.md, four candidate documents|Reviewable history, reports, architecture and flow PDFs, runbook and final evidence bundle|
|19 Advisory|11, 13|G03, G13–15|§19 and tracker adaptation|OI01–08 review, hypothesis, red-team, code, anomaly, pre-market, memory and shadow records. §19.14 tests, sanitizer, versions and resolutions absent|
|20 Ordered packages|00–13|G01–15|§20 dependency table|No prerequisite sign-offs. Pin dependencies, pair changes with tests and preserve immutable failures|
|21 Handoff|00–13|G01–15|inventory.md, open-decisions.md|Full change history, command transcripts, limitations, rollback and reviewer dispositions|

§20 dependency index, with each package followed by prerequisites. Strict order still applies.

- 00 none · 01 ← 00 · 02 ← 01 · 03 ← 01/02 · 04 ← 01/03 · 05 ← 02/04 · 06 ← 05
- 07 ← 02/05 · 08 ← 03–07 · 09 ← 07/08 · 10 ← 02/07/08 · 11 ← 08/10 · 12 ← 08–11 · 13 ← all prior

## Mandatory extensions

Each filename is the supplied requirement evidence. WP and review bands follow MILESTONES.md. Gate links indicate primary dependencies. No extension evaluation artifacts were supplied.

|Source|WP|Band|Gates|Required evidence still missing|
|---|---|---|---|---|
|QUANTUM-ML.md|09|80%|G03–06|ML01–12 individual dispositions, matched classical folds, calibration, compute and negative results|
|EXPONENTIAL-LEARNING.md|07–11|60–90%|G03–05, G11|E01–10 evidence graph, reuse, experiments per CPU-hour, validated yield and recurring errors|
|DATA-ANALYSIS-QA.md|07–09, 13|60–100%|G02–08|Per-test denominators, segmentation, session bootstrap, multiple tests, alternative explanations and explicit decision|
|SELF-SUFFICIENT-NEURAL.md|07–13|60–100%|G01, G03–05, G11|Unattended cycles, drift fallback, recovery equality and matched neural/classical/hybrid results|
|PATTERN-INTELLIGENCE.md|05, 07–09, 13|50–100%|G03–06|Mature analog recall, formation lead time, calibrated barriers and p50/p95/p99 latency against exact search|
|WHAT-IF-MATHEMATICS.md|04–09, 13|30–100%|G03–07|Seeded feasible alternatives, target/stop/neither, net R, VaR/CVaR and gap/IV/cost stress|
|DIRECTIONAL-INTELLIGENCE.md|05–09, 13|50–100%|G03–06|5/15/30/60/120-minute up/down/range calibration, false flips, abstention and separate option expectancy|
|DYNAMIC-DECISION.md|03–13|30–100%|G01, G03–07|Fixed versus adaptive decisions, prior/new probabilities, churn, deterministic veto and stop invariants|
|FAIR-VALUE-FORWARD-VISION.md|05–09, 13|50–100%|G02–06|Independent bands, leave-out quote fitting, residual convergence and closed-timeframe lead/false alarms|
|AUTONOMOUS-MARKET-INTELLIGENCE.md|02, 05, 07–13|20–100%|G02–05, G11|Permitted release vintages, FII/DII timing, controlled event studies, incremental source value and offline fallback|
|UNIFIED-ML-MEMORY.md|02, 05, 07–13|20–100%|G02–05, G11–12|Desk/Dhan/Zerodha/WMR/TradeHub rights, privacy, crosswalks, duplicate handling and source ablations|

Quantum review backlog, all unevaluated here. ML01 regime fidelity kernel, ML02 bull and ML03 bear kernel SVC, ML04 handover change point, ML05 entry meta-label, ML06 strike QUBO versus enumeration, ML07 premium kernel regression, ML08 exit quantiles, ML09 duration survival, ML10 mistake clustering, ML11 held-out calibration, ML12 adaptation annealing versus equal-budget optimizer. Core families first. No hardware or external transfer assumed.

## Gate evidence register

UNTESTED means no determination by this worker. The previously invalid replay remains excluded. Minimum samples permit review only.

|Gate|Status|Evidence required and unavailable|
|---|---|---|
|G01|UNTESTED|Unit, integration, causality, execution and operations regression logs|
|G02|UNTESTED|Validated provenance, coverage, timestamps and exact contracts|
|G03|UNTESTED|Reproducible run manifest and leakage checks|
|G04|UNTESTED|Independent stateful positive net expectancy with adequate sample and uncertainty|
|G05|UNTESTED|Untouched chronological holdout and tuning history|
|G06|UNTESTED|Cost, spread and latency sensitivities with execution limits|
|G07|UNTESTED|100% planned risk, lot and exposure compliance plus realized breaches and gaps|
|G08|UNTESTED|Concentration and largest-winner removal analysis|
|G09|UNTESTED|At least 30 forward paper sessions, more if needed|
|G10|UNTESTED|At least 50 reconciled forward paper trades without a quota|
|G11|UNTESTED|Reconciliation, kill switch, health, backup, restart and rollback drills|
|G12|UNTESTED|Explicit promotion approval and unchanged live permissions evidence|
|G13|UNTESTED|Byte-identical ledgers, risk and metrics with advisory absent or failing|
|G14|UNTESTED|Every advisory concern resolved with independent decision record|
|G15|UNTESTED|At least 30 forward flag sessions, precision and lift against base rate with uncertainty and independent approval before any restrictive use|

WP00 rollback is limited to withdrawing these four new Markdown candidates. No baseline files were changed. The 10% review still lacks the architecture PDF, independent baseline and current-state evidence, and full requirements review. WP01 remains blocked.
