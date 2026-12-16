import unittest, math, json
from dataclasses import replace
from tiered import archived_days,fit,prediction_event
from feedback import run,outcome,boundary
from neural_fabric import Journal
class FeedbackTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
    cls.days=archived_days();cls.m=fit(cls.days,15)
    cls.date=cls.m.evaluation_dates[0];cls.day=cls.days[cls.date];cls.i=20
    cls.p=prediction_event(cls.m,cls.date,cls.i,{k:cls.day[k] for k in range(cls.i+1)},boundary(cls.date,cls.i),'p')
 def test_maturity(self):
    with self.assertRaises(ValueError):outcome(self.m,self.date,self.i,self.day,boundary(self.date,self.i+14),self.p)
 def test_gap(self):
    d=dict(self.day);del d[self.i+3]
    with self.assertRaises(ValueError):outcome(self.m,self.date,self.i,d,boundary(self.date,self.i+15),self.p)
 def test_lineage(self):
    p=replace(self.p,payload={**self.p.payload,'fit_sha256':'bad'})
    with self.assertRaises(ValueError):outcome(self.m,self.date,self.i,self.day,boundary(self.date,self.i+15),p)
 def test_journal(self):
    o=outcome(self.m,self.date,self.i,self.day,boundary(self.date,self.i+15),self.p)
    j=Journal(':memory:',4)
    try:
     j.append(self.p);j.append(o)
     self.assertEqual(len(list(j.replay(self.p.received))),1)
     self.assertEqual(len(list(j.replay(o.received))),2)
     self.assertFalse(o.payload['decision_authority']);self.assertIsNone(o.payload['net_return'])
     self.assertFalse(j.append(o))
    finally:j.close()
 def test_all_horizons(self):
    report=run(self.days)
    self.assertTrue(all(f'direction:{h}' in report['results'] for h in (5,15,30,60,120)))
    self.assertEqual(len(report['results'])+len(report['blocked']),10)
    self.assertFalse(report['independent_holdout'])
    for item in report['results'].values():
     for m in item['metrics'].values():
      self.assertGreater(m['n'],0);self.assertTrue(math.isfinite(m['logloss']))
    print('L1_REPORT='+json.dumps(report,sort_keys=True))
