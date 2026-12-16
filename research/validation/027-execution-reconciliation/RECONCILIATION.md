# Held-contract coverage in the observed options snapshot

**NOT_CERTIFIED · executable replay blocked.** The rolling extract cannot
establish whether an exchange print was missing. Of 2,463 instances where
a contract disappeared at the next minute, 2,362 (95.9%) fit a shift in
rolling selection. The other 101 are less conclusive. No disappearance
was an interior hole in the next observed same-series strike range.

## Evidence and denominators

The pinned extract contains 146,280 unique contract minutes, 703 distinct
contract-session pairs and 28 observed dates from 2026-11-02 to 2026-12-11.
Treat each row independently as a hypothetical already-held contract.
Match session, provisional expiry, strike, CALL/PUT and lot exactly. Never
follow an offset into a different strike. The underlying is implicit in
this single snapshot. No actual positions or transactions are supplied.

Use the regular 09:15 through 15:29 IST minute starts as a diagnostic
grid. Of 146,280 anchors, 392 end at 15:29. Of the remaining 145,888,
143,425 retain the key one minute later. Each transition into absence
starts one episode, classified only at its first missing minute.

| Next same-expiry, side and lot selection | Returned that day | Absent through cutoff | Total |
|---|---:|---:|---:|
| Held strike outside seven strikes spaced 50 apart | 2,058 | 304 | 2,362 |
| Held strike outside an irregular band | 94 | 7 | 101 |
| Total | 2,152 | 311 | 2,463 |

Returned episodes span 30,376 absent contract minutes. The other 311
account for 51,165 minutes through cutoff, with unknown duration beyond
it. These counts exclude time before first sighting. A later sighting
does not resolve intervening exposure. No overnight matching is attempted.

| Required consecutive future minutes | Covered | At least one gap | Horizon past cutoff |
|---:|---:|---:|---:|
| 1 | 143,425 | 2,463 | 392 |
| 5 | 136,470 | 7,850 | 1,960 |
| 15 | 125,048 | 15,352 | 5,880 |
| 30 | 112,429 | 22,091 | 11,760 |

These overlapping probes require every minute after the anchor through
the horizon. Horizons crossing cutoff are excluded in full even if an
earlier gap is visible. They measure coverage only.

## Independent grid check

Manifest filenames suggest seven rolling offsets per side, −3 through +3.
Of 21,000 side-minutes, 20,486 contain seven strikes, 508 contain three
to six and six contain none. The 720-row shortfall against 147,000 nominal
slots includes 42 from both sides at 09:15, 09:16 and 09:17 IST on November
5. Those are the only entirely empty minutes. They precede the first
anchor and explain why a transition audit alone misses them. The other
678 slots are in partial selections. Slot deficits and held disappearances
measure different things and must never be added.

The band test describes the destination only. A full band can move while
retaining seven rows. A shorter band might reflect selection, duplicate
offset mapping, no trading, provider omission or processing loss. The
snapshot lacks offset lineage, original vintages and verified provider
expiry identity. Missing exchange prints remain unknown (JSON null).
Resolving a gap requires dated listing and calendar evidence, original
selection mappings, independent exact-contract trade records and release
history. Entirely absent sessions cannot be assessed from these dates.

## Reconciliation boundary

The staged WP02 intake, WP03 execution, 008 integration, 013 replay and
017 unified notes inform this standalone diagnostic. Input timestamps
label starts, unlike WP02 close labels. Availability at close is unknown.
No canonical ingestion, opening capacity, fills or performance are inferred.

Use index(rows)[day] for one session and reconcile_held(grid, key, first,
through) for inclusive minute offsets from 09:15. Supply every required
minute from the original holding start on each check. The function is
stateless. First absence returns UNRESOLVED. Complete evidence returns
COVERED_TO_CUTOFF. Both retain exposure, block entry and return no exit
price. Only independent reconciliation from source could clear a lock.
The aggregate diagnostic scans contiguous runs for efficiency and inspects
later returns solely for retrospective counts. No OHLC survives indexing.

## Offline reproduction

Run from this directory with Python 3. No external packages are needed.

```sh
python3 -B -m unittest discover -s tests -v
python3 -B -m reconciliation.audit /srv/gdv2-research/inputs/observed-options > /tmp/reconciliation-check.json
cmp /tmp/reconciliation-check.json RECONCILIATION-RESULTS.json
```

Seven synthetic tests passed. Two snapshot runs matched byte for byte.
The CLI verifies the pinned candle digest, manifest digest field, schema,
counts, minute alignment, identity fields, positive finite OHLC bounds
and uniqueness. It records both file hashes. Original files listed in the
manifest were unavailable for independent verification. JSON includes
daily totals, empty starts, width counts and episode length frequencies.
Absent counter categories represent zero observations.
