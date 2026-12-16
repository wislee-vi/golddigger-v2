# Golddigger V2 · WP02 offline data handoff

**NOT_CERTIFIED.** Historical coverage remains incomplete. No WP03 work, gate
promotion, network, broker access, production change, replay or benchmark.
Read the full extracted brief, reviewed WP00 and WP01 inputs and the two WP02
source extensions. The workspace contains six additions and no new commit.

## Intake contract and decisions

- `data/__init__.py` exports `ingest(path, day, kind, raw, expected, as_of)`
  and `quote_at(path, day, kind, instrument_id, observed_at, as_of)`.
  Use a private local SQLite file. See `tests/test_data.py` for complete
  synthetic wire examples. Only supply sanitized, licensed, retainable
  snapshots, including rejected inputs. Staging preserves original bytes
  before parsing. It cannot redact secrets or determine rights.
- `data/validate.py` accepts UTF-8 JSON documents keyed by calendar, master
  and source. All declare NSE, session_date and kind (synthetic or observed).
  Separate namespaces prevent fixture lookups as observations. The caller
  must independently verify these declarations, source rights, actual
  release times, vintage, exchange calendar, expected universe and SHA-256
  pins for all three inputs. Hashes establish byte identity only.
- Supply a dated IST opening and closing time and a pre-open master for
  every expected session. Omit holidays from the trading calendar. Unknown
  or closed sessions cannot supply valid boundaries. No weekday fallback.
  The expected grid includes every minute after open through close for
  every listed instrument. For a known missing session submit an empty
  rows array. Unsubmitted days require external calendar reconciliation.
  One continuous session and a fixed universe per day are assumed.
- Times require explicit offsets. The closed minute must precede or equal
  publication, optional revision, ingestion, availability and cutoff in
  that order. Lookup checks availability again for the requested instant
  and returns None for an absent or unavailable exact bar. Archive hashes
  and partition coverage are audit metadata only. Do not use full-day
  acceptance or hashes as intraday predictors. OHLC bars are not executable
  quotes. Missing bid, ask, volume, OI and IV stay flagged. No fill, stale
  fallback or interpolation. Prices use INR per option unit or index points.
- `data/contract_map.py` checks WP01 Instrument identity against the dated
  NIFTY monthly list, with separate NIFTY and VIX index keys. Exchange
  monthly classification must come from that verified input. No rolling
  code inference. Strategy eligibility windows are outside intake.
- `data/manifest.py` hashes the sorted logical name and raw SHA-256 pairs
  using WP01 canonical JSON. The staging ID also binds schema, cutoff,
  partition and expected hash inventory digest. SQLite commits staging
  separately. BEGIN IMMEDIATE serializes partition decisions and commits
  bars with their manifest or records quarantine reasons and missing keys.
  A failed publication rolls back its bars. Retry with identical inputs.
  An identical accepted snapshot reuses its original report after checking
  stored bars. Changed snapshots stay separately staged and quarantined
  for review. No in-place corrections. Application-level append discipline
  assumes trusted local storage and does not protect against a database
  administrator. External backup, retention and revision approval remain open.

## Test evidence

From the isolated workspace root, both runs used

    PYTHONPATH=$PWD:/srv/gdv2-research/inputs/wp01-reviewed /usr/bin/python3 -B -m unittest discover -s tests -v

Initial run before additional ingestion and corruption checks

    Ran 12 tests in 0.809s
    OK

Final run

    Ran 16 tests in 0.991s
    OK

No WP02 unittest failures. Synthetic two-minute sessions exercise malformed
timestamps, offsets, delayed inputs, revision order, calendar alignment,
schema and measurements, identity, missing quotes, duplicates, conflicts,
source hashes, concurrent writers, rollback by injected SQLite abort,
restart, corruption and revision preservation. No process-kill or physical
power-loss drill. No real calendar, contract master, source permissions,
broker crosswalks, external release archives or market partitions verified.

| Gates | Status | Evidence |
|---|---|---|
| G01 | NOT_MET | Reviewed WP00 reports 33/34 with test_selective.Test.test_valid failing. Unchanged and not rerun here. |
| G02–G15 | UNTESTED | Synthetic checks alone cannot establish historical provenance, completeness, integrated causality or release readiness. |

The WP00 report of three missing paired minutes on Nov 5 is unreconciled.
Pre-November 2026 exact option history remains incomplete. Dec 14 remains
a gap and Dec 15 staged data remains excluded pending verified expiry.
All seven WP00 owner decisions remain open. No claims about performance.
Rollback by withdrawing these six additions from the isolated candidate.
Preserve any private archive and quarantine evidence for review. Tests used
temporary databases only.
