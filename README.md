# GoldDigger V2

Private source snapshot of the WisleeTrades decision and research workflows, captured 16 December 2026.

| Layer | Status at capture |
|---|---|
| Live index direction | Classical forecast and quantum-inspired fidelity challenger run on completed NIFTY candles on a classical CPU. Forward outcomes are matched and scored later. |
| Decision Workspace | Regime, matched historical index setups, arithmetic and historical what-if ranges, Call/Put context, paper admission, audit and grounded chat. No order authority. |
| Native QNE | Twelve registered research interfaces. They abstain without eligible point-in-time training labels and exact-contract evidence. |
| Paper admission | Isolated evidence gate; unverified fills and P&L are not produced. Existing paper bots are not replaced. |
| My Trading Patterns | Owner-only analytics and historical paper replay beside prior observed broker fills. No live copying or fabricated fills. |
| Advisory preferences | Owner-only, independent switches. Providers are not connected to this preview. |
| Daily index archive | Regular-session NIFTY/VIX files are normalized, checked and iterated after close. Executable option quotes are not part of this archive. |

Real-money execution is intentionally not included or enabled.

## Layout

- `src/`: deployed forecast, decision workspace, shadow audit, independent paper admission, data normalization and cycle, advisory preference, and personal-replay components.
- `desk/desk-main-v2.patch`: only the GoldDigger V2 changes against the pre-V2 WisleeTrades shell. Check `desk/base-and-live-sha256.json` before applying.
- `research/`: archived research code, tests, manifests, frozen model export recipes, and replay harness. Historical sessions and training inputs are supplied separately on the authorized VPS.
- `deploy/systemd/`: deployment reference snapshots. Review path bindings, permissions, proxy routing and host-specific settings before use; do not install these files blindly.

## Verification and non-included files

The paper-admission tests use synthetic evidence; they do not prove fills. The personal replay tests use fixture fills; no account records ship with the repository. The original desk shell, API secrets, owner configuration, account and trade data, raw market bars, archived option data, source packages, and runtime state are deliberately excluded. Derived model parameter files are included; the analogue reference set has to be regenerated from the authorized NIFTY archive before running the live Decision Workspace service. The checked-in code is not an independently deployable broker app.

The standalone fixture checks create a temporary fake owner binding and never contact a broker:

```sh
./tools/verify-safe-subsystems.sh
```

For deployed research validation, see `research/historical_release/README.md` and `research/unified/README.md`. The data archive, exact contract checks and paper reconcilers are always separate evidence layers.
