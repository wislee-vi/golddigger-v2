# GD-001–019 offline integration study

**NOT_CERTIFIED. G01 remains NOT_MET.** No other gate evaluated or advanced.
The independent 014 review leaves chase and premium assertions disputed.
No patches applied, policy changes, live inputs, orders, or promotion.

## Reproduce offline

Run from 017 in Bash with the sibling candidate trees, Python 3.12.3 and
the existing PyYAML installation. The last two test paths supply constructed
fixture builders only. No runtime import depends on a test.

```bash
export PYTHONPATH="$PWD:$(echo "$PWD"/../0{03..16}-* | tr ' ' ':')"
for d in ../0{03..13}-* ../0{15,16}-*; do
  (cd "$d" && python3 -B -m unittest discover -s tests) || exit 1
done
PYTHONPATH="$PYTHONPATH:../009-strategy-players/tests:../013-candle-replay/tests" \
  python3 -B -m unittest discover -s tests -v
```

All 18 unified tests passed. Separate staged suites passed in directory
order with 10, 16, 15, 17, 12, 17, 15, 8, 9, 9, 12, 8 and 8 tests.
014 contains a review and patch harness, excluded from discovery. Its baseline
was not rerun. The initial unified fixture failed the 011 arbitrage check.
The final constructed snapshot uses zero carry. No validator changed.

## Synthetic end-to-end path

Use a fresh single-writer Coordinator(db, candidate, memory, units, store,
models=()) per synthetic study. Supply a WP02 synthetic SQLite archive,
frozen 007 Memory for a fixed quantity and cost scenario, and a separate
012 Store. Call run(frame, evidence, snapshot, openings, until, spot=...)
in strictly increasing decision order after the last consumed timestamp.
Tests show the complete setup. The caller must freeze and attest the entire
as-of input inventory under Frame.source_hash, including configuration,
model lineage, sessions, monthly listings, signed player readings, scenario
expectancy, tail risk and liquidity. Checksums alone cannot establish these.

- 009 OperatorX evaluates both sides supplied in a frame. Its callback sends
  one proposal to 006 LittleRat using the pinned baseline. Supply exact
  Evidence matching player name, score, decision window and monthly contract.
  Regime and exceptional verification need external evidence. A star alone
  never grants exceptional sizing. No inferred hunter eligibility.
- 008 reads six available exact option closes through 004. The last must
  match the proposal. 012 Cache stores the return window. A delayed historical
  revision outside its cache minute fails closed. The 011 Snapshot uses the
  complete WP01 instrument_id as symbol plus matching IST expiry date, side,
  strike and lot. The caller verifies expiry time. Missing or abstaining
  valuation leaves the synthetic study incomplete, including band overlap.
  Neither under nor over determines direction or size. No mapping from
  fair value to physical expectancy or executable depth exists.
- 007 evaluates the existing five-minute enter scenario with slipped gross
  outcomes and INR 100 fees. Optional 010 studies take separate as-of NIFTY
  Features only. Missing spot or models yields no shadow. Unknown remains
  unknown. No conversion to player Horizon, options forecast or permission.
- 012 records decision-time abstentions and delayed reservations before
  looking at openings. When no cache key exists the external reference is
  the frame inventory hash. Empty frames have no instrument audit row.
  Counterfactual eligibility stays false. The in-memory journal retains
  player results, shadow, valuation, neural output, outcome and final state.
  No label, model update, performance attribution or durable fill ledger.
- Only independent synthetic 008 Opening records at the exact next minute
  with matching identity, time and capacity permit entry. Never substitute
  volume, quote depth, a diagnostic estimate or OHLC. Entry is booked before
  reading the first close. 008 exposes no public continuation after a risk
  reservation, so the adapter uses its private _settle after confirming the
  same 50 bps entry in both books. This version-sensitive join avoids a
  second risk decision. 005 applies the standing bracket with adverse
  ordering. Completed volume bounds synthetic intrabar assumptions only.
  The consumed clock includes confirmation even for a gap priced at open.
- Confirmations reconcile position, last closed fill, equity, daily and
  weekly net, entries, losses and switches. Unfilled reservations cancel.
  Missing held evidence or cutoff retains exposure and blocks reentry.
  At entry-only cutoff 006 can still show OPEN with an invalid mark while
  009 flags unresolved. No later observation is fabricated. Breaches leave
  exit pending. Adapter exceptions propagate and freeze the study. Rebuild
  from trusted inputs after investigation. There is no atomic recovery.

The constructed 400-unit target returned INR 19,400 net and the double
touch returned −4,480. These verify arithmetic only. The bracket consumes
the held interval. Continuous player management, tightening, reversal,
handover execution, partial fills and restart remain unsupported. No
substitute exit logic was added. 015 manual operations and 016 rendering
remain separate pending reconciled persistent records and sanitized reports.

## Retrospective diagnostics

retrospective(directory, instrument_id) delegates to 013 load and run.
It has no book or learning handle. The default NIFTY output describes
underlying movement. Exact option scenarios retain estimated_only,
unknown liquidity, BLOCKED executable replay and promotion false. The 013
diagnostic rule is isolated from player decisions. Only a synthetic archive
exercised this interface. No genuine market sessions, historical performance,
forward evidence or independent acceptance were established.
