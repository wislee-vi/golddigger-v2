# Offline market intelligence research

Python 3.10+ and the standard library suffice. Run the synthetic suite from the repository root with `python3 -B -m unittest discover -s tests -v`.

## Local inputs

Construct an EventStore with a SourceRegistry of explicitly approved Source objects. The registry starts empty. Each source needs a unique ID, an entitlement reference, a validity interval and explicit research permission. The caller must verify rights and sanitize records before ingestion. No actual sources, permissions or news are supplied.

```python
from datetime import datetime, timedelta, timezone
from market_intelligence import EventStore, Record, Source, SourceRegistry

t = datetime(2000, 1, 1, tzinfo=timezone.utc)
hour = timedelta(hours=1)
fixture = Source("synthetic", "test-only", t, t + 4 * hour, research_allowed=True)
store = EventStore(SourceRegistry([fixture]))
store.ingest(Record("tile.color", "synthetic", "doc1", t, t + hour,
                    fact="blue", inference="possibly painted"))
result = store.retrieve("tile.color", as_of=t + hour, max_age=hour)
assert result.abstention is None and result.fact == "blue"
```

## Interpretation

- Use one event ID per comparable assertion, including any relevant period and units. A fact is a supplied assertion, with no independent verification. Inferences stay attached to evidence and never determine the returned fact.
- Supply aware datetimes. The store converts them to UTC. Original publication must precede or equal revision, and the version must exist by observation. Observation means first availability to the local researcher. A late receipt cannot reveal a correction early.
- The source and record IDs identify one document with a fixed event and publication time. Replays preserve the earliest supplied observation. A backfill with an earlier observation can change a historical result. Different document IDs retain separate provenance even for identical text.
- Retrieval checks permission at the requested cutoff, and ingestion checks it at observation. Start is inclusive and end exclusive. Historical checks do not establish permission to access data today. The caller must enforce current access and retention rules separately.
- For each document, only the latest version observed by the cutoff participates. Freshness uses revision time or original publication, with an inclusive maximum age. Stale documents cannot outvote fresh ones. Equal-version disagreements remain visible. Comparison uses exact strings without semantic matching or voting.
- Check `result.abstention` before using a result. Missing, future or unauthorized evidence yields `no_evidence`. All visible versions aging out yields `stale`. Disagreeing fresh assertions yield `conflict` with supporting records for inspection. Every abstention has a null fact.

## Limits

The store is process-local, single-writer and unbounded. It has no persistence, revocation history, retraction model, independent clock verification or tamper detection. It trusts supplied identifiers and timestamps. It neither detects private data nor validates licenses. Keep private data and credentials out of all fields.

Text is inert untrusted data. Downstream consumers must escape it for display and keep it out of instruction and execution contexts. The package performs no scraping, network access, export, instruction execution, strategy ranking or trading.
