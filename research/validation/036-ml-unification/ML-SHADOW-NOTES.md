# ML01–ML12 shadow integration

**NOT_CERTIFIED · synthetic research only · GD-001–GD-019.** No change to strategy, risk, release gates or operational authority. No execution, votes across models, promotion, persistent model updates, credentials, notifications or external services. ML12 cannot apply its proposal.

## Calling the interface

Use Python 3.10+ and the standard library. Six local read-only dependencies live under `/srv/gdv2-research/validation`. The registry pins each relative models.py path and SHA-256 in `ml_shadow/models.py`. Import verifies the bytes before compiling them in isolated module namespaces. Missing or changed dependencies stop import. No package installation, path search or fallback model.

Use `REGISTRY["ML01"].api.Snapshot` and the corresponding registry module for other native constructors. Class identity matters. See `fixture()` in the test for a complete example.

1. Call `shadow = freeze(development)` once with a dictionary keyed by model ID. Values are `Development(cutoff, rows, labels=(), calibration=None, partition="synthetic")`. Use tuples of at most 128 records per table. Omit ML06. All decisions must precede cutoff and all labels must be available by cutoff. Native split, support, maturity and embargo checks still apply. ML09–12 use embedded development labels. ML11–12 split ordered rows at calibration and pass an empty test block.
2. Call `shadow.evaluate(queries)` with a dictionary of `Query(as_of, available, payload)` per ID. Availability is the latest time needed for the input and cannot exceed as_of. Use each native clock separately. No implicit conversion or alignment across models. No inference labels. ML12 reads back the proposal frozen at cutoff.
3. Read all twelve frozen Result records. Check `abstained` and `reason` before interpreting challenger diagnostics. Baselines retain their own native abstention conventions. A diagnostic may remain visible during abstention. Missing queries, missing development labels, unsupported shapes, invalid envelope times and pre-cutoff requests have separate reasons. Invalid nested chronology can surface as unsupported input. Unknown IDs supply no registered input.

The source digest identifies the snapshot. The fit digest hashes the Python representation of model ID, source digest, development records including boundaries, and frozen outputs. It is local replay lineage, with no cross-version serialization guarantee. Stateless ML06 and rejected development have no fit digest. Input provenance, synthetic partition declarations, feature meaning, availability and contract identity require trustworthy callers. The interface cannot detect mislabeled holdout data. No market, historical holdout or production records were read for fitting.

## Coverage and native contracts

All twelve paths returned challenger and comparison diagnostics on the synthetic fixture.

| ID / snapshot | Development and query | Output and limits |
|---|---|---|
| ML01 / 029 | Snapshot + Outcome, integer ticks, session and six ordered available closes. Query Snapshot | Fidelity regime vs logistic, unknown on weak support or margin |
| ML02 / 029 | Same, binary yes/no labels. Both use two-tick fixture embargo | Fidelity SVC vs RBF class, no return estimate |
| ML03 / 030 | Window + Label, UTC minutes, midnight splits. Query five consecutive returns ending at as_of | Fidelity vs RBF Confirmation, false abstains |
| ML04 / 030 | Same with separate reversal labels | Mapped vs classical CUSUM confirmation, no handover authority |
| ML05 / 031 | Candidate + Outcome, UTC seconds, midnight splits. Query eligible unseen Candidate at decision time | Kernel and logistic probabilities, ineligible abstains |
| ML06 / 031 | No fit. Query 1–12 Contract records, UTC seconds, unexpired, amounts in ticks per lot | QUBO and exact enumeration index and objective. Zero means flat. Caller supplies estimates |
| ML07 / 032 | Snapshot + Label, UTC-aware datetime using timezone.utc, midnight splits. Query exact-contract Snapshot | Inspired vs classical 15-minute premium estimate |
| ML08 / 032 | Same, including peak observed to date | Giveback interval and median, no exit instruction |
| ML09 / 033 | Observation with event and censoring, UTC minutes, midnight cutoff. Query five numbers | Weighted vs pooled survival curve through supported follow-up |
| ML10 / 033 | Observation with adjudicated verdict, same clock and query | Kernel vs Euclidean medoids, unknown plurality abstains |
| ML11 / 034 | Binary Row, UTC seconds. Query five numbers in [-1,1] after native readiness | Temperature-scaled fidelity and RBF probabilities, native 0.60 confidence threshold |
| ML12 / 034 | Same historical Row format. Query None with availability equal to cutoff | Manual-review proposal including drift and both searches, random search also exposed as baseline. Native seed 11 and budget 24 |

## Verification and limits

`python3 -B -m unittest discover -s tests -v` ran 7 tests in 1.807 s, OK. Tests cover the twelve real paths, repeatability, frozen records, source mismatch, clock failures, missing reviews, immature labels, holdout rejection and native abstention. Replay tests guard common file, socket and subprocess entry points and compare model state before and after. These checks are not an OS sandbox.

Synthetic labels encode constructed patterns. No independent performance, net expectancy, real-world calibration, synchronized market replay, quantum advantage or readiness claim. The native experiments have different targets and horizons. Independent chronological validation, verified data and release gates remain open.
