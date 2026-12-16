# WP07/09 standalone cache research · NOT_CERTIFIED

## Design and scope

012 reported 1.164 s warm versus 0.777 s bypass for five returns, with one commit per cold window. This independent experiment changes the workload, encoding and timing boundaries. It cannot isolate the effect of batching relative to 012.

One immutable instrument and vintage per file, 1–30,000 chronological bars, at most 512 outputs per transaction (256 here). Inputs and jobs reside in memory. No eviction, cross-file reuse or incremental append. A gap or overnight break resets the 31-close window. Minute ends must be 09:16–15:30 IST with availability in the following 60 seconds including the end instant. Decide at availability. Reject duplicates and revisions within a stream. Replay corrections into a new file. The six binary64 outputs in order are 5- and 30-minute simple returns, population standard deviation of 30 log returns, price relative to its 20-close mean minus one, drawdown from the 31-close high, and positive share of absolute log moves over 14 minutes (flat gives 0.5). No future features or labels.

SHA-256 hashes a compact JSON namespace (schema, code, width, instrument, vintage, interval/session convention) and ordered fixed-width bar digests covering big-endian end, availability, binary64 close and source SHA-256. Bump versions for semantic changes. The checkpoint binds the entire replay including warmup to prevent incompatible resumes. Only window members enter each feature key. Source digests here cover canonical JSON rows. External callers must authenticate inputs. Checksums detect accidental damage without defending against malicious rewriting.

Cold exclusively creates a fresh file. SQLite FULL synchronization and BEGIN IMMEDIATE cover each batch insert and output-count advance together. Resume revalidates supplied inputs and reads the committed prefix by key in batches, restoring chronological order and verifying checksums before computing the suffix. It returns the whole sequence, so downstream consumers must avoid re-emitting the prefix. Warm reopens read-only and requires completion. Use a single writer. Initialization failure before the first checkpoint requires a fresh path. No power-loss or concurrency qualification.

## Measurement

Run from this workspace with Python 3.12 and the local observed-index mount.

    python3 -B -m unittest discover -s tests -v
    python3 -B -m cache_v2.engine

The benchmark prints JSON and uses disposable databases only. Synthetic uses seed 25 and ten 375-minute sessions on consecutive calendar dates. NIFTY and VIX use separate full snapshots under /srv/gdv2-research/inputs/observed-index, checked against the pinned manifest, row and session totals and OHLC bounds. Retain the short session. Treat minute starts plus 60 seconds as availability. Publication times and revision histories are unknown, so observed results are retrospective.

Eight matched trials per dataset rotate four orders twice with cold always before warm. Time each complete replay including validation, output packing, connection lifecycle and applicable setup, commits or integrity checks. Exclude fixture construction, final comparison and report hashing. Cold starts empty, warm reopens that trial's file, bypass computes identical keys and values without SQLite, direct omits keys. Compare all ordered tuples exactly against first cold, dropping keys only for direct. JSON retains raw wall and process CPU times, counts, hashes and run order. OS pages were uncontrolled and other work shared the host, including tests during benchmarking.

## Results and limits

Median wall / CPU milliseconds, rounded to nearest millisecond. Wins compare paired wall times.

|Input|Outputs|Cold|Warm|Bypass|Direct|Warm wins vs bypass / direct|
|---|---:|---:|---:|---:|---:|---:|
|Synthetic|3,450|508 / 165|150 / 58|310 / 113|236 / 80|8 / 8|
|NIFTY|23,845|4,675 / 1,568|1,383 / 471|2,382 / 813|1,694 / 571|8 / 7|
|VIX|23,845|4,655 / 1,516|1,346 / 462|2,307 / 804|1,655 / 577|8 / 8|

All 96 runs matched. No benchmark failures. Warm hits covered every output. Cold committed 14 synthetic or 94 observed feature batches per trial. Warm median wall time fell below both baselines on these full-hit replays. One NIFTY warm trial lost to direct. Cold medians exceeded both baselines throughout, and even cold plus one warm median exceeds two direct medians for every input. Retain bypass for one-off use. No evidence here for mixed hit rates, cheaper features, production throughput or financial performance.

Seven tests passed. Forced process exit after 23 committed outputs resumed with a different batch size and exact parity. An injected SQL abort after four inserts in the second batch left both cursor and row count at 16. Tests also reject changed input or versions on restart, incomplete warm reads, damaged payloads and accidental cold reuse. These controlled failures are separate from benchmark failures.
