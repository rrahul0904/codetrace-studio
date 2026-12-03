import sys, unittest, pathlib, json
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'public'))
from engine import run_trace

class ProtocolTests(unittest.TestCase):
 def test_frame_identity_and_returns(self):
  r=run_trace('def f(n):\n    if n==0:\n        return 1\n    return n*f(n-1)\nprint(f(3))')
  self.assertIsNone(r['error'])
  self.assertEqual(r['schemaVersion'],'1.0')
  self.assertEqual(r['stdout'],'6\n')
  s=max(r['steps'],key=lambda s:len(s['frames']))
  self.assertEqual(len({f['id'] for f in s['frames']}),len(s['frames']))
  self.assertIn({'type':'integer','value':6},[s.get('returnValue') for s in r['steps']])
  self.assertEqual([s['step'] for s in r['steps']],list(range(1,len(r['steps'])+1)))
  self.assertEqual(len({s['frames'][0]['id'] for s in r['steps']}),1)
 def test_exception_details(self):
  r=run_trace('print(1/0)')
  self.assertTrue(any(s.get('exception',{}).get('type')=='ZeroDivisionError' for s in r['steps']))
 def test_typed_values_and_aliasing(self):
  s=run_trace('a=[1]\nb=a\nx=42\ny=True\nz=None')['steps'][-1]
  v=s['frames'][0]['typedVars']
  self.assertEqual(v['x'],{'type':'integer','value':42})
  self.assertEqual(v['y'],{'type':'boolean','value':True})
  self.assertEqual(v['z'],{'type':'null','value':None})
  self.assertEqual(v['a']['ref'],v['b']['ref'])
 def test_input_cursor_and_eof(self):
  r=run_trace('a=input()\nb=input()',['Ada'])
  self.assertEqual(r['stdinCursor'],1)
  self.assertIn('EOFError',r['error'])
 def test_explicit_truncation(self):
  r=run_trace('x=list(range(100))')
  self.assertTrue(r['steps'][-1]['truncated'])
  self.assertTrue(r['steps'][-1]['heap']['o1']['truncated'])
 def test_strict_json(self):
  r=run_trace('x=float("inf")\ny=999999999999999999999')
  json.dumps(r,allow_nan=False)
 def test_replay_snapshots_are_independent(self):
  r=run_trace('a=[1]\na.append(2)')
  self.assertEqual(r['steps'][2]['heap']['o1']['items'],['1'])
  self.assertEqual(r['steps'][-1]['heap']['o1']['items'],['1','2'])
