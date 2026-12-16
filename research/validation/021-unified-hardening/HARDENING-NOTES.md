# 021 · Offline synthetic integration candidate

**NOT_CERTIFIED. G01 remains NOT_MET.** No policy, gate or staged file
changed. The 014 chase and premium disputes remain open. No network,
credentials, production access or orders.

## Boundary

The separate Coordinator pins the 017 decision path locally and imports
its public adapters. Review this copy alongside any future 017 changes.
WP01 identity, WP02 exact synthetic as-of reads, the pinned WP04 baseline,
009 player selection, memory, valuation and delayed audit retain their roles.
Little Rat decides once. Only a matching independent next-minute opening
with sufficient capacity permits a fill. The journal checkpoints the entry
before either book mutates. Both books confirm it before any held close.

The public settle(engine, proposal, decision, entry, openings, until)
contract requires a blocked 008 engine with that exact holding and no
reservation. It owns risk observations and the risk exit, returning an
008 Result. Use Coordinator.run for the durable two-book path. The caller
confirms the player exit and releases the block only after reconciliation.
WP03 replay retains adverse ordering, 50 bps slip and INR 100 total fees.
Every consumed close must be available by its minute end and agree with
opening evidence and volume. A gap-priced exit uses opening provenance,
while the consumed clock advances through confirmation. No future openings
are enumerated. Missing held evidence or cutoff retains the position and
blocks further decisions. At entry-only cutoff risk can remain OPEN with
an invalid mark. A breach stays exit pending. No invented mark or exit.

Checks cover position, reservation clearance, fill, stop, normal opening
risk, exact exit net, equity, daily and weekly net, side entries and losses,
and switches. A breached plan can use a fallback risk in WP04. Pending
exposure is quarantined, never cleared on that basis.

## Recovery drill

Construct hardening.Coordinator(db, candidate, memory, units, store,
path=journal_path, study=study_id, history=(), models=()). Use one private
local SQLite file per study, one writer, fresh disposable 012 Store and
frozen synthetic inputs. Bind the study ID to code, configuration, models,
memory and archive vintage. Attest the full as-of inventory in Frame.source_hash.
Call run(frame, evidence, snapshot, openings, until, spot=spot).
Close coordinator.log and the separate store connection after use.

Journal.begin commits intent before evaluation. checkpoint commits the
possible entry. finish atomically records events, net, consumed clock,
blocking state and verification digests with a chained sequence and head.
Journal.history() verifies completed rows. On restart provide the exact
ordered history of completed calls as five-tuples with optional sixth spot
argument. Rebuild both books and a fresh Store from zero. Each outcome must
match before continuing. Same-time identical retries return the prior result
without applying fills again. Changed consumed openings or request conflicts
raise. Unused future inputs remain outside retry comparison.

Missing, reordered, unfinished or inconsistent records require investigation.
Fence writers and preserve the original file. Independently reconcile possible
fills before any separate rebuild. Never truncate an intent to resume.
SQLite does not atomically commit the external Store. Digests detect accidental
divergence only. They cannot authenticate evidence or detect wholesale rollback
without an independent trusted head. Preserve the original file and history
externally. Python repr fingerprints require the same runtime and stable
input representations. Recovery is linear replay, with no automatic repair
or continuation of a held bracket.

015 Workflow.observe remains manual. Treat exceptions, gaps in the ledger,
pending exits and unresolved holdings as unsafe. Verify reconciliation
independently before declaring readiness. An abstention alone has no fill.
016 render_report accepts a separate sanitized synthetic snapshot. Supply
only verified counts and checks, never raw ledger rows or inferred approvals.

Continuous player reevaluation during holdings, prospective tightening,
discretionary exits, reversals, handover execution, partial fills and
resumption from later evidence remain unsupported. No substitute rules added.

## Reproduce from 021 in Bash

```bash
export PYTHONPATH="$(echo ../0{03..17}-* | tr ' ' ':'):../009-strategy-players/tests:../013-candle-replay/tests:../017-unified-research/tests"
python3 -B -m unittest discover -s tests -v
```

Eleven synthetic tests passed on Python 3.12.3. The target and double-touch
fixtures returned INR 19,400 and −4,480 respectively. These are arithmetic
checks only. No historical performance or independent acceptance established.
