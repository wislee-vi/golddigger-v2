# Independent synthetic risk stress study

**NOT_CERTIFIED. 16 passed, 1 failed.** The failing assertion remains active.
No rules, profiles, staged code or acceptance gates changed. No network,
market data, production orders or performance inference.

## Reproduce offline

From 026 in Bash with Python and PyYAML installed, use the staged validation
trees. The last three paths supply synthetic fixture builders for 017.
The first command emits 12 JSON lines. The test command exits 1.

```bash
v=/srv/gdv2-research/validation
export PYTHONPATH="$PWD:$(echo "$v"/0{03..17}-* | tr ' ' ':'):$v/009-strategy-players/tests:$v/013-candle-replay/tests:$v/017-unified-research/tests"
python3 -B -m risk_stress.study
python3 -B -m unittest discover -s tests -v
```

Basis was the original local OPUS-BRIEF-extracted.txt §§0.4, 7, 9 and WP04,
the four reviewed WP01 profiles, 006 LittleRat and 017 Coordinator.
WP04 checks its YAML pins. Tests call candidate decisions, fills, observations
and the unified run method. Only fixture construction comes from staged tests.
The scenario IDs and digests are synthetic. Each matrix row starts with a
fresh INR 100,000 book.

## Planned and realized losses

Golden trend CE, score 95, standard allowance, 50-unit lots, entry 100,
stop 90, target 150, adverse 50 bp each way and INR 100 round trip.
The matrix supplies already slipped execution prices. At the planned stop
fill of 89.55 every loss equals plan. For quantity Q and slipped exit X,
loss is (100.50 − X) × Q + 100. All amounts below are INR, losses positive.

| Profile | Units | Plan / allowance | Loss at 75 | Loss at 50 | Excess over plan at 50 | Daily / weekly excess at 50 | Closed DD at 50 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline | 400 | 4,480 / 5,000 | 10,300 | 20,300 | 15,820 | 10,300 / 5,300 | 20.30% |
| Conservative | 50 | 647.50 / 1,000 | 1,375 | 2,625 | 1,977.50 | 625 / 0 | 2.625% |
| Balanced | 150 | 1,742.50 / 2,000 | 3,925 | 7,675 | 5,932.50 | 3,675 / 0 | 7.675% |
| Aggressive | 300 | 3,385 / 3,500 | 7,750 | 15,250 | 11,865 | 5,250 / 250 | 15.25% |

All plans fit. Both adverse exits exceeded every profile's allowance.
At 75 only baseline exceeded its daily budget (by 300), and aggressive
crossed its 5% closed drawdown stop. At 50 balanced also crossed 5%.
Baseline has no peak stop. These are realized overshoots permitted by gap
mechanics. They demonstrate why approval cannot guarantee a loss ceiling.
The matrix measures WP04 accounting conditional on fills. It does not
establish executable liquidity or independently validate gap price selection.

## State and timing checks

- A gross gain of 0.10 per unit still counted as a net loss. CE/PE/CE
  allowances were 5,000, 3,750 and 2,500 before strategy suspension.
  A win reset the streak while preserving side losses. Two losses or six
  entries blocked that side. Ordinary and opposite handover entry were
  blocked one minute early and permitted at 30 and 15 minutes respectively.
- Thursday baseline loss of 14,300 blocked further daily risk. Friday's
  remaining 700 weekly room allowed one lot. A 20,300 loss blocked Friday.
  Both allowed 400 units Monday. Challenger peak stops survived rollover.
- A raw mark of 50 valued liquidation at 49.75. Marked equity fell to
  79,600 while closed equity stayed 100,000 until confirmation. A separate
  rising then falling path gave 6,368 / 107,460 marked drawdown with zero
  closed drawdown. The entry gate uses closed equity. Samples miss intrabar peaks.
- Widening was rejected, the prior stop took precedence and exit pending
  survived a rebound. Duplicate proposals and fills produced no duplicate
  accounting. A stale mark froze exposure. Cash tests isolated premium
  affordability with zero slip, comparing 100,100 required against exactly
  100,000. All four vetoed the former and accepted the latter.

## Unified findings and limits

**FAIL — test_cutoff_reconciliation.** At the entry-only cutoff the result
and player state say unresolved. WP04 retains OPEN with mark_valid false.
Re-entry was blocked and exposure preserved. The independent reconciliation
check requires both records to identify unresolved exposure under §9.
008 only records missing observations after the last book timestamp.
The cutoff equals that timestamp, and 017 checks position identity without
checking this status. A reader using WP04 status alone misses the freeze.
No later mark or exit was invented.

017 rejected stale evidence and replayed frames. A double touch lost 4,480
and counted once. An opening of 130 filled at 130.65, raising initial stop
risk to 16,540 against 4,480 planned. Both layers retained pending exposure.
There was no confirmed exit or realized loss in that case.

017 pins baseline and uses a fixed scenario quantity and private 008
settlement method. Challenger, rollover, trailing and handover results are
standalone WP04 evidence. Continuous management, partial fills, durable
deduplication across restarts and recovery of unresolved positions remain
unverified. Freshness and monthly eligibility depend on caller attestations.
No profile selection or promotion follows.
