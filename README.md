# GoldDigger V2

A modular, evidence-driven NIFTY options research and decision-support system. GoldDigger combines causal market features, classical and quantum-inspired machine learning, historical replay, portfolio risk controls and persistent research workflows.

**Release status: research only — NOT CERTIFIED / NO-GO. No live order authority.** Public source availability does not imply production readiness, profitability, or an open-source license.

## Architecture

```mermaid
flowchart TD
 A[Authorized market and intelligence sources] --> B[Authentication and normalization]
 B --> C[Canonical candles and causal feature registry]
 C --> D[Eight timeframes and six regime experts]
 D --> E[ML01–04 directional intelligence]
 C --> F[ML05–08 opportunity and position intelligence]
 C --> H[ML09–12 experience and adaptation]
 E --> J[QNE shared blackboard and calibrated fusion]
 F --> J
 H --> J
 J --> K[Independent risk veto and accounting]
 K --> L[Research decision or abstention]
 L --> M[Immutable evidence and matured outcomes]
 M --> N[Independent validation and controlled learning]
 N --> C
 N --> P[Five-level testing and fifteen release gates]
 P --> Q[Separate production approval]
```

The diagram describes the target architecture; not every connection has been independently accepted.

## Functional capabilities

| Capability | Function and boundaries |
|---|---|
| Index forecasting | Completed NIFTY candles feed classical and quantum-inspired directional forecasts; later outcomes are matched and scored. |
| Decision Workspace | Regime, historical analogues, what-if ranges, call/put context, paper admission, audit and grounded chat. No order authority. |
| Data acquisition | Authorized Dhan, NSE, Zerodha and desk evidence; external news, FII/DII and economic intelligence are approved research extensions, not certified live integrations. |
| Canonical data | Normalize NIFTY/VIX bars, validate regular-session coverage, reconcile conflicts and increment daily archives. |
| Contract identity | Match dated instrument identifiers, expiry, strike, side and lot; quarantine ambiguous rolling contracts and invalid quotes. |
| Shared features | Causal indicators, eight timeframes, reusable feature partitions and versioned knowledge. |
| QNE | Twelve typed ML interfaces, six regime experts, shared blackboard, mathematical methods, calibrated fusion and persistent experience. |
| Pattern intelligence | Historical analogue matching, regime-aware patterns and outcome-linked feedback; predictive advantage must be demonstrated. |
| Fair value and what-if | Compare candidate premiums and scenarios under explicit assumptions; executable depth and costs are required for trading claims. |
| Paper admission | Evidence-based eligibility and rejection; no fabricated fills or P&L. |
| Accounting | Research position, cash, fee and P&L reconciliation; actual broker reconciliation remains a gate. |
| Risk | Full-premium exposure, pooled risk, concentration, cutoff and independent veto; advisory output cannot authorize orders. |
| Personal trade research | Owner-only historical analytics and paper replay; private account data is excluded. |
| Advisory controls | Independent manual provider switches; external AI must remain optional and unable to override risk. |
| Operations | Dependency-aware allocation, bounded workers, incremental caches, checkpoints, atomic cycles, duplicate prevention and recovery. |
| Release factory | Immutable evidence, regression, independent review and explicit production approval. |

## Machine learning register

| ID | Function | Acceptance dependency |
|---|---|---|
| ML01 | Market regime classification | Calibrated down/range/up predictions and baseline comparison |
| ML02 | Bullish direction | Frozen native model and independent prospective validation |
| ML03 | Bearish direction | Reliable class-specific precision, recall and coverage |
| ML04 | Reversal/handover | Causal reversal eligibility and confirmation |
| ML05 | Entry meta-labelling | Authenticated candidate and matured net outcome |
| ML06 | Strike optimization | Exact eligible contracts, executable depth and realistic costs |
| ML07 | Premium prediction | Same-contract executable premium labels |
| ML08 | Giveback/exit intelligence | Continuous held-contract path and realized exit labels |
| ML09 | Holding duration | Reconciled episodes and censoring |
| ML10 | Mistake recognition | Independently adjudicated trade mistakes |
| ML11 | Confidence calibration | Matched frozen predictions and matured labels |
| ML12 | Adaptation | Accepted baseline, drift evidence and manual promotion |

Quantum-inspired fidelity kernels, support-vector methods, CUSUM, QUBO optimization and classical challengers run on classical computers. No quantum hardware or quantum advantage is claimed. Abstention is a required safety behavior.

## Implementation and certification

The [implementation status](docs/IMPLEMENTATION-STATUS.md) records the published evidence snapshot: twelve research implementations, four actual typed inputs, one native non-abstaining research output and zero independently accepted models. These are snapshot counts, not a live dashboard.

| Cycle | Scope |
|---|---|
| C01 | Synthetic lifecycle and recovery |
| C02 | Exact contract identity |
| C03 | Historical reconciliation |
| C04 | Common accounting |
| C05 | Pooled risk veto |
| C06 | Full regression |
| C07 | QNE interconnection |
| C08 | Model validation |
| C09 | Health and recovery |
| C10 | Forward paper validation |
| C11 | Controlled shadow release |

IMP01–12 cover contract identity, lifecycle, audit-counter persistence, candle reconciliation, accounting, personal trade research, aggregate exposure, session coverage, model comparison, causal provenance, broker reconciliation and measured optimization.

| Gate | Required evidence |
|---|---|
| G01 | Full regression and integration |
| G02 | Authenticated data and continuous held quotes |
| G03 | Reproducible causal manifest |
| G04 | Positive net expectancy with uncertainty |
| G05 | Untouched chronological holdout |
| G06 | Cost and latency stress |
| G07 | Risk and exposure |
| G08 | Concentration |
| G09 | At least 30 accepted forward paper sessions |
| G10 | At least 50 accepted reconciled forward trades |
| G11 | Operational recovery and rollback |
| G12 | Explicit production approval |
| G13 | Advisory independence |
| G14 | Independent quality and risk disposition |
| G15 | At least 30 accepted forward flag sessions |

Five-level testing: L1 code quality; L2 stress; L3 performance; L4 best/worst-case scenarios; L5 defect remediation and independent retest. All applicable gates must pass; synthetic tests cannot replace real evidence. Engineering, Data, Research, Quality, Risk Safety and Operations own distinct responsibilities. No independent review is implied by a department name.

## Repository layout

- `src/`: forecast, decision workspace, shadow audit, paper admission, canonical data, advisory and personal replay.
- `desk/`: V2 patch against the separately supplied pre-V2 shell; verify base hashes before applying.
- `research/validation/`: numbered GD development candidates, tests and manifests.
- `research/runtime_candidates/`: isolated QNE and integration candidates.
- `research/historical_release/`, `research/model_build/`, `research/unified/`: replay, model export and unified research.
- `deploy/systemd/`: host-specific deployment references, not installation instructions.
- `docs/`: approved scope, closure plans, status and source integrity.
- `tools/`: safe fixture verification.

## Safe local verification

Clone the repository and use Python 3 on a disposable development environment:

```sh
git clone https://github.com/wislee-vi/golddigger-v2.git
cd golddigger-v2
sh tools/verify-safe-subsystems.sh
```

The fixture checks create a temporary fake owner binding and do not contact a broker. They do not establish production acceptance. Other research modules require their documented dependencies and authorized data; absolute VPS paths may need adaptation. Do not install the systemd references blindly.

## Detailed documentation

- [Approved consolidation](docs/APPROVED-CONSOLIDATION-20261216.md)
- [Master implementation plan](docs/NEXT-IMPLEMENTATION-PLAN.md)
- [End-to-end integration scope](docs/APPROVED-END-TO-END-39.md)
- [Authenticated training closure](docs/AUTHENTICATED-TRAINING-CLOSURE.md)
- [Directional ML acceptance](docs/ML01-04-ACCEPTANCE-CLOSURE.md)
- [Five-level testing](docs/FIVE-LEVEL-TESTING-GATE.md)
- [Implementation status](docs/IMPLEMENTATION-STATUS.md)
- [Source snapshot manifest](docs/SOURCE-SNAPSHOT-MANIFEST.json)

## Data, security and limitations

API secrets, owner configuration, account/trade records, raw market bars, archived option data, original desk shell and runtime databases are excluded. Derived model parameters are included; the analogue reference set must be regenerated from authorized historical data. Historical candles do not prove executable quotes, point-in-time availability or fills. The repository is not a standalone broker application. Do not use it for real-money execution. No license is granted by this README; respect applicable rights and data-provider terms.
