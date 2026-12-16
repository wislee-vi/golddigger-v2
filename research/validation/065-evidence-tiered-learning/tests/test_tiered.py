import unittest,math
from tiered import archived_days,fit,summary,prediction_event
from neural_fabric import Journal
from datetime import datetime
class TierTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
    cls.days=archived_days()
    cls.m=fit(cls.days,15)
    cls.r=fit(cls.days,15,'reversal')
 def test_partition(self):
    m=self.m
    self.assertEqual(len(self.days),56)
    self.assertLess(max(m.training_dates),min(m.calibration_dates))
    self.assertLess(max(m.calibration_dates),min(m.evaluation_dates))
    self.assertLess(max(m.evaluation_dates),'2026-11-25')
 def test_probabilities(self):
    day=self.m.evaluation_dates[0]
    from tiered import feature
    for m in (self.m,self.r):
     for p in m.predict(day,feature(self.days[day],60)).values():
      self.assertAlmostEqual(sum(p),1)
      self.assertTrue(all(0<=v<=1 for v in p))
 def test_metrics(self):
    for m in (self.m,self.r):
     for v in summary(m,self.days).values():
      self.assertGreater(v['n'],0)
      self.assertTrue(math.isfinite(v['loss']))
 def test_no_evaluation_fit_leakage(self):
    changed=dict(self.days)
    day=self.m.evaluation_dates[0];changed[day]={i:v*1.001 for i,v in changed[day].items()}
    self.assertEqual(fit(changed,15).fit_sha256,self.m.fit_sha256)
 def test_holdout_and_early_rejected(self):
    from tiered import feature
    x=feature(self.days[self.m.evaluation_dates[0]],60)
    for d in ('2026-11-25',self.m.training_dates[0],self.m.calibration_dates[0]):
     with self.assertRaises(ValueError):self.m.predict(d,x)
 def test_event_and_retry(self):
    day=self.m.evaluation_dates[0];prefix={i:self.days[day][i] for i in range(61)}
    ts=int(datetime.fromisoformat(day+'T10:16:00+05:30').timestamp())
    e=prediction_event(self.m,day,60,prefix,ts,'l1')
    j=Journal(':memory:',4)
    try:
     self.assertTrue(j.append(e));self.assertFalse(j.append(e))
     p=list(j.replay(e.received))[0]['payload']
     self.assertFalse(p['decision_authority']);self.assertFalse(p['authenticated_labels'])
     with self.assertRaises(ValueError):prediction_event(self.m,day,60,{**prefix,61:100},ts,'future')
    finally:j.close()
