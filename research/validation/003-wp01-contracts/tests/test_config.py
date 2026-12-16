from pathlib import Path
import unittest
import yaml

ROOT = Path(__file__).resolve().parents[1] / "config"
COMMON = dict(starting_capital=100000, max_open_positions=1, max_ce_entries=6,
              max_pe_entries=6, max_losses_per_side=2, ordinary_cooldown_minutes=30,
              handover_cooldown_minutes=15, expiry_months_ahead=2,
              weekly_expiries_allowed=False, averaging_down=False, stop_widening=False,
              live_orders_enabled=False, alerts_enabled=False, astra_enabled=False,
              research_only=True)
VALUES = {
    "baseline": (5000, 5000, 10000, 15000, 2, None),
    "conservative": (1000, 2000, 2000, 4000, 2, 5, 85, 95),
    "balanced": (2000, 3500, 4000, 8000, 2, 5, 75, 85),
    "aggressive": (3500, 5000, 10000, 15000, 1.5, 5, 65, 75),
}
KEYS = "standard_risk exceptional_risk daily_loss_budget weekly_loss_budget min_net_rr peak_drawdown_stop_pct golden_score caution_score".split()


def check(name, raw):
    expected = dict(COMMON, **dict(zip(KEYS, VALUES[name])))
    data = yaml.safe_load(raw)
    if type(data) is not dict or len(yaml.compose(raw, Loader=yaml.SafeLoader).value) != len(data):
        raise ValueError("expected unique profile keys")
    if data != expected or any(type(data[k]) is not type(v) for k, v in expected.items()):
        raise ValueError("unexpected profile")


class Profiles(unittest.TestCase):
    def test_exact(self):
        for name in VALUES:
            check(name, (ROOT / (name+".yaml")).read_text())

    def test_invalid(self):
        raw = (ROOT / "baseline.yaml").read_text()
        for change in (dict(live_orders_enabled=True), dict(max_open_positions=True),
                       dict(min_net_rr=float("nan")), dict(golden_score=75),
                       dict(peak_drawdown_stop_pct=5), dict(research_only=False)):
            with self.assertRaises(ValueError):
                check("baseline", yaml.safe_dump(dict(yaml.safe_load(raw), **change)))
        with self.assertRaises(ValueError):
            check("baseline", raw+"alerts_enabled: false\n")
