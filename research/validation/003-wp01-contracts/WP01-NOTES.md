# Golddigger V2 — WP01 research handoff

Implemented the ten v1 records in `core/contracts.py`, their envelope in
`core/events.py` and package marker in `core/__init__.py`. Static inputs are
`config/baseline.yaml`, `config/conservative.yaml`, `config/balanced.yaml` and
`config/aggressive.yaml`. Tests are `tests/test_contracts.py` and
`tests/test_config.py`. This note completes the ten-file change. No commit created.
Rollback by removing these ten additions from the isolated workspace.

Scope follows brief §§3, 4, 7, 9, 14 and 20, reviewed WP00 and MILESTONES.md.
Compared the copied risk5, profiles, reverse_star and test_selective sources.
No original code or fixture changed. WP02 onward remains pending. No replay,
benchmark, market access, policy engine, notifications, order interface or promotion.
No milestone advancement. **NOT_CERTIFIED**.

| Gates | Status | Evidence |
|---|---|---|
| G01 | NOT_MET | WP00 review-addendum.md and acceptance-manifest.json report 33/34, test_selective.Test.test_valid failed. Hunter eligibility missing, fixture RR also in question. Preserved without rerunning or weakening it. |
| G02–G15 | UNTESTED | WP00 acceptance status retained. WP01 checks only record and profile structure. |

## Wire and identity decisions

- Use named record constructors or their from_json / to_json methods. Bare records
  require an externally known type. EventEnvelope carries the exact class name,
  version, positive sequence and complete record. Timestamp, reasons and hashes
  live in the payload once. The event ID is lowercase SHA-256 over UTF-8 canonical
  envelope JSON excluding event_id. Assign a stable sequence within a candidate
  stream and reuse it on retry. Consumers must enforce uniqueness and ordering.
  This digest detects inconsistency and provides no authentication.
- Canonical output uses stdlib sorted compact JSON, ordered reason arrays, UTC
  with six fractional digits and Z, ISO calendar expiry, and finite binary64
  measurements of absolute value at most 2^53 with zero normalized. Integer
  strikes in INR and positive whole-lot unit counts are assumed. Premium prices
  are INR per unit, net P&L is signed INR after costs. No accounting rounding
  rule is implied. Wire timestamps require T and Z or a known ±HH:MM offset,
  with at most microsecond precision. Naive Python datetimes are rejected.
- timestamp is the record's as-of instant. available_at is the latest availability
  of its inputs, including revisions. For a paper fill this is availability of
  the executable observation after decision. FeatureFrame carries only a completed
  option close and observation time. OutcomeLabel is separate and requires maturity.
  PatternEvidence summarizes a past sample with probability in [0,1]. Its history
  cutoff must precede the query. Intent expiry is a prospective deadline.
- Instrument ID derives from NIFTY, exchange expiry date, exact strike, CE/PE and
  lot size. Expiry checks use IST calendar dates. Exact monthly listing, exchange
  cutoff, provenance, freshness and actual causal availability require later
  validation. Never substitute a rolling strike. PositionRef binds trade ID,
  instrument and original units, including on a closed snapshot. Call
  check_position against the trusted reference and check_opportunity against
  the original proposal when joining records. Standalone parsing cannot establish
  historical consistency. No transition engine or partial fills are modeled.
- All *_hash fields require 64 lowercase hexadecimal SHA-256 digits. source_hash
  identifies the exact immutable input bytes used for this record, including
  vintage. For multiple inputs hash a canonical JSON array of [logical path,
  raw file SHA-256] pairs sorted by unique path. candidate_hash identifies the
  frozen candidate definition (canonical JSON object containing code_hash and
  config_hash). code_hash uses the source file inventory convention above,
  data_hash the frozen dataset inventory, config_hash the exact YAML bytes.
  review_hash identifies the review packet bytes, rollback_hash the previous
  candidate definition. The experiment seed is separate. Validation checks
  format only, with distinct rollback identity. Producers must compute and
  verify content and lineage. Test digests are placeholders.

## Reasons and authority

Nonempty, unique enum codes are checked against record semantics. OBSERVED
means completed input, PROPOSED a long setup, HANDOVER a temporary opposite
recommendation. APPROVED records positive whole-lot paper sizing. BUDGET,
COOLDOWN, MISSING_QUOTE and STALE_QUOTE explain zero-sized vetoes. PAPER_FILL
records a paper entry or exit. OPEN, EXIT_PENDING and CLOSED mirror position
status. Missing or stale quotes explain UNRESOLVED exposure, which must remain
blocked until reconciled. MATURED identifies an available outcome, EVIDENCE a
historical summary, EXPERIMENT a frozen run description and REVIEW_PENDING a
review packet with rollback reference. No release approval state exists.
Malformed records raise ValueError, distinct from valid veto records.

## Open decisions and safe defaults

Baseline is a research comparison only. Keep ₹10,000 daily and ₹15,000 weekly
budgets with peak stop unresolved (null), no inferred score thresholds.
Challenger peak stops are 5 percent. Golden/caution scores are proposals only.
Aggressive 1.5 net RR is a research exception. No winner selected.
Keep ordinary 30-minute and handover 15-minute clocks separate pending trigger
and overlap decisions. Preserve the stricter two net losses per side per day.
Retain 15:30 IST pending comparison with 15:25. Report closed and marked
drawdowns separately pending gate mapping. Keep Astra disabled with no transfer
pending licensing and authorization. Quarantine Dec 15 data pending expiry
verification. Monthly eligibility is a two-calendar-month window, independent
of provider MONTH codes. These are declarations only. YAML validation is a
test-only exact allowlist using supplied PyYAML 6.0.1. Core uses stdlib only.

## Test record

From workspace root, first red run before implementation

    /usr/bin/python3 -B -m unittest discover -s tests 2>&1 | grep -E 'Error:|Ran |FAILED'
    Ran 3 tests in 0.002s
    FAILED (errors=3)

Two missing baseline.yaml errors and one missing contracts import.

    /usr/bin/python3 -B -m unittest discover -s tests -v
    Ran 7 tests in 0.087s
    OK

Added linked identity, envelope and expiry cases before link validation.

    /usr/bin/python3 -B -m unittest discover -s tests 2>&1 | tail -12
    AttributeError: 'RiskDecision' object has no attribute 'check_opportunity'
    Ran 10 tests in 0.086s
    FAILED (errors=1)

After adding link checks and dating the proposal by input availability

    /usr/bin/python3 -B -m unittest discover -s tests -v
    Ran 10 tests in 0.087s
    OK

The ten methods include subtests for every schema, canonical record and event
round trips, malformed data, temporal ordering, identity, reasons and the four
profiles. Fixtures are synthetic schema examples only.
