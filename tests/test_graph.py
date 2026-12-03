import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'public'))
from engine import run_trace
class GraphTests(unittest.TestCase):
 def trace(self,src):
  r=run_trace(src);self.assertIsNone(r['error']);return r['steps']
 def test_alias_and_cycle_edges(self):
  s=self.trace('a=[]\nb=a\na.append(a)')[-1]
  o=s['frames'][0]['vars']['a']['ref']; f=s['frames'][0]['id']
  self.assertIn({'source':f,'target':o,'kind':'reference','label':'a'},s['references'])
  self.assertIn({'source':f,'target':o,'kind':'reference','label':'b'},s['references'])
  self.assertTrue(any(e['source']==o==e['target'] for e in s['references']))
 def test_nested_edges(self):
  s=self.trace('a=[1]\nb=[a]')[-1]
  v=s['frames'][0]['vars'];self.assertTrue(any(e['source']==v['b']['ref'] and e['target']==v['a']['ref'] for e in s['references']))
 def test_caller_chain(self):
  ss=self.trace('def f(n):\n    if n: return f(n-1)\n    return 0\nf(3)')
  s=max(ss,key=lambda x:len(x['frames']))
  self.assertEqual(s['frames'][0]['scopeKind'],'global')
  self.assertEqual([f['callerId'] for f in s['frames']],[None]+[f['id'] for f in s['frames'][:-1]])
 def test_shared_closure_cell(self):
  ss=self.trace('def outer():\n    x=0\n    def inc():\n        nonlocal x\n        x+=1\n    def read(): return x\n    return inc,read\na,b=outer()\na()\nprint(b())')
  s=ss[-1];v=s['frames'][0]['vars'];a=s['heap'][v['a']['ref']];b=s['heap'][v['b']['ref']]
  self.assertEqual(a['closureCells'][0]['id'],b['closureCells'][0]['id'])
  cid=a['closureCells'][0]['id'];self.assertEqual(s['cells'][cid]['value'],'1')
  self.assertTrue(any(e['kind']=='closure' and e['target']==cid for e in s['references']))
  self.assertTrue(any(f['freeVariables']==['x'] for t in ss for f in t['frames']))
 def test_visibility_and_mutations(self):
  ss=self.trace('a=[1]\na.append(2)\nx=1\nx=2\ndel a')
  self.assertTrue(any(t['changes']['objectsChanged'] for t in ss))
  self.assertTrue(any(c['name']=='x' and c['kind']=='changed' for t in ss for c in t['changes']['variables']))
  self.assertTrue(any(t['changes']['objectsDisappeared'] for t in ss))
 def test_all_edge_endpoints_exist(self):
  ss=self.trace('class A:\n    def __init__(self,x): self.x=x\na=A([1])\nb=a\nprint(b.x)')
  for s in ss:
   ids=set(s['heap'])|set(s['cells'])|{f['id'] for f in s['frames']}
   for e in s['references']: self.assertIn(e['source'],ids);self.assertIn(e['target'],ids)
 def test_truncation_marks_incomplete(self):
  ss=self.trace('a=list(range(100))');self.assertFalse(ss[-1]['visibilityComplete'])
 def test_return_reference(self):
  ss=self.trace('def f(): return [1]\na=f()')
  self.assertTrue(any(e['label']=='returnValue' for t in ss for e in t['references']))
