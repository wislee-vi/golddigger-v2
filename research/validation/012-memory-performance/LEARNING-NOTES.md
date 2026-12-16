# WP07–09 standalone research · NOT_CERTIFIED

Reviewed the Opus brief's learning and performance sections, UNIFIED-ML-MEMORY,
EXPONENTIAL-LEARNING, DATA-ANALYSIS-QA and the staged 007 neural foundation.
No imports from other tracks. No installs, private data, model training, broker
connections, orders or promotion path. DuckDB, PyArrow and fastparquet were
absent. SQLite and canonical JSON provide local persistence only. Columnar
partitions, vector search and shared analytical throughput remain untested.

## Contract

- Feed Cache(store).push(bar, as_of) one instrument in chronological order.
  Times are aware minute ends, normalized to IST. Availability must fall
  between close and decision within that minute. Gaps reset warmup. Supply
  five preceding bars on restart, then consume new results. Replay a corrected
  vintage in a fresh instance with its preceding window. Later revisions
  unavailable at the original decision are excluded. No durable stream cursor.
- SHA-256 covers schema, data version, code version, warmup and every window
  member's instrument, timestamps, close and source hash. Callers version
  code and input vintages explicitly and verify source bytes, contract IDs,
  calendar and permissions. Use stable dataset versions and per-bar hashes
  for local corrections. Default returns match the staged six-bar convention.
  No chain, OI, position, strategy, label or candidate inputs. Cache(None)
  bypasses storage. Corruption raises an error. Rebuild from trusted inputs.
- Store.read(kind, as_of) filters by knowledge time and memory expiry.
  Success, mistake, market, opportunity and strategy entries are versioned
  finding references. Keep full statistics, limitations and negative evidence
  in the referenced research artifact. A loss alone does not imply a mistake.
  Separate label rows require an existing feature and maturity. Attach before
  eviction. One scalar per feature and horizon, with units defined externally.
  Use separate databases for distinct label definitions and holdouts.
- Audit records preserve decisions including rejected opportunities, reason,
  eligibility and external feature/candidate references. Caller verifies those
  references and truthful timestamps. SQL triggers block mutation and replacement
  through normal writes. A database administrator can bypass them. No external
  tamper anchor. Use synthetic identifiers only. There is no secret scanner.
- Proposals permit one bounded model factor, fixed minimum support 10, at most
  three per IST day and 1,024 total per database. Challenger duplicates and
  backdating are blocked. Development provenance is caller-declared. Review
  remains pending. Require independent validation, risk veto and human release
  review outside this module. No automatic retraining or champion changes.
- Persisted capacity defaults to 10,000 rows per kind and 10,000 FIFO features.
  Other collections stop at capacity, including expired evidence. Expiry hides
  records without deleting them. Plan authorized archival and disposal externally.
  Use one connection per worker. No concurrent stress or disaster recovery test.

## Reproduce

    python3 -B -m unittest discover -s tests
    PYTHONPATH=. python3 -B tests/test_learning.py

Ten synthetic 375-minute sessions on consecutive calendar dates, including
weekends, produce 3,700 windows after 50 warmup bars. No gaps or duplicates
in this timing fixture. The script times feature replay only, excluding input
generation, database setup, connection close and final hashing. It compares
all ordered keys and values, reopening the temporary database for warm reads.

| Mode | Wall seconds | CPU seconds | Hits |
|---|---:|---:|---:|
| Off | 0.777 | 0.378 | 0 |
| Cold | 21.617 | 4.014 | 0 |
| Warm | 1.164 | 0.534 | 3,700 |

Nine tests passed. All three output hashes matched
`44b507660b3e2d80d4c24baab5d44c8046ce36d51bb3cc3b62c3400c11f0da8e`.
Accept synthetic parity. Reject a speed advantage over direct computation
for this fixture. Warm replay was 18.6× faster than cold population but
about 50% slower than bypass. Per-window commits and eviction checks likely
inflate cold cost. SQLite lookup and integrity checks may outweigh five
divisions. One run per mode, shared host and uncontrolled OS caching limit
generalization. Next compare batched writes and heavier causal indicators
over repeated matched runs, requiring identical outputs and lower median
wall time than bypass. No genuine underlying or option coverage, integrated
replay, financial metrics, predictive validation or release inference.
