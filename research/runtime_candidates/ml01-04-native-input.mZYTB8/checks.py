import tempfile,unittest
from pathlib import Path
from adapter import *
class Test(unittest.TestCase):
    def setUp(self):
        self.session="2026-12-16"
        self.rows,self.sha=source(self.session)
        self.asof=self.rows[-1][0]+60
    def test_exact_native_inputs_and_outcome_boundary(self):
        out=forecast(self.session,self.rows,self.asof,source_sha256=self.sha)
        self.assertEqual(set(out['models']),set(MODELS))
        self.assertEqual(sum(x['typed_input_consumed'] for x in out['models'].values()),4)
        self.assertEqual(out['models']['ML02']['challenger']['value'],'no')
        self.assertTrue(all(out['models'][k]['challenger']['abstained'] for k in ('ML01','ML03','ML04')))
        self.assertEqual(out['outcome_due_epoch'],self.asof+20*60)
        self.assertEqual(out,forecast(self.session,self.rows,self.asof+5000,source_sha256=self.sha))
        self.assertFalse(out['execution_authority'])
    def test_gap_duplicate_extra_and_future_bars(self):
        for rs in [self.rows[1:],self.rows[:-1],self.rows[:4]+self.rows[3:],self.rows+[self.rows[-1]]]:
            with self.subTest(n=len(rs)):
                with self.assertRaisesRegex(ValueError,'candles'):
                    typed_inputs(self.session,rs)
        with self.assertRaisesRegex(ValueError,'future decision features'):
            forecast(self.session,self.rows,self.asof-1,source_sha256=self.sha)
    def test_cannot_publish_prospective(self):
        with self.assertRaisesRegex(ValueError,'not enabled'):
            forecast(self.session,self.rows,self.asof,backtest_only=False,source_sha256=self.sha)
    def test_invalid_ohlc(self):
        x=list(self.rows[-1]);x[3]=x[-1]*2
        with self.assertRaisesRegex(ValueError,'invalid OHLC'):
            typed_inputs(self.session,self.rows[:-1]+[x])
    def test_model_checksum(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'model.json';p.write_text('{}')
            with self.assertRaisesRegex(ValueError,'checksum'):
                artifact(p)
    def test_training_date_boundary(self):
        d,_=artifact()
        with self.assertRaisesRegex(ValueError,'calibration'):
            forecast(d['calibration_last'],self.rows,self.asof,source_sha256=self.sha)
if __name__=='__main__':unittest.main(verbosity=2)
