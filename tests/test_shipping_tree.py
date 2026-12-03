import pathlib, subprocess, unittest, hashlib, re
ROOT=pathlib.Path(__file__).resolve().parents[1]
class ShippingTree(unittest.TestCase):
 def test_no_research_artifacts(self):
  self.assertFalse((ROOT/'third_party').exists())
  self.assertFalse((ROOT/'public'/'examples'/'upstream').exists())
 def test_no_brand_leakage(self):
  # Compare normalized fingerprints rather than storing prohibited identifying terms.
  forbidden=set()
  # Fingerprints injected by private review policy at build time if configured.
  import os
  forbidden.update(x for x in os.environ.get('CT_FORBIDDEN_SHA256','').split(',') if x)
  if not forbidden: self.skipTest('Private forbidden-identifier fingerprints not configured')
  for p in subprocess.check_output(['git','ls-files'],cwd=ROOT,text=True).splitlines():
   f=ROOT/p
   if f.suffix.lower() not in {'.py','.js','.cjs','.json','.html','.md','.txt','.csv','.yml','.yaml','.svg','.css'}: continue
   words=re.findall(r'[a-z0-9]+', (p+' '+f.read_text(errors='ignore')).lower())
   for i in range(len(words)):
    for n in (1,2,3):
     h=hashlib.sha256(''.join(words[i:i+n]).encode()).hexdigest()
     self.assertNotIn(h,forbidden,p)
