# WP11 local advisory compliance

Disabled by default. Synthetic, derived fixtures only. No provider, network, credential lookup, scheduling, changes to policy, trading, approval or promotion. This is a standalone companion to 020. It preserves that candidate's fact fields and strict numeric comparison, replacing its provisional proposal format with a separate versioned review envelope. It does not import or alter 020.

Basis: /srv/gdv2-research/inputs/OPUS-BRIEF-extracted.txt lines 990–1238 (§19), WP11 and §20.1, plus the same directory's MILESTONES, DATA-ANALYSIS-QA, EXPONENTIAL-LEARNING and SELF-SUFFICIENT-NEURAL extensions. The milestone provider adaptation remains pending. No provider output or performance is claimed.

## Local contract

See Local.setUp in tests/test_advisory_review.py for the complete wire example. Use a dedicated SQLite file in an access-controlled local directory.

```python
from advisory_review import Audit, Review

ledger = Audit("review.sqlite")
offline = Review(ledger)  # disabled, no input inspection or file creation
local = Review(ledger, enabled=True, pins=trusted_manifest, reviewers={"alice"})
event = local.submit(evidence_json, candidate_json)
unanswered = ledger.outstanding()  # (submission sequence, candidate ID, check)
# For a listed concern, after human investigation
response = local.respond(sequence, check, "alice", "resolved", written_note)
events = ledger.replay()
```

- Trusted setup supplies snapshot ID → SHA-256 of the full independently verified snapshot. Use digest(decoded_object), sorted compact Python JSON with ASCII escaping and finite numbers. Never derive the trust map from an incoming submission. Pins bind candidate, snapshot, derived partition, offset-aware availability within the past 24 hours and 1–64 facts. Trust depends on upstream manifest custody, origin verification and correct partition labels. A digest alone cannot establish authorship.
- Both inputs are JSON strings up to 65,536 characters each. Version local-review/1 rejects unknown fields, duplicate keys and incompatible versions. Use an IST candidate timestamp between availability and receipt. Each of 1–8 exact claims must be cited. Every CHECKS entry occurs once. Only NOT_ASSESSABLE can omit references. Free text stays inert and must be rendered as escaped data by consumers. Numeric characters in analytical prose are rejected. Thresholds are research proposals, never settings.
- Every non-PASS check stays outstanding across subsequent submissions until a configured reviewer writes a resolved or accepted_risk note. Reviewer labels assume an authenticated local caller. No login or independent identity proof is provided. A response only adds history. Failed or rejected hypotheses take failed or rejected notes by ID. New IDs are unique across the ledger. Repeated statement, mechanism and dataset triples are blocked after case and edge-space normalization. Prior failure references must exist.
- Use one ledger across writers and versions. BEGIN IMMEDIATE serializes the three-per-IST-day cap and cumulative testing count. FULL synchronous commits, update/delete triggers and a sequence-linked SHA-256 chain support local playback. Each operation scans history. This suits small fixtures. A privileged writer can replace or truncate the database. No external anchor, backup, encryption or migration is included. Preserve old files and readers on incompatible upgrades. Never reset the ledger to bypass limits.
- Invalid submissions append fixed gap codes without payloads. If storage fails the caller gets abstained/audit_unavailable and must treat playback as unavailable. Disabled calls leave no record. Only persisted review_only entries are review material. No status grants authority.

## Gap matrix

| Brief | Local evidence | Remaining work before enablement |
|---|---|---|
| 19.1–3 authority and use cases | test_disabled, test_isolation, OI-02/03 combined fixture | No OI-01/04–08 implementations, scheduling, upstream adapters or candidate coverage guarantee |
| 19.4 safety | test_trust, test_mismatch, test_numeric_prose_and_refs | Exact pinned values only. No source recomputation, semantic verification, full secret detector, licensing clearance or upstream holdout isolation proof |
| 19.5–6 reproducibility | test_playback, version digest over schema/model label/prompt hash, local input/output hashes | No actual call records, raw provider output, deployment provenance, shadow counters or historical performance evidence |
| 19.7 schemas | test_schema, test_review | Local subset with additional claims. No full provider schema compatibility or prompt registry |
| 19.8 hypotheses | test_daily_concurrent, test_failures | No Strategy Memory synchronization, semantic deduplication, dataset registry, testing engine or promotion reports |
| 19.9 checklist | test_review, test_schema | Human assessment still required. No release integration or proof of evidence relevance |
| 19.10 shadow | Absent | Forward-only collection, measurement and graduation pending |
| 19.11–13 operations | test_playback covers corruption, test_disabled covers default | No API budgets, timeout/retry/breaker, KPI reporting, retirement process or production configuration |
| 19.14 tests 1–4, 7–10 | Local schema, inert text, mismatch, redaction, isolation, playback, partition and version tests | Partial only. No full authority graph, counter reset or real data pipeline tests |
| 19.14 tests 5–6 | Invalid JSON logged locally | No trading replay comparison, provider outage, timeout or budget simulation |
| 19.15 G13 | UNTESTED | Requires byte-identical trading, risk and metric comparisons |
| G14 | NOT_MET | Local notes tested, release-wide enforcement absent |
| G15 | NOT_MET | No 30-session forward sample, uncertainty estimates or independent approval |
| G01–G12 | UNTESTED | Outside this isolated change |

## Verification

Python 3.12.3, synthetic fixtures, no experiments or trading replays. Initial testing caught an account-number expression matching substrings of hashes. The boundary check was corrected before the passing runs.

```text
python3 -B -m unittest discover -s tests -v
Ran 10 tests in 0.339s
OK

(cd ../020-advisory-interface && python3 -B -m unittest discover -s tests)
Ran 10 tests in 0.005s
OK
```
