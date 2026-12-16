# GD-011/012/013 adaptive validation

**Research only · NOT_CERTIFIED · fresh shadow and production NO_GO.**
Seven offline tests passed. The mechanics support review of synthetic proposals.
No verified point-in-time labels or fresh holdout exist here. Predictive improvement,
observed drift, safe live adaptation and release eligibility remain unestablished.

Run `python3 -B -m unittest discover -s tests -v` from this directory with
Python 3.10+ and SQLite. The harness checks SHA-256 pins under
`/srv/gdv2-research/validation` for 012 store, cache and proposals, 036 models,
037 readiness notes and 040 results. The 036 registry checks six native sources
including 034. All were available. Missing or changed dependencies block the
affected checks without fallback. Hashes establish snapshot identity only.

## Synthetic development

- 034 through 036 uses 20 training and 20 calibration rows, one per artificial
  UTC day with a skipped day between blocks. Five features depend on day alone.
  Outcomes mature after 300 seconds. Prevalence stays at 50% in the control
  and rises from 50% to 75% in the shifted case. Only the latter triggers
  ML12's absolute shift threshold of 0.20. This measures label mix alone.
- With seed 11 and 24 evaluations per search, annealing selected mask 2
  with tuning Brier 0.250347715. Random search selected mask 16 with
  0.250340201. **Annealing lost** on this fixture. Calibration was used for
  selection. These scores give no independent performance evidence. The
  original 034 budget test failure from swapped output fields remains part
  of the evidence history. This run uses the corrected snapshot.
- ML11 abstained on the shifted zero-vector query at about 0.50048 maximum
  probability, below 0.60. Both models rejected late maturity, equality at
  the one-day embargo boundary and observed or holdout partitions. A short
  calibration block gave insufficient support. ML12 rejected pre-cutoff,
  future and mismatched availability. Flipping a later synthetic test label
  left both searches unchanged. This perturbation supplies no fresh holdout.
- 012 in-memory SQLite linked a five-minute label to a six-bar feature.
  Minute four was rejected. Delayed feedback first appeared at minute seven.
  A duplicate failed. The loss generated no mistake or proposal. A separately
  recorded rejected finding expired at minute nine and remained readable
  historically. Feedback left frozen outputs unchanged. No automatic feedback
  ingestion into training was exercised. The 012 cache's prior failure to
  outperform bypass remains unresolved.

## Review and rollback

ML12's frozen proposal and nested search reject assignment and retain
`manual_review_required`. The separate 012 queue keeps `review_pending`
and a single bounded factor per proposal. It rejects holdout input, support
below ten and a fourth proposal per IST day. SQL update and delete attempts
failed without changing the three records or baseline. The existing 1,024
database cap remains in place and was not stress tested. Ordinary API and
SQL protections provide no administrator-proof tamper guarantee.

Rollback here means discarding a separate experimental fit and replaying the
retained frozen model. Results including fit hashes matched with fitting
disabled and after a deterministic rebuild. No deployed state was changed
or restored. Neither review status grants approval. No promotion or application
interface was added. Independent validation, risk veto, manual release review,
WP09 gates and deferred risk reconciliation remain in force.

## Observed exploratory evidence

037 reports zero verified point-in-time labels across all twelve tasks.
Publication, ingestion and revision histories are missing. Retrospective
direction cannot substitute for authenticated outcomes. The 040 aggregate
was checked without reading candles or fitting models. Its simulated clock
excludes dates from 2026-11-25 IST onward. Across 56 complete sessions,
20,720 calls yielded 82,880 missing-label abstentions for ML01–04 and
165,760 missing-input abstentions for ML05–12, including no authenticated
adaptation fold. Zero predictions and zero authenticated labels leave no
observed feedback or score to compare. No raw replay, new split, gate credit
or change to shared artifacts occurred.
