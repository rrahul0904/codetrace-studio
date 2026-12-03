import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'public'))
from engine import run_trace
class InputRequestTests(unittest.TestCase):
 def test_first_missing_input(self):
  r=run_trace('a=input("First: ")\nb=input("Second: ")')
  self.assertEqual(r['inputRequest'],{'prompt':'First: ','index':0})
  self.assertIn('EOFError',r['error'])
 def test_second_missing_input(self):
  r=run_trace('a=input("First: ")\nb=input("Second: ")',[''])
  self.assertEqual(r['inputRequest'],{'prompt':'Second: ','index':1})
 def test_complete(self):
  r=run_trace('print(input()+input())',['a','b'])
  self.assertIsNone(r['inputRequest']);self.assertEqual(r['stdout'],'ab\n')
 def test_handled_eof(self):
  r=run_trace('try:\n    input()\nexcept EOFError:\n    print("handled")')
  self.assertIsNone(r['inputRequest']);self.assertEqual(r['stdout'],'handled\n')
