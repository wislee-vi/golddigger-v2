# Golddigger V2 advanced directional research

Offline shadow study only. No promotion, configuration writes, orders, broker
connections or model updates during inference. Every comparison remains
`human_approval_required`, including favorable results. Independent review
and explicit human approval are required before any proposal can advance.
There is no apply or approval method. Keep the existing 007 proposal ledger
for deduplication and the three-per-IST-day cap. This package generates no
queue entries and grants no release approval.

## Protocol

Use validated 007 Features and direction Outcome objects by attribute.
No sibling package is imported. The caller must verify the six closed bars,
their actual availability, calendar, source hashes, vintage and frozen
candidate lineage. Invalid inputs or exceptions must suppress inference.
Only NIFTY fractional moves are supported. The label band is one population
standard deviation of the five returns times the square root of horizon
minutes. The endpoints belong to range.

1. Reserve final holdout externally. Predeclare IST midnight boundaries and
   one fixed evaluation minute per session. Call
   `fit(rows, horizon, candidate, calibration_start, test_start, kernel)`
   separately for each horizon and kernel. Supply a tuple of at most 4096
   pre-test outcomes. The fold rejects duplicate minutes and test rows.
   Labels must mature and become available strictly before the next boundary
   minus one calendar day. A full embargo day separates sessions even for
   the longest horizon. Calibration takes the last eligible observation per
   day. Repeat with fresh boundaries for walk-forward development.
2. Exact search keeps one closest match per prior IST date within 90 days
   and radius 0.02. Earlier minutes win within-day ties, newer sessions win
   across days. Keep 10–32 sessions including adverse moves. The newest
   match must be within 30 calendar days to accommodate the separate
   calibration period and weekends. The last supported calibration session
   must be within 14 days. The study expires 14 days after test start.
3. Euclidean and fidelity models each average Laplace-smoothed counts and
   Gaussian-weighted votes. Fidelity uses the product of squared cosines
   of arctangent differences as a classical product-state overlap. This
   quantum-inspired calculation runs on a CPU without circuits, hardware,
   cloud services or any assumed advantage. Neither model is a trained
   neural network. No ML01–12 capability is qualified for release.
4. A five-value temperature search minimizes calibration log loss on at
   least ten supported sessions. `study.predict(query)` reports probabilities
   in up, down, range order, one minus peak probability as uncertainty,
   unweighted empirical move summaries, evidence and local version digest.
   Below 0.60 peak probability abstain. Drift blocks inference if the last
   ten calibration sessions' mean return or volatility summaries shift
   over three training standard deviations with a 1e-6 scale floor.
   This frozen check misses later changes and is sensitive to outliers.
5. `compare(euclidean, fidelity, rows, as_of)` requires one matured outcome
   per evaluation date with strict availability. Brier, clipped log loss,
   top-class reliability bins and calibration error use common scoreable
   rows including uncertain predictions. Coverage counts non-abstentions
   separately in model order. Prior and smoothed momentum baselines use
   the same paired rows. Empty intersections return no scores.
6. Call `decide(models, query, allowed=True, previous=prior)` in closed-bar
   order with a fixed tuple of horizons from 5/15/30/60/120 and reset each
   session. Only explicit external clearance permits a view. Require
   consensus, 0.70 to change versus 0.60 to maintain, and three minutes
   between changes. Unknown clears the view. Archive outputs externally
   for replay. Direction conveys no option profitability or trade authority.

## Verification and gaps

Run `python3 -B -m unittest discover -s tests -v`. Eight synthetic tests
passed. A separate offline smoke check used staged 007 Bar, Features and
direction_label across all five horizons. Fixtures use artificial calendar
days solely to test behavior. No real market evaluation, predictive claim,
latency benchmark, session bootstrap, option scenarios, transaction costs,
persistent registry, final holdout evaluation or production acceptance.
Thresholds are provisional. Correlated votes and small calibration sets can
produce overconfidence. Drift and calibration require independent validation.
