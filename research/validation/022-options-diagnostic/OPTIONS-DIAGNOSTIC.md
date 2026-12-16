# Retrospective option candle diagnostic

**NOT_CERTIFIED · executable replay BLOCKED · no promotion.** This fixed
probe is independent of the official GoldDigger strategy. Provider expiry
identity and original vintages remain unverified. No actual fills, capacity,
bid/ask evidence, or point-in-time availability are established.

## Sample and missing observations

The observed-options manifest SHA-256 matched candles.json
(`c67ca41ff8015b3c6d1a93333d636159e7e9346828f8202ec76d8ba985320ec8`).
All 146,280 rows span 28 supplied sessions from 2026-11-02 through 2026-12-11,
164 provisional keys and 703 independent key-days. JSON key order is
session, provisional expiry, strike, side, lot. Times are IST minutes since
midnight. Each sessions value counts distinct observed minute starts.

Across 703 × 375 possible key-minutes (09:15 through 15:29), 117,345 of
263,625 lack a candle. This includes periods outside sampled strike coverage.
Only November 5 lacks minutes across all keys (09:15–09:17). This grid
cannot establish outages, absent sessions or the full listed universe.
All 146,280 rows lack bid/ask quotes. Missing observations below refer to
exact-key candles.

Scanning through the first signal or cutoff yielded 7,121 usable and
63,866 incomplete overlapping windows. Of 128 key-days without a signal,
86 had no usable window. Of 575 signals, 12 lacked the intervening candle
and another 9 lacked the entry candle. Of 554 assumed entries, 99 stopped
at the first missing held minute with unresolved exposure. The remaining
455 closed by timed exit (447), stop (6) or adverse opening gap (2).
Incomplete paths have null net under every cost assumption. Missingness
can bias the complete subset. No combined portfolio result is defined.

## Fixed rule and assumptions

Following the 013 diagnostic timing and 017 separation from execution,
scan once per key-day from 09:30 through 14:43 inclusive. Require six
consecutive completed minutes and the last close strictly above all five
prior closes. Use only the first qualifying signal. A 09:30 decision
requires the 09:30 bridge bar and uses the 09:31 open for one long lot.
Never retry, interpolate, substitute another key or carry across sessions.

I chose a 15-bar horizon including entry. Check each open first, taking
an adverse gap at open and capping favorable gaps at 120% of raw entry.
Otherwise use the 90% stop before the 120% target on a double touch.
If neither triggers, use the fifteenth close. JSON exit_bar labels the
interval start. These are hypothetical references from OHLC only.

## Cost sensitivity

For each complete record, estimated net INR equals lot times
(sell − buy − (sell + buy) × bps / 10000) less one round-trip fee.
Decimal strings retain unrounded estimates. Counts describe the same
455 independent probes under each assumption. None broke even.

| Adverse bps per side | Fee INR | Positive net | Negative net |
|---:|---:|---:|---:|
|25|100|180|275|
|50|100|166|289|
|100|100|129|326|
|250|100|56|399|
|50|200|152|303|

For example, the November 2 provisional December 29 23100 CALL used
65 units at 705.55 and exited at 682.15. Estimated net at 50 bps was
−2,072.00250 INR with the 100 fee and −2,172.00250 with the 200 fee.

## Offline reproduction

From this directory with Python 3 and the supplied local snapshot under
`/srv/gdv2-research/inputs/observed-options`, run

```sh
python3 -B -m unittest discover -s tests -v
timeout 30s python3 -B -m option_diagnostic.study > OPTIONS-RESULTS.json
```

The standard-library study reads only the two local input files. It checks
the snapshot digest, schema, counts, duplicate keys, timestamps and OHLC.
No network, orders, policy changes or learning writes.
