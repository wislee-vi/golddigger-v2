import unittest,tempfile
from pathlib import Path
from dataclasses import replace
from tiered import archived_days,fit,prediction_event
from feedback import outcome,boundary
from experience_ledger import review
from neural_fabric import Journal
class Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
    days=archived_days();cls.m=fit(days,15);cls.date=cls.m.evaluation_dates[0];cls.day=days[cls.date];i=20
    cls.p=prediction_event(cls.m,cls.date,i,{k:cls.day[k] for k in range(i+1)},boundary(cls.date,i),'p')
    cls.o=outcome(cls.m,cls.date,i,cls.day,boundary(cls.date,i+15),cls.p)
 def test_restart_and_pending(self):
    with tempfile.TemporaryDirectory() as d:
     path=str(Path(d)/'ledger.sqlite');j=Journal(path,8);j.append(self.p);j.close()
     j=Journal(path,8)
     try:
      self.assertEqual(review(j,self.p.received)['pending'],1);j.append(self.o)
      r=review(j,self.o.received);self.assertEqual((r['predictions'],r['matured'],r['pending']),(1,1,0));self.assertEqual(len(r['metrics']),2);self.assertFalse(r['promotion'])
      self.assertFalse(j.append(self.o));self.assertEqual(review(j,self.o.received),r)
     finally:j.close()
 def test_orphan(self):
    j=Journal(':memory:')
    try:
     j.append(self.o)
     with self.assertRaises(ValueError):review(j,self.o.received)
    finally:j.close()
 def test_bad_lineage(self):
    j=Journal(':memory:')
    try:
     j.append(self.p);j.append(replace(self.o,payload={**self.o.payload,'prediction_sha256':'bad'}))
     with self.assertRaises(ValueError):review(j,self.o.received)
    finally:j.close()
 def test_bad_maturity(self):
    j=Journal(':memory:')
    try:
     j.append(self.p);j.append(replace(self.o,occurred=self.p.occurred))
     with self.assertRaises(ValueError):review(j,self.o.received)
    finally:j.close()
 def test_no_promotion(self):
    j=Journal(':memory:')
    try:
     j.append(replace(self.p,payload={**self.p.payload,'decision_authority':True}))
     with self.assertRaises(ValueError):review(j,self.p.received)
    finally:j.close()
