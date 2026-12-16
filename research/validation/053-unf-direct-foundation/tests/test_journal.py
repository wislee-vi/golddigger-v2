import unittest,tempfile
from dataclasses import replace
from pathlib import Path
from neural_fabric import Journal,Event
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.path=Path(self.tmp.name)/'journal.db'; self.j=Journal(self.path,2); self.e=Event('a','market','fixture','2026-01-01T00:00:00+00:00','2026-01-01T00:01:00+00:00','fixture-only','synthetic',{'close':100})
 def tearDown(self): self.j.close(); self.tmp.cleanup()
 def test_idempotent(self): self.assertTrue(self.j.append(self.e)); self.assertFalse(self.j.append(self.e))
 def test_conflict(self):
  self.j.append(self.e)
  with self.assertRaises(ValueError): self.j.append(replace(self.e,payload={'close':101}))
 def test_asof(self):
  self.j.append(self.e); self.assertEqual(list(self.j.replay(self.e.occurred)),[]); self.assertEqual(len(list(self.j.replay(self.e.received))),1)
 def test_future(self):
  with self.assertRaises(ValueError): self.j.append(replace(self.e,received='2025-01-01T00:00:00+00:00'))
 def test_naive(self):
  with self.assertRaises(ValueError): self.j.append(replace(self.e,received='2026-01-01T00:01:00'))
 def test_capacity(self):
  self.j.append(self.e); self.j.append(replace(self.e,event_id='b'))
  with self.assertRaises(OverflowError): self.j.append(replace(self.e,event_id='c'))
 def test_persistence(self):
  self.j.append(self.e); self.j.close(); self.j=Journal(self.path); self.assertEqual(len(list(self.j.replay(self.e.received))),1)
 def test_corruption(self):
  self.j.append(self.e); self.j.db.execute("UPDATE events SET body='{}'"); self.j.db.commit()
  with self.assertRaises(ValueError): list(self.j.replay(self.e.received))
 def test_invalid_mode(self):
  with self.assertRaises(ValueError): self.j.append(replace(self.e,mode='verified'))
