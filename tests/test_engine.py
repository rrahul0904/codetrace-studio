import sys,unittest,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'public'))
from engine import run_trace
class EngineTests(unittest.TestCase):
 def test_alias(self):
  r=run_trace('a=[1]\nb=a\nb.append(2)\nprint(a)');self.assertIsNone(r['error']);self.assertEqual(r['stdout'],'[1, 2]\n');s=r['steps'][-1];v=s['frames'][0]['vars'];self.assertEqual(v['a'],v['b']);self.assertEqual(s['heap'][v['a']['ref']]['items'],['1','2'])
 def test_history(self):
  r=run_trace('x=[1]\nx.append(2)');self.assertEqual(r['steps'][2]['heap']['o1']['items'],['1']);self.assertEqual(r['steps'][-1]['heap']['o1']['items'],['1','2'])
 def test_recursion(self):
  r=run_trace('def f(n):\n    if n==0:\n        return 0\n    return n+f(n-1)\nprint(f(4))');self.assertIsNone(r['error']);self.assertEqual(r['stdout'],'10\n');self.assertGreater(max(len(s['frames']) for s in r['steps']),4)
 def test_loop(self): self.assertEqual(run_trace('s=0\nfor i in range(4):\n    s+=i\nprint(s)')['stdout'],'6\n')
 def test_input(self): self.assertEqual(run_trace('print(input())',['Ada'])['stdout'],'Ada\n')
 def test_error(self): self.assertIn('ZeroDivisionError',run_trace('print(1/0)')['error'])
 def test_import_rejected(self): self.assertIn('Unsupported',run_trace('import os')['error'])
 def test_private_rejected(self): self.assertIsNotNone(run_trace('print((1).__class__)')['error'])
 def test_budget(self): self.assertIn('step limit',run_trace('while True:\n    pass',limit=20)['error'])
 def test_output_limit(self): self.assertIn("Output limit",run_trace("print('a' * 11000)")["error"])
 def test_cycle(self):
  r=run_trace('a=[]\na.append(a)');self.assertIsNone(r['error']);self.assertEqual(r['steps'][-1]['heap']['o1']['items'],[{'ref':'o1'}])
if __name__=='__main__':unittest.main()
