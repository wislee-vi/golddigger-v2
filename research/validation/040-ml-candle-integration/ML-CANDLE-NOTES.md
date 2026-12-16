# Offline ML candle integration

GD-001–GD-019 research only. **NOT_CERTIFIED**. The original OPUS brief §§10 and 17 and the 039 release restrictions remain in force. Fresh shadow and production remain NO_GO. Risk reconciliation acceptance stays deferred. No policy, gate, strategy or protected snapshot changed.

## Reproduce

From this directory with the staged read-only /srv/gdv2-research tree run

    python3 -B -m ml_candle.adapter
    python3 -B -m unittest discover -s tests -v

The first prints the observed report. The second passed 5/5 in 12.096 seconds with zero failures. Tests cover missing files and pin mismatch, native clocks and returns, invalid windows and cutoff, complete report reproduction with fitting forbidden, and an isolated synthetic ML01 fit through challenger and baseline. That fixture generates its own 60 artificial price sequences and template classes without reading candles. Only 59 enter development. No fixture artifact enters observed evaluation.

## Observed path

The adapter verifies the 036 and 037 module bytes before loading. 036 verifies its six native dependencies. 037 supplies bounded reads, archive pins, IST grid and OHLC checks. The JSON records hashes and a digest of ordered query representations. Hashes identify extracts only. Full index files are read for integrity and JSON decoding. Processing stops at the first start dated November 25, 2026 IST or later in each ordered series. No holdout features, fitting or scoring. Options files are unused.

NIFTY and VIX each have 21,070 aligned development bars on 57 dates. VIX checks alignment only. Excluding November 8 (70 bars) leaves 21,000 bars across 56 complete sessions from September 1 through November 23. Missing whole dates cannot be established without a calendar. Five warmup bars per session leave 370 decisions daily, 09:21 through 15:30 IST inclusive, or 20,720 calls. Overlapping windows are dependent.

Each start is an epoch second. Simulated availability and decision time equal bar close (start plus 60 seconds), converted to UTC epoch minutes. ML01/02 use these minutes as ticks with IST YYYYMMDD session IDs. Six consecutive NIFTY closes feed native Snapshot and features (five- and three-step moves, path efficiency, return dispersion and drawdown from window high). ML03/04 use native Window with five fractional returns timestamped at the later close. No lookahead or overnight carry. Original publication, ingestion and revision times are unknown. The simulated clock cannot establish point-in-time availability.

036 freeze({}) runs once. Each evaluate call receives four native queries and returns twelve results. ML01–04 each abstained 20,720 times with missing_labels (82,880 total). This occurs before predictor invocation. ML05–12 each returned missing_input 20,720 times (165,760 total). The report lists the missing evidence per omitted ID. Even the fit-free ML06 needs verified contracts and costs. No authenticated labels, predictions, performance estimates or option outcomes. 037 retrospective direction cannot label these tasks. 036 accepts synthetic development only. Future observed fitting needs a separately reviewed interface and authenticated task-specific evidence.

## 017 boundary

In unified/coordinator.py, _step calls unified/adapters.py direction with models, spot, frame and previous state. It requires exact neural_advanced.Study instances and a neural.evidence.Features spot matching NIFTY, frame time and candidate hash. It calls decide and expects state with an end time. A 036 frozen evaluator takes a dictionary of Query objects and returns a dictionary of Result objects. Neither interface supplies the other's types or provenance. Coordinator.run also reaches reservation and potentially _execute. No compatible execution-free coordinator hook was found. No 017 call, fabricated validated frame, joint replay or gate credit is claimed.
