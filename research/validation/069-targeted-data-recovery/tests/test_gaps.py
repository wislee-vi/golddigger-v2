import unittest
from datetime import datetime
from gaps import inventory,IST
T=int(datetime(2026,11,2,9,15,tzinfo=IST).timestamp())
def row(i,strike=24000):return ['2026-11-02',T+i*60,'2026-12-29',strike,'CALL',65,100,100,100,100]
class Tests(unittest.TestCase):
 def test_gap(self):self.assertEqual(inventory([row(0),row(2)])['gaps'][0]['missing_bar_start'],T+60)
 def test_complete(self):self.assertEqual(inventory([row(0),row(1)])['missing_interior_bars'],0)
 def test_contract_separation(self):self.assertEqual(inventory([row(0),row(2,24100)])['missing_interior_bars'],0)
 def test_duplicate(self):
  with self.assertRaises(ValueError):inventory([row(0),row(0)])
 def test_authority(self):self.assertFalse(inventory([row(0)])['exact_identity_verified'])
