# Offline integration study

**NOT_CERTIFIED. No integration acceptance or gate advancement.** G01 remains
NOT_MET on the immutable baseline. No historical or production claims. Only
the specified validation snapshots 003 through 007 and immutable baseline
were used. No concurrent work products, orders, credentials or network.

## Reproduction from this workspace

```sh
V=/srv/gdv2-research/validation
export PYTHONPATH="$PWD:$(echo $V/00[3-7]* | tr ' ' ':')"
python3 -B -m unittest discover -s tests -v
for d in "$V"/00[3-7]*; do
  (cd "$d" && python3 -B -m unittest discover -s tests)
done
```

Python 3.12. Initial integration discovery failed on positional WP01 metadata.
Changed Opportunity and ExecutionEvent to use the required keyword arguments.
Then 11 tests passed, expanded to 17 passing. Standalone counts in order were
10, 16, 15, 17 and 12 passing. Each suite ran in its own interpreter.

## Coordinator contract

Use one Coordinator per fresh, chronological synthetic study. Pass a private
WP02 SQLite archive, candidate digest, frozen 007 Memory, fixed scenario units
and profile. Call run with a WP01 Opportunity, WP04 Evidence, a mapping from
aware minute opens to independent Opening records and an inclusive study cutoff.
The caller attests to calendar, session, price and capacity provenance, evidence
vintage, candidate identity and scenario consistency. Synthetic fixtures use
placeholder hashes and constructed historical outcomes. No licensed data or
external identities were verified.

* The six exact option closes must be available by proposal time. WP02 checks
  the synthetic namespace and dated listing. The adapter checks the complete
  WP01 instrument and latest close against the proposed entry reference.
  Intraday hashes use canonical rows excluding the full partition digest.
* LittleRat reserves before 007 evaluates a five-minute enter scenario. Units
  must match. Scenario gross already includes adverse slippage and excludes
  INR 100 fees. Memory filters candidate, instrument and prior mature labels.
  The fixtures use minimum support three. Abstention cancels the reservation.
  This is a veto experiment only. No prediction quality was evaluated.
* No opening price or capacity is inferred from completed OHLC, prior close,
  proposed price or total volume. An independent synthetic opening trade with
  capacity known exactly at the first strictly later minute is required.
  The adapter books that entry with WP03's 50 bps adverse convention before
  reading any execution close. A plan breach freezes EXIT_PENDING. No forced
  liquidation price is invented.
* For open t, request only the WP02 bar ending t + one minute, as of that
  end, within cutoff. Require the independent open to match and integer
  total volume to cover opening capacity. WP03 consumes these candles lazily.
  Surviving closes update WP04 marks. Verify WP03 entry and reconcile its
  slipped exit and exact net with WP04 before closing. Opening gap fills use
  opening provenance. WP03 requires the completed candle even for a gap, so
  confirmation waits until close and the coordinator clock advances through
  that close. A missing confirmation leaves exposure blocked. Barrier fills
  are WP03 model estimates, never executable quote claims.
* Missing entry evidence cancels. A held gap invalidates the mark through
  LittleRat.observe and blocks subsequent runs. At cutoff without another
  completed interval, the last genuine WP04 state remains intact and the
  coordinator returns unresolved and locks. Only a reconciled close has net.
  Malformed data or contract exceptions propagate. Discard a failed study
  and reconcile from source. No persistence, restart, partial fills, trailing,
  handover, automatic recovery, or end-of-day liquidation is implemented.

At 400 units the synthetic target produced INR 19,400 net, a double touch
used stop first for −4,480 and an opening gap produced −8,460. Tests also
cover delayed signal and execution rows, missing and conflicting evidence,
quantity and identity mismatches, risk veto, duplicate ID, neural abstention,
reservation cleanup, breach and cutoff. No performance inference follows.

## Immutable baseline and isolated regression

```sh
B=$V/../inputs/research/golddigger-v2-1m/code
(cd "$B" && sed -n '/golddigger-v2-1m\/code\//s@/root/golddigger-v2-1m/code/@@p' ../../../research-baseline.sha256 | sha256sum -c -)
(cd "$B" && python3 -B -m unittest test_selective.Test.test_valid)
(cd "$B" && python3 -B -m unittest discover)
d=$(mktemp -d)
cp "$B"/*.py "$d"
patch -d "$d" -p1 < BASELINE-FIX.patch
(cd "$d" && python3 -B -m unittest discover)
```

All 16 baseline Python files matched the inventory. The targeted assertion
failed at line 6 and discovery passed 21/22 in this directory. WP00's 33/34
is an earlier broader report. The original plan returns risk about 1,556 and
reward 4,911.50, satisfying the 2× threshold. Direct qualify returned exactly
`(False, ['no_hunter_signal'])`. The separate patch checks that rejection,
supplies eligible CE expansion evidence only in test_valid, retains its positive
assertion and verifies explicit ineligibility. The copied suite passed 22/22.
No policy changes. Never apply to protected inputs.

A further diagnostic on a fresh copy exposed masked assertions.

```sh
d=$(mktemp -d)
cp "$B"/*.py "$d"
sed -i '/^ def q/i\  self.ctx["hunter"]={"CE":{"eligible":True,"route":"expansion"}}' "$d/test_selective.py"
(cd "$d" && python3 -B -m unittest test_selective)
```

With eligibility in shared setup, 3/7 failed. test_daily expects a single
closed record to veto, test_no_chase expects positive CE distance 2 to veto,
and test_premium expects a prior-premium check. Current policy counts six
same-side entries, checks opposed distance and ignores previous_premium.
Injecting eligibility into the already patched shared fixture also broke the
new missing-hunter control, as expected. These policy questions remain open.
The narrow positive-fixture patch does not establish negative-test coverage.
