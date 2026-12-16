import unittest,math
from regimes import select,route,EXPERTS
class Tests(unittest.TestCase):
 def test_missing(self): self.assertEqual(route([100]),('uncertain',))
 def test_invalid(self): self.assertEqual(route([100]*60+[float('nan')]),('uncertain',))
 def test_flat(self): self.assertEqual(route([100]*61),('uncertain',))
 def test_trend(self):
  r=[.0001*(-1)**i for i in range(40)]+[.001]*20; x=[100]
  for z in r:x.append(x[-1]*math.exp(z))
  self.assertIn('trending',route(x)); self.assertFalse(select(x)['decision_authority'])
 def test_catalog(self): self.assertEqual(len(EXPERTS),6); self.assertIn('abstention',select([])['experts'])
