import unittest
from decimal import Decimal as D
from option_diagnostic.study import bracket, probe, study


def sample():
    bars = {t: (100, 101, 99, 100) for t in range(564, 586)}
    bars[569] = (100, 102, 99, 102)
    bars[570] = (200, 200, 200, 200)
    return bars


class Diagnostic(unittest.TestCase):
    def test_timing_and_costs(self):
        r = probe(sample(), 65)
        self.assertEqual((570, 571, 585, '100'),
                         (r['signal'], r['intended_entry'], r['exit_bar'], r['buy']))
        self.assertEqual(list(map(D, r['net_inr'].values())),
                         list(map(D, ['-132.5','-165','-230','-425','-265'])))

    def test_first_bar_double_touch(self):
        bars = sample()
        bars[571] = (100, 121, 89, 110)
        r = probe(bars, 65)
        self.assertEqual((r['reason'], r['exit_bar'], D(r['sell'])),
                         ('both_stop_first', 571, 90))

    def test_open_gaps(self):
        self.assertEqual(bracket((80,125,75,100),100), ('gap_stop',80))
        self.assertEqual(bracket((130,135,80,90),100), ('gap_target_capped',120))

    def test_missing_never_skipped(self):
        for t, status in [(566,'no_signal'), (570,'missing_bridge'),
                          (571,'missing_entry'), (572,'unresolved'), (585,'unresolved')]:
            bars = sample()
            del bars[t]
            r = probe(bars, 65)
            self.assertEqual(r['status'], status)
            self.assertIsNone(r['net_inr'])

    def test_isolation_and_duplicates(self):
        rows = [['2026-11-02',1793591100+(t-555)*60,'2026-12-29',23000,
                 'PUT' if t == 572 else 'CALL',65,*bar] for t,bar in sample().items()]
        self.assertEqual(study(rows)['counts'], {'unresolved':1,'no_signal':1})
        with self.assertRaises(ValueError):
            study(rows + rows[:1])
