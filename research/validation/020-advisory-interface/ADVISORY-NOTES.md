# WP11 local advisory research candidate

Section 19 and its extensions were absent from the isolated checkout. The field names, limits, review actions and audit retention below are provisional choices based on the brief. Compatibility with the original specification and a complete WP11 gap inventory remain unverified.

## Interface

`AdvisoryClient().advise()` records and returns `disabled` without inspecting inputs. Only an explicit boolean `enabled=True` enables local verification. The caller supplies two separate plain Python dictionaries to `advise(snapshot, candidate)`. The client never generates a candidate. See `SyntheticLocalTests.setUp` for a synthetic local example. No fixture represents an Astra response.

- The trusted snapshot requires `snapshot_id`, `facts` (up to 64) and `untrusted_text`. Supply an independently prepared snapshot with a unique ID per revision. Text is limited to 2,048 characters before and after normalization. The verifier normalizes Unicode, removes control characters, collapses whitespace and discards the result before evaluating claims.
- The untrusted candidate requires the same `snapshot_id`, boolean `abstain`, `claims` (up to eight) and `proposals` (up to three). An explicit abstention requires two empty lists. A missing candidate also yields abstention.
- Each claim must match a unique snapshot fact by `fact_id`, `evidence_id`, `metric`, `unit` and numeric `value`, including numeric type. Values must be finite and within ±10¹⁵. Identifiers use up to 64 ASCII letters, digits, periods, underscores or hyphens and start with a letter or digit.
- Each proposal contains an `action` and a nonempty list of distinct `fact_ids`. Allowed actions are `check_data_quality`, `replicate_analysis` and `review_assumptions`. Every reference must resolve to a verified claim and every claim must be cited. Duplicate proposals, extra fields or any invalid claim cause the entire candidate to abstain.

Every decision has review-only restrictions and disallows execution and automatic promotion. The per-client `audit_log` retains UTC timestamps and immutable decisions in memory for the client's lifetime. Rejections retain a reason code and omit input contents. Successful records include the verified facts and proposals. Use synthetic local data only.

## Missing or outside this candidate

- No independent evidence ingestion, source authentication, freshness checks or corroboration. Verification establishes consistency with the supplied snapshot. A fabricated snapshot can support fabricated claims.
- No upstream schema adapters, model integration, generated analysis, model quality evaluation or comparison against actual WP11 fixtures.
- No durable audit storage, reviewer interface or approval workflow. No external calls, credentials, broker connections, order handling, deployment or promotion path.

## Local verification

On Python 3.12.3, `python3 -B -m unittest discover -s tests -v` ran 10 synthetic tests and all passed. Coverage includes the disabled path, review flags, audit isolation, exact evidence matching, schema and numeric rejection, abstention, proposal bounds, text isolation, mixed claims and collection limits.
