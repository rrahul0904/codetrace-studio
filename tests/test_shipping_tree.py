import pathlib, subprocess, unittest, hashlib, re
ROOT=pathlib.Path(__file__).resolve().parents[1]
class ShippingTree(unittest.TestCase):
 def test_no_research_artifacts(self):
  self.assertFalse((ROOT/'third_party').exists())
  self.assertFalse((ROOT/'public'/'examples'/'upstream').exists())
 def test_no_brand_leakage(self):
  # Compare normalized fingerprints rather than storing prohibited identifying terms.
  forbidden={'a41d5e09048bd21b5e8c633db40388698d4119f6244f07e004eda292ba2fa0ea','e6cbef343ee8accb00f9c2af554cd4223eee9e9ad37cf065f54b463f69e3b664','38241d3e592a8898212bad88f046ceafa6eebb492ad21fa76851510ed2de7055','e9a76ac2820dd5dc2566bf39fd7fe78056cf579854769480d8abec76fbcf4aea'}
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
