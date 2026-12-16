# Golddigger V2 · WP05/06 standalone research candidate

**NOT_CERTIFIED**. No integration acceptance, experiment, replay, benchmark,
market data, network, credentials, service, order path, alert or protected-rule
change. No commits. Roll back by removing only the seven additions below.

## Scope and inputs

Read the extracted 20-page brief, DIRECTIONAL-INTELLIGENCE.md,
DYNAMIC-DECISION.md, reviewed WP01 records and baseline, and staged WP03/04
notes. Compared the copied ten-player players.py and hunter.py. Only reviewed
WP01 core and the standard library are runtime dependencies.

- WP05 in players/evidence.py and players/directional.py implements Indicators
  Friend, Golden Hour Window, Big Bull and Big Bear. Each Leg supplies one
  exact WP01 close, its structural plan, precomputed signed evidence and
  externally validated eligibility. Positive signs mean rising underlying,
  including relative CE vs PE response. Room, relative volume and displacement
  are specific to the leg. Spot positioning uses a time-weighted typical-price
  proxy. Supply option VWAP only from real traded volume. OI never votes.
- WP06 in players/handover.py and players/coordinator.py adds Reversal Star
  and Operator X. Shooting Star in directional.py flags directional priority
  only. players/__init__.py exports the API. tests/test_players_v2.py and
  PLAYERS-NOTES.md complete the change.
- Upstream must attest session/calendar, exact monthly listing, liquidity,
  provenance, closed features, genuine premium history and frozen as-of
  scenarios. Frame.source_hash must cover the whole input inventory including
  prior dependencies. Hash format and joins cannot prove provenance. Leave
  validated false on missing proof, quarantine or out-of-distribution inputs.
  Never feed unverified Dec 15 observations. No raw indicator calculation,
  option mapping, calibrated model, label generation or scenario engine here.

## Decisions and limits

Call OperatorX(risk).step(frame, state) once per completed minute with a
trusted immutable State, initially empty only for a new stream. Persist inputs,
prior state and Result together for the audit trail. Replay the same input
against the same prior state for deterministic retries. Events must advance
strictly. Apply confirm(event, state) separately for a trusted full paper fill.
A fill consumes its timestamp. Resume bar decisions at the next minute.
Immediate duplicate fills are idempotent and older events rejected. No durable
ledger, locking, partial fills, crash recovery or unresolved-position repair.

- IST observe 09:15–09:30, golden [09:30,09:45), [11:30,12:00),
  [13:00,13:30), caution otherwise until 14:45 exclusive. Require room for
  next-minute entry. 15:30 produces exit advice only. Earlier flattening,
  barrier ordering, exact fills and reconciliation belong to execution.
- Readings carry source, observation, availability, lookback in minutes and
  units. Require latest completed session-aligned 3/5/15/30/60 bars and current
  minute elsewhere. Missing or conflicting votes earn no support and remain
  unknown. No renormalization. The §6 grouped score uses provisional 75/85
  research filters independently of baseline risk. Early pressure or continuation
  needs explicit upstream eligibility and a recognized route. Require structure,
  pressure, momentum or proxy confirmation, signed regime, responsive premium,
  room >=1.5 ATR and displacement <=4 ATR. Longer opposing context requires
  short confirmation and proxy transition. Two eligible sides abstain.
  Shooting Star requires 85, four groups, acceleration >=0.15 ATR, expansion
  and participation. The 90+ flag also requires quality and proxy support.
  Neither changes exposure. No failed-retest route.
- Optional frozen underlying forecasts cover 5/15/30/60/120 minutes. Keep
  each separately, with up/down/range probabilities, move, ordered quantiles,
  uncertainty, invalidation and at least 20 prior sessions (provisional).
  Missing or invalid horizons abstain. Compare prior and new State.forecasts.
  Scores are uncalibrated. Forecasts are shadow only. The rule fallback uses
  externally supplied positive net expectancy versus flat and positive tail
  loss in INR for the intended size. Risk must verify these against actual size.
- Risk is a pure synchronous independent evaluator (proposal, signal, state)
  returning a matching same-time WP01 RiskDecision. Absent risk blocks entry.
  No mutable WP04 adapter assumed. Profile, streak, drawdown, liquidity,
  current account checks and tighter caps remain mandatory upstream. Local
  ceiling checks use ₹100,000 starting capital, ₹5,000 risk, ₹10,000 daily
  and ₹15,000 ISO weekly net loss budgets, net RR >=2, premium plus fees,
  exact monthly offsets 1 or 2, six entries and two net losses per side per
  IST day. No aggressive RR exception or baseline peak stop inferred.
  Slippage 0.5% per side for planning, slipped event prices for accounting,
  ₹100 total fees. Actual gaps can breach limits. Adverse fills latch exit.
- One reservation blocks further proposals until fill or confirmed cancellation
  by ID. Timeout alone never releases it. Missing held marks latch unresolved.
  Stops are never loosened. Tighten advice starts at net 1R, trail at 1.5R.
  Bear additionally suggests booking at 2R, profitable 30 minutes or weakening
  after 10 profitable-position minutes (elapsed since entry with current net
  profit). Little Rat owns prospective stop calculation and application.
- Two consecutive eligible opposite closes with 3m, proxy transition, regime
  and premium confirmation can request exit. Confirmed exit starts the clock.
  A matching watch must survive observed frames. Requalify after 15 minutes
  with fixed expiry at close +20 minutes, never extend on retry. Invalidation
  or expiry restores ordinary 30-minute cooldown. Only matched entry fills
  increment switches (six/day) and directional counts. Fresh ordinary entries
  after cooldown are separate. Exit can end flat.

## Synthetic checks and open work

From candidate root, initial causality test before implementation

    PYTHONPATH=/srv/gdv2-research/inputs/wp01-reviewed python3 -B -m unittest discover -s tests
    ImportError: cannot import name 'Frame' from 'players' (unknown location)
    Ran 1 test in 0.000s
    FAILED (errors=1)

Intermediate verbose runs with -v passed 9 tests in 0.081s and 14 in 0.098s.
Final expanded run

    PYTHONPATH=/srv/gdv2-research/inputs/wp01-reviewed python3 -B -m unittest discover -s tests
    ...............
    ----------------------------------------------------------------------
    Ran 15 tests in 0.160s

    OK

| Gates | Status | Evidence |
|---|---|---|
| G01 | NOT_MET | Reviewed WP01 notes retain WP00 test_selective.Test.test_valid failure. Standalone checks only. |
| G02–G15 | UNTESTED | No integration, historical validation, independent review or forward evidence in this task. |

Pending WP02–04 acceptance, full action and cost comparisons, causal historical
coverage, ablations, purged folds, calibration, churn, latency, false flips,
drawdown and tail analysis. No performance inference from synthetic tests.
Review cooldown overlap, thresholds, 15:25 versus 15:30, marked versus closed
drawdown and session gaps before integration. External advisory processing
remains disabled pending licensing and approval.
