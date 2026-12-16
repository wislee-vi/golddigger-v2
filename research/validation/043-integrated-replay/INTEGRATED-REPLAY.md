# GD-001–019 offline integrated replay

**NOT_CERTIFIED · integrated acceptance withheld · fresh shadow and production NO_GO.**
Priority 1 risk reconciliation acceptance remains deferred. The observed path
stopped at qualification. No position existed on which to establish real
settlement, recovery, costs or profitability.

## Observed development run

| Stage | Count | Interpretation |
|---|---:|---|
| NIFTY and VIX | 21,070 each | Aligned one-minute candles, including 70 on Nov 8 excluded from decisions |
| Complete sessions | 56 | 375 bars each, five warmup bars per session |
| Decision closes | 20,720 | Six contiguous NIFTY closes per window, VIX for alignment |
| ML01–04 | 82,880 | Missing labels |
| ML05–12 | 165,760 | Missing inputs |
| Predictions | 0 | No fit, substitution or adaptation |
| Option archive before cutoff | 78,631 | 5,622 distinct minute starts |
| Decisions with option candles | 5,550 | 15,170 index-only windows |
| Individual screens | 77,690 | 38,842 calls and 38,848 puts |
| Qualified legs and proposals | 0 | All 20,720 coordinator steps returned data_quality |
| Risk decisions and execution calls | 0 | Neither downstream stage reached on observed inputs |
| Bid/ask quotes and estimated fills | 0 | OHLC cannot establish open capacity or spread |
| Held gaps, unresolved and closed positions | 0 | No exposure |
| Applied costs | INR 0 | Net result unavailable, recorded as null |

The harness verifies the 037 archive pins and uses 040's simulated close
clock. The cutoff excludes Nov 25, 2026 IST onward from calculations.
Whole files are decoded for integrity. Original publication, ingestion and
revision times remain unknown. The ordered ML query digest matches 040.
The JSON includes overlapping rejection counts, archive hashes and a digest
joining the inputs, ML reasons, per-key screens and coordinator outcomes.
The candidate digest covers runner bytes and the 041 patch digest only.

Each NIFTY option key includes provisional expiry, exact strike, side and lot.
The archive lacks provider-confirmed identity and an attested monthly listing.
No relative strike roll, nearest match, forward fill or inferred expiry is used.
Across all pre-cutoff option rows except session-final starts, **1,251 of
78,421** next-minute checks lacked that key. This is a separate retrospective
coverage audit after decisions. It includes warmup and partial-session data.
A missing candle alone cannot establish a missing held quote.

## Boundaries of the integration

- **040 and 036** supply a frozen, empty-development evaluator. Its results
  share the decision clock with strategy and are logged as shadow diagnostics.
  No abstention becomes a directional vote or a 017 Study.
- **009** screens every matching candle with the native directional and
  additional listing, liquidity, bracket and scenario checks. The only derived
  reading is adjacent same-key premium direction, signed for calls and inverted
  for puts. Missing prior candles leave it unknown. Stops, targets, routes,
  liquidity, listing and scenario evidence remain absent. Rejections describe
  evidence gaps and cannot measure strategy selectivity on a verified feed.
- **035 over 017** receives an unvalidated frame with no admitted legs at
  each close. The native coordinator runs OperatorX and checks the 006
  LittleRat book against player state. Its 008/005 candle execution path
  stays behind those gates. No synthetic database, opening quotes or capacity
  are supplied for observed data. The constructor's fixed 65 units are inert.
  The baseline cost model assumes 0.5% adverse slippage per side and INR 100
  round trip. Candle fills would be estimates. A held gap or exhausted stream
  must preserve exposure as unresolved, block re-entry and leave exit and net
  unknown. The synthetic suite exercises this separately.
- **041** was independently staged in policy-independent-review.ixjODf.
  The snapshot, patch, composed log, exit and cross-layer test were checked.
  The runner applies the single patch with zero fuzz to disposable copies.
  All 18 composed checks passed locally, including seventh-entry quote
  exhaustion and lockout. The original independent run recorded 106 and 26
  passes in separate suites but only 16/17 legacy stress passes. At cutoff
  the legacy book remained OPEN instead of UNRESOLVED. The 035 composition
  is diagnostic only. No historical failure or acceptance gate is cleared.
- **042** documents synthetic adaptive tests only. Its shifted-label trigger
  and calibration search supply no authenticated labels, independent improvement
  evidence or fresh holdout. No model update was imported.

## Reproduce

From this directory with the staged read-only /srv/gdv2-research tree,
Python 3.12, PyYAML and GNU patch available locally, run

    python3 -B -m integrated_replay.runner
    python3 -B -m unittest discover -s tests -v

The first prints JSON to stdout and synthetic test status to stderr. The
second repeats the run and compares the entire saved report. Missing or
mismatched required evidence, patch failure, composition failure or unexpected
observed transitions abort the run. No fallback policy is selected. Only
temporary copies and in-memory state are used. No external service is needed.
