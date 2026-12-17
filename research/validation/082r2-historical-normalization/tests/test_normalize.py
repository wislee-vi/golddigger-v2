import unittest,sqlite3
from normalize import schema,valid,num,session,start,index_status
class Test(unittest.TestCase):
 def test_schema(self):
  c=sqlite3.connect(':memory:');schema(c);self.assertEqual(len(c.execute('pragma table_info(option_observations)').fetchall()),22)
 def test_prices(self):self.assertTrue(valid((1,2,1,2)));self.assertFalse(valid((0,0,0,1)));self.assertIsNone(num(''));self.assertIsNone(num('nan'))
 def test_session(self):self.assertEqual(session(start('2017-04-03')),'2017-04-03')
 def test_off_minute(self):
  t=start('2017-04-03');self.assertEqual(index_status(t+1,1,(1,2,1,2)),'off_minute');self.assertEqual(index_status(t,1,(1,2,1,2)),'regular')
