# Golddigger V2 | GD-004 through GD-011

Standalone research only. No integration acceptance, gate advancement or release.
Reviewed WP01 contracts and events and the eleven extensions covering quantum ML,
compounding learning, analysis QA, self-sufficiency, patterns, what-if mathematics,
direction, dynamic decisions, fair value, autonomous intelligence and unified memory.
The data scope revision permits incomplete genuine history. No market data was used.

## Calling conventions

- Build neural.evidence.Features from six consecutive completed one-minute Bar
  records, an aware as-of timestamp and a frozen candidate hash. Carry WP01
  instrument_id, observed_at, latest available_at (including revisions), close
  and source_hash for options. NIFTY is a separate underlying series.
  Caller must verify source bytes, candidate lineage, trading calendar, closed
  status and vintage. Regular IST session only. Invalid or missing windows
  raise ValueError and must suppress inference. No imputation.
- Keep outcomes separate. direction_label needs the exact future spot endpoint.
  For options supply independently adjudicated Outcome records per action,
  with availability including adjudication and at least full horizon maturity.
  Supply gross incremental INR for identical fixed units and policy assumptions.
  Bind units, barriers, action definitions, model settings and data partition
  to the candidate. Never pass WP01 net_pnl as gross or infer barrier order
  from it. Keep paper, observed and counterfactual cohorts in separate memories.
- Construct neural.model.Memory from a frozen tuple of at most 4096 labels.
  Call estimate(query, horizon) separately for 5/15/30/60/120 minutes.
  The range band is plus or minus trailing five-return population standard
  deviation times square root of horizon times frozen scale. Flat windows
  have zero width. Directional expectations are fractional moves.
- compare takes memory, horizon and up to five tuples of query, action,
  independently allowed boolean, total incremental cost INR and positive
  fixed risk INR. Position is absent or the exact open instrument ID.
  Flat has zero incremental change. Handover is a separately qualified
  hypothetical on the existing position. No opposite entry is implied.
  External risk, liquidity, capital, stop monotonicity and cooldown checks
  are prerequisites. Unknown eligibility must be vetoed. No action is selected.
- Exact Euclidean search uses five fractional returns. Optional fidelity
  distance computes product-state overlap analytically with classical math.
  Neither requires training, circuits or hardware. One closest observation
  per prior IST session, earlier timestamp breaks ties. Strict label cutoff,
  90-day window, 14-day freshness, radius .02, 10 minimum sessions and 32
  neighbors are provisional research defaults. Exact contract matching can
  leave sparse support. Similarity never supplies a probability.
- Frequencies condition on resolved neighbors. Missing or ambiguous nearby
  paths force abstention. Inspect abstain before using any diagnostic.
  Marginal Wilson bounds and seeded 256-resample session mean percentiles
  are descriptive. Loss VaR and fractional worst-5% CVaR use net INR.
  Nonpositive lower mean bound suppresses option scenarios. No calibration
  or independence guarantee. Scenario IDs are local Python representation
  digests, separate from WP01 canonical event IDs.
- neural.proposals.Queue permits three distinct single-factor proposals per
  IST day per queue, 1024 total. Single owner, no persistence or cross-process
  enforcement. Preserve one ledger across a study. No apply or promotion API.

## Evidence and limits

Python 3.12.3, python3 -B -m unittest discover -v. Initial 11 tests passed
in 0.046s. Final 12 passed in 0.030s after explicit option cost checks,
intervals, backdating checks and position scenarios. See TEST-RESULTS.txt.
The synthetic cost test changes mean from 2 to 0 when cost rises from 1 to 3.
Even at 2 the lower bound blocks the scenario. This checks arithmetic and
abstention on three constructed sessions only. No predictive conclusions.

ML01–ML12 all deferred pending validated dependencies and independent
evaluation. No neural training, fair-value pricing, acquisition, replay,
stress simulator, latency benchmark or operational recovery validation.
Next research test would compare both distances against persistence and
unconditional frequencies on identical purged, embargoed development folds,
measuring coverage, calibration, log loss, cost sensitivity and session
uncertainty. Keep final holdout isolated. No champion change.
