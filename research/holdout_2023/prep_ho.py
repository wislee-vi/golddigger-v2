"""golddigger full test 1: data preparation. Plain code, no AI, no network.

Reads the saved market data (wislee-vi/market-data) and writes one pickle with:
  n1   NIFTY 1-minute bars (regular session only), 2023-01-01 onward  -> list of (epoch, o, h, l, c)
  vix  INDIA VIX 1-minute closes {epoch: close}
  opt  next-month (expiryCode 2) option 15-minute candles, by day -> {bar_start_epoch: {strike: {"CE": {...}, "PE": {...}}}}
  dmap per-day contract map (next-month expiry, lot)
"""
import json, lzma, os, sys, pickle, datetime as dt

MD = sys.argv[1]           # path to the market-data checkout
OUT = sys.argv[2]
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
sys.path.insert(0, os.path.join(MD, "scripts"))
import resample as RS      # noqa: E402  (the repo's own 1-minute loader / session filter)


def day_of(t):
    return dt.datetime.fromtimestamp(t, IST).date()


def main():
    n_all = RS.load_1m("nifty")
    n1 = [r for r in RS.resample(n_all, 1) if r[0] >= int(dt.datetime(2023, 1, 1, tzinfo=IST).timestamp())]
    v_all = RS.load_1m("vix")
    vix = {r[0]: r[4] for r in RS.resample(v_all, 1) if r[0] >= int(dt.datetime(2023, 1, 1, tzinfo=IST).timestamp())}
    spot_at = {r[0]: r[4] for r in n1}
    dm0 = json.load(open(os.path.join(MD, "maps", "daymap_ho.json")))
    dmap = {d: {"far": v["exp"], "dte_far": v["dte"], "lot": v["lot"], "near": None} for d, v in dm0.items() if v["code"] == 2}

    opt, stats = {}, {"rows": 0, "bad_strike": 0, "dup": 0}
    files = [("CE", f) for f in ("wide_ho_call_0", "wide_ho_call_1")] + [("PE", f) for f in ("wide_ho_put_0", "wide_ho_put_1")]
    for side, fn in files:
        key = "ce" if side == "CE" else "pe"
        for line in lzma.open(os.path.join(MD, "dhan", fn + ".jsonl.xz"), "rt"):
            j = json.loads(line)
            c = j.get(key)
            if not c or j.get("code") != 2:
                continue
            ts = c.get("timestamp") or []
            for i in range(len(ts)):
                t = int(ts[i])
                d = day_of(t).isoformat()
                if d not in dmap:
                    continue
                strike = float(c["strike"][i] or 0)
                # the spot the 15-minute candle closes on = NIFTY 1-minute close of the bar starting 1 minute before its end
                s_close = spot_at.get(t + 14 * 60)
                if s_close is None or not strike or abs(strike - s_close) > 1500:
                    stats["bad_strike"] += 1      # e.g. Bank Nifty strikes leaking into the series
                    continue
                rec = {"c": float(c["close"][i]), "h": float(c["high"][i]), "l": float(c["low"][i]),
                       "v": float(c["volume"][i] or 0), "oi": float(c["oi"][i] or 0), "iv": float(c["iv"][i] or 0),
                       "off": j["off"]}
                slot = opt.setdefault(d, {}).setdefault(t, {}).setdefault(strike, {})
                if side in slot:
                    stats["dup"] += 1
                    if abs(j["off"]) >= abs(slot[side]["off"]):
                        continue
                slot[side] = rec
                stats["rows"] += 1
    pickle.dump({"n1": n1, "vix": vix, "opt": opt, "dmap": dmap, "stats": stats}, open(OUT, "wb"))
    print(json.dumps(stats), "days with options:", len(opt), min(opt), max(opt), "nifty bars:", len(n1))


if __name__ == "__main__":
    main()
