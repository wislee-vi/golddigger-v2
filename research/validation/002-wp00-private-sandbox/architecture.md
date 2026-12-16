# Golddigger V2 | WP00 research architecture candidate

This describes a proposed local paper research system. Only source copies and planning records are available. No component was started. The worker prepares documentation and has no advisory, operational or release authority.

## Boundaries and flow

1. **Evidence intake.** Only permitted historical snapshots enter staging. Proposed sources include Desk, Dhan, Zerodha, WMR, TradeHub and dated market intelligence. Require permission, retention terms, source hash, exchange identity, units, observation, publication, availability and revision times. Keep private records separate. Align UTC and IST to the exchange calendar. Preserve conflicting originals, quarantine duplicates, stale data and identity conflicts, and append validated partitions atomically. Report underlying and option coverage separately by date and contract from 2017 where available.
2. **Point-in-time view.** At decision time t use only closed bars and revisions actually available by t. Never backdate news, revised macro figures or end-of-day flows. Indicators Friend builds a FeatureFrame with grouped independent evidence and missing masks. Label spot volume proxies. One-minute changes provide early signals, 3/5-minute bars show transitions, 15/30/60-minute bars show structure and closed 4h/daily/weekly bars supply context. No partial higher bar inherits a future close.
3. **Proposals.** Golden Hour Window supplies context. Big Bull proposes long CE and Big Bear long PE with quicker profit protection. Shooting Star prioritizes exceptional momentum within those books. Reversal Star may recommend an exit and temporary HandoverIntent. Operator X orders events deterministically and presents feasible Opportunities to Little Rat. No player can force entry.
4. **Risk and state.** Little Rat can veto every proposal. Check exact lot, cash premium, current equity, remaining budgets, exposure, loss caps, cooldowns and drawdown before sizing whole lots. Include fees and adverse execution in planned R. Use net outcomes for counters. Track closed and marked peaks separately. Stops only tighten. No averaging down, option writing, leverage, confidence-based risk increase or second position. See open-decisions.md for unresolved policy choices.
5. **Local ledger.** Append RiskDecision, ExecutionEvent and PositionState transitions with stable event IDs, timestamps, schema and candidate hashes, prior state, alternatives, veto and reason codes. Reconcile quantities, contract, trade IDs, net costs and equity before resuming from a checkpoint. Duplicate input must have no second effect. Keep rejected opportunities and counterfactuals separate from fills.

## Causal execution contract

For each interval apply the previously active stop first. A gap through it takes the adverse open. If stop and target both occur with unknown sequence, use adverse ordering and flag both paths for sensitivity analysis. A new signal or trail computed at bar close applies prospectively. Earliest fill is the next executable fresh quote or open after decision, with explicit liquidity, latency and slippage assumptions. Missing spreads remain a limitation.

Bind instrument ID, expiry, strike, side and lot at entry. Never roll a held contract to a new ATM label. Missing or stale held quotes leave exposure unresolved, block entries and invalidate evaluation until reconciled. Session end cannot manufacture a close. Restart must preserve that block.

One shared book follows flat → CE or PE open → exit pending → confirmed flat → optional opposite candidate. Require a later minute, fresh independent directional qualification and a new veto check before any opposite fill. Count recommendations and confirmed switches separately. Clear intent on fill, expiry or invalidation. §5.3 proposes a five-minute window and six daily handovers within directional caps. Hysteresis and cost-aware switching limit churn. Remaining flat is valid.

## Shadow research and audit

ML Researcher queries only past analogs with mature outcomes. Separate OutcomeLabel tables from features and isolate the untouched holdout. Fit transformations on training only, purge overlapping labels and embargo chronological folds. Freeze causal predictions with availability times, seeds and versions. No model service, LLM or quantum circuit calls inside replay.

Keep pattern similarity, direction probabilities and exact-option barrier probabilities distinct. Compare underlying equilibrium bands with an independent option valuation that excludes the evaluated quote from surface fitting. Compare feasible CE, PE, flat, wait, hold, exit, tighten and handover alternatives after costs and tail stress. Abstain on inadequate evidence, stale models, distribution shift or nonpositive conservative entry expectancy. Direction or cheapness alone cannot authorize a trade.

Deep Mining independently reconciles daily audits, including invalid and no-trade sessions, missed opportunities, calibration, concentration, drawdowns, costs and uncertainty. Store versioned PatternEvidence in Success, Mistake, Market, Opportunity and Strategy memories with provenance, expiry and negative findings. Limit new hypotheses to three daily. Evaluate bounded classical, neural and quantum-inspired challengers on matched folds. Research updates cannot modify active policy.

Operator X would manage local locks, idempotent jobs, resource ceilings, backup and rollback records. Key caches by partition, schema, feature/code version, warmup and relevant fold/model settings. Require cold/warm and restart equality. ExperimentManifest binds code, data, configuration and seeds. ReleaseManifest records review and rollback separately. No scheduler or integration is enabled here.

## Isolation

NIFTY paper scope only. No broker connection, credentials, network collection, alert delivery, service changes, protected-rule edits or promotion path. Optional Astra replaces the brief's Opus advisory concept per MILESTONES.md and stays disabled. Only permitted sanitized development aggregates could enter a future review. Exclude final holdout and private inputs. Record and verify advice separately. Advisory failure must leave ledgers, risk and metrics byte-identical. Missing required market or risk evidence blocks action. Human approval and independent gates remain separate from research.
