import copy,unittest
from historical import build,package,H
from fusion_mainline import run
from unified_project import evidence_report
class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.replay=run()
        cls.evidence=evidence_report()
        cls.r=package(cls.replay,cls.evidence)
    def test_complete_horizons(self):
        self.assertEqual(set(self.r['scores']),set(map(str,H)))
        self.assertGreater(self.r['development_sessions'],0)
    def test_separation(self):
        self.assertEqual(self.r['sources']['claude_reference']['tier'],'synthetic_fixture')
        self.assertEqual(self.r['sources']['option_candles']['tier'],'retrospective')
    def test_no_fills_authority(self):
        self.assertEqual((self.r['action'],self.r['observed_executable_fills'],self.r['option_pnl']),('WAIT',0,None))
        self.assertFalse(self.r['execution_allowed'])
        self.assertFalse(self.r['production_certified'])
    def test_reject_authority(self):
        r=copy.deepcopy(self.replay)
        r['decision']['execution_allowed']=True
        with self.assertRaises(ValueError):package(r,self.evidence)
    def test_reject_mislabeled_evidence(self):
        e=copy.deepcopy(self.evidence)
        e['sources']['option_candles']['executable_quote_evidence']=True
        with self.assertRaises(ValueError):package(self.replay,e)
    def test_reject_incomplete_run(self):
        r=copy.deepcopy(self.replay)
        r['reports'].pop('5')
        with self.assertRaises(ValueError):package(r,self.evidence)
    def test_preserve_candle_stress_rule(self):
        self.assertIn('stop_first_plus_adverse_low',self.r['candle_policy'])
    def test_optional_checks(self):
        for name in ('quote_capture','forward_paper'):
            self.assertEqual(self.r[name],'optional_for_research_not_run')
