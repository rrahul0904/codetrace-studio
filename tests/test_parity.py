"""Original V01 audit cases, now regression tests. Trusted fixtures only."""
import pathlib, sys, unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'public'))
from engine import run_trace
cases={
'alias':('a=[1]\nb=a\nb.append(2)\nprint(a)','[1, 2]\n'),
'copy':('a=[1]\nb=a.copy()\nb.append(2)\nprint(a,b)','[1] [1, 2]\n'),
'recursion':('def f(n):\n    if n==0: return 1\n    return n*f(n-1)\nprint(f(4))','24\n'),
'classes':('class A:\n    def __init__(self,x): self.x=x\nprint(A(3).x)','3\n'),
'exception_handler':('try:\n    print(1/0)\nexcept ZeroDivisionError:\n    print("caught")','caught\n'),
'closure':('def outer():\n    x=0\n    def inc():\n        nonlocal x\n        x+=1\n        return x\n    return inc\nf=outer()\nprint(f(),f())','1 2\n'),
'generator':('def gen():\n    yield 3\nfor x in gen(): print(x)','3\n'),
'lambda':('print(sorted([3,1,2],key=lambda x: -x))','[3, 2, 1]\n'),
'comprehension':('print([x*x for x in range(3)])','[0, 1, 4]\n'),
'fstring':('x=3\nprint(f"x={x}")','x=3\n'),
'power':('print(2**5)','32\n'),
'keyword_args':('def f(x=1): return x\nprint(f(x=3))','3\n'),
'math_import':('import math\nprint(math.sqrt(9))','3.0\n'),
'default_args':('def f(x=2): return x\nprint(f())','2\n'),
'global':('x=1\ndef f():\n    global x\n    x=2\nf()\nprint(x)','2\n'),
'context_manager':('class C:\n    def __enter__(self): return 3\n    def __exit__(self,*args): pass\nwith C() as x: print(x)','3\n'),
'function_as_value':('def f(x): return x+1\ng=f\nprint(g(1))','2\n'),
'dict':('d={"a":1}\nd["a"]+=1\nprint(d)','{\'a\': 2}\n'),
'input_eof':('try:\n    input()\nexcept EOFError:\n    print("end")','end\n')}

class ParityTests(unittest.TestCase):
 def test_instance_identity(self):
  r=run_trace('class A:\n    def __init__(self,x): self.x=x\na=A(3)\nb=a\nb.x=7\nprint(a.x)')
  self.assertIsNone(r['error']); self.assertEqual(r['stdout'],'7\n')
  s=r['steps'][-1]; v=s['frames'][0]['vars']; self.assertEqual(v['a'],v['b'])
  o=s['heap'][v['a']['ref']]; self.assertEqual(o['type'],'instance'); self.assertIn(['x','7'],o['items'])
 def test_closure_cell(self):
  r=run_trace(cases['closure'][0]); self.assertIsNone(r['error'])
  s=r['steps'][-1]; o=s['heap'][s['frames'][0]['vars']['f']['ref']]
  self.assertEqual(o['type'],'function'); self.assertIn(['x','2'],o['items'])
 def test_generator_yield(self):
  r=run_trace(cases['generator'][0]); self.assertIsNone(r['error'])
  self.assertIn({'type':'integer','value':3},[s.get('yieldValue') for s in r['steps']])
 def test_inheritance(self):
  r=run_trace('class A:\n    def value(self): return 3\nclass B(A):\n    pass\nb=B()\nprint(b.value())')
  self.assertIsNone(r['error']); self.assertEqual(r['stdout'],'3\n')
 def test_math_from_import(self):
  r=run_trace('from math import sqrt as root\nprint(root(16))')
  self.assertIsNone(r['error']); self.assertEqual(r['stdout'],'4.0\n')
 def test_unsupported_imports(self):
  for src in ['import os','from math import __dict__','import js','import sys']:
   with self.subTest(src=src): self.assertIsNotNone(run_trace(src)['error'])
 def test_reject_introspection(self):
  for src in ['print((1).__class__)','def f(): pass\nprint(f.__globals__)','def g(): yield 1\nprint(g().gi_frame)','def f(): pass\nf.f_globals=3']:
   with self.subTest(src=src): self.assertIsNotNone(run_trace(src)['error'])
 def test_limit_cannot_be_caught_by_exception(self):
  r=run_trace('try:\n    while True: pass\nexcept Exception:\n    print("caught")',limit=12)
  self.assertIn('step limit',r['error']); self.assertNotIn('caught',r['stdout'])
 def test_bare_except_rejected(self):
  self.assertIn('Bare except',run_trace('try:\n    pass\nexcept:\n    pass')['error'])
def make_case(src,expected):
 def test(self):
  r=run_trace(src)
  self.assertIsNone(r['error']); self.assertEqual(r['stdout'],expected)
 return test
for name,(src,expected) in cases.items():
 setattr(ParityTests,'test_original_'+name,make_case(src,expected))
