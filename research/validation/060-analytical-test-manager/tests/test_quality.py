import unittest
from quality import summarize
class Tests(unittest.TestCase):
 def test_multiple(self): self.assertEqual(summarize('Ran 106 tests in 1s\nOK\nRan 17 tests in 1s\nFAILED (failures=1)\n',1)['tests'],123)
 def test_failure(self): self.assertEqual(summarize('Ran 2 tests in 1s\nFAILED (errors=1)\n',1)['status'],'FAIL')
 def test_pass(self): self.assertEqual(summarize('Ran 2 tests in 1s\nOK\n',0)['status'],'PASS')
 def test_missing(self): self.assertEqual(summarize('',0)['status'],'INCOMPLETE')
 def test_skip(self): self.assertEqual(summarize('Ran 2 tests in 1s\nOK (skipped=1)\n',0)['status'],'INCOMPLETE')
 def test_timeout(self): self.assertEqual(summarize('',124)['status'],'FAIL')
