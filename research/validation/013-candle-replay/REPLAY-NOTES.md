# Golddigger V2 offline candle research

GD-001/002/012/013 only. **NOT_CERTIFIED. Executable replay BLOCKED.**
No market results, approval, learning writes, alerts, orders or automatic promotion.
The data-scope revision permits available genuine minutes without requiring
history back to 2017. No market archive was supplied or tested here.

## Run from the candidate root

```sh
V=/srv/gdv2-research/validation
export PYTHONPATH="$PWD:$(echo "$V"/00[34]* | tr ' ' ':')"
python3 -B -m unittest discover -s tests -v
python3 -B -m replay.runner /local/sanitized/index-session
python3 -B -m replay.runner /local/sanitized/option-session --instrument 'NIFTY:2026-12-29:25000:CE:65'
```

The example ID is synthetic. Supply a dated WP01 ID from the verified
monthly list. Each call reads one directory, one session and one selected
series. JSON goes to stdout with IST timestamps and decimal strings.
Invalid inputs exit nonzero. A successful diagnostic still reports BLOCKED.
No network or database access is needed. Use trusted local directories only.

## Archive contract

Supply four UTF-8 JSON files. The first three are the raw WP02 wire
documents from snapshot 004, each with exchange NSE, session_date
(YYYY-MM-DD) and kind (synthetic or observed).

* calendar.json adds opens and closes (IST HH:MM) and available_at.
* master.json adds available_at, indices (e.g. ["NIFTY"]) and monthly
  (objects with expiry, strike, side and lot_size). Both documents must
  be known by session open. Use a verified complete expected universe.
* source.json adds source_id and rows. Each row has instrument_id,
  instrument (exact monthly object or null for index), open, high, low,
  close, observed_at (minute end), published_at, ingested_at and
  available_at. Optional revised_at, volume, oi, iv, bid and ask follow
  WP02. Use explicit offsets and genuine release chronology. Never shift
  a late vintage backwards. Index-only input can have an empty monthly list.
* attestation.json follows this **synthetic template** with placeholders
  replaced by independent lowercase SHA-256 pins of the exact bytes.

```json
{
  "kind": "synthetic", "session_date": "2026-11-02",
  "vintage_at": "2026-11-02T09:40:00+05:30",
  "sha256": {"calendar": "<pin>", "master": "<pin>", "source": "<pin>"},
  "sanitized": true, "one_minute": true, "closed_minutes_verified": true,
  "identity_verified": true, "vintage_verified": true
}
```

See tests/test_replay.py for a complete temporary fixture. For observed
data the operator must verify rights, sanitization, calendar, genuine
minute resolution, end labels, point-in-time release/revision history
and exact dated index or monthly identity including lot. vintage_at is
the archive cutoff, at or after session end. Declarations and byte hashes
cannot establish authenticity. Never pass secrets, provider responses,
pickle caches, rolling ATM identifiers or upsampled 15-minute bars.
Observed Dec 15 2026 stays excluded. Dec 14 and reported Nov 5 gaps
remain unreconciled. Entirely absent days require an external calendar audit.

## Interpretation and limits

The adapter calls WP02 validate directly. Only missing keys may survive
as incomplete diagnostics. No quarantine is published or bypassed into
canonical storage. Audit lists absences and late bars separately. No
forward fill. Full-session metadata never selects a signal. On each
scheduled close, a six-minute window resets on unavailable data. A close
above the prior five closes is a diagnostic probe chosen for this harness.
Index output counts positive next-minute changes and averages signed
changes in points over available adjacent labels. No option P&L follows
from index direction.

For an option, one long lot is assumed at the first strictly later minute
open, confirmed only from that interval's completed candle. A 09:30 signal
uses the 09:31 open in the bar ending 09:32. Signals start at 09:30 IST
and entry opens must precede 14:45. Missing intervening or entry bars
cancel the hypothetical attempt. Once held, a missing or delayed exact
bar locks the scenario. A surviving session-end position stays unresolved.
Closed subtotals remain visible but session net is null on incomplete
coverage or unresolved exposure. Signals are independent diagnostics and
may continue beyond a lock. No further trades can occur after a lock.

Fixed illustrative barriers use 90% and 120% of the assumed raw open.
Adverse gaps use the open, favorable gaps cap at target and double
touches take the stop first. All candle prices are hypothetical references.
No capacity is asserted, even for high volume. Volume never selects an
opening fill. The model assumes one lot regardless of liquidity and cannot
show feasibility. Costs use 25/50/100/250 bps adverse per side with INR 100
round trip, plus 50 bps with INR 200. Gross includes slippage. Reconciliation
checks unique IDs within scenario, chronology, matched whole lots, slipped
cash flows, fees, net and cumulative totals. This is internal arithmetic
only. There is no independent transaction ledger.

## Integration and verification

* Snapshots 003 and 004 are runtime dependencies. No provider conversion,
  external signature verification, canonical SQLite reader or revision merge.
* 005 and 008 inform timing and ordering. The synthetic coordinator needs
  independent time-stamped opening price and capacity. Neither those nor
  independently evidenced exits are available here. Even opening evidence
  alone cannot establish intrabar fills. No executable route is enabled.
* No 006 Little Rat capital reservation, shared multi-contract book, risk
  profiles, partial fills, spread model, trailing, forced exit, restart or
  cross-session recovery. Never aggregate independent runs as a portfolio.
* No 009 player qualification or handover, 007/010 neural veto, 011 valuation
  or 012 memory, performance cache or holdout integration. No baseline
  comparison. G01 remains NOT_MET per 008. No gate was advanced.

12 synthetic tests passed with the command above. They exercise timing,
gaps, late data, identity, pins, costs, adverse ordering, unresolved exposure,
ledger corruption and deterministic index CLI output. These checks support
continued harness testing only. Roll back by removing replay/, the test
file and this note. No persistent archives were changed.
