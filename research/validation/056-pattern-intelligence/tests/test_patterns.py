import unittest
from patterns import bucket,evaluate
class Tests(unittest.TestCase):
 def test_bucket(self): self.assertEqual([bucket(x) for x in (-1,-.001,-.0001,.0001,.001,1)],list(range(6)))
 def test_split(self):
  r=[dict(session=f'2026-01-{i:02}',horizon=5,past_return=.001,direction=1) for i in range(1,11)]; a=evaluate(r); self.assertEqual(a['train_sessions'],7); self.assertEqual(a['metrics'][5]['n'],3); self.assertFalse(a['promoted'])
 def test_no_future_training(self):
  r=[dict(session=f'2026-01-{i:02}',horizon=5,past_return=.001,direction=1 if i<8 else -1) for i in range(1,11)]; a=evaluate(r); self.assertEqual(a['metrics'][5]['pattern_accuracy'],0); self.assertEqual(a['pattern_counts']['5:4'],{1:7})
 def test_insufficient(self):
  with self.assertRaises(ValueError): evaluate([])
