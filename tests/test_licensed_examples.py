import json, pathlib, sys, unittest, hashlib
root=pathlib.Path(__file__).resolve().parents[1]/'public'
sys.path.insert(0,str(root))
from engine import run_trace
class LicensedExamples(unittest.TestCase):
 def test_upstream_blob_integrity(self):
  m=json.loads((root/'examples/upstream/manifest.json').read_text())
  self.assertGreaterEqual(len(m['examples']),10)
  for item in m['examples']:
   data=(root/item['file'].lstrip('/')).read_bytes()
   self.assertEqual(hashlib.sha1(('blob '+str(len(data))+'\0').encode()+data).hexdigest(),item['upstreamBlob'],item['source'])
 def test_licensed_python_examples_execute(self):
  m=json.loads((root/'examples/upstream/manifest.json').read_text())
  items=[x for x in m['examples'] if x['language']=='python']
  self.assertEqual(len(items),6)
  for item in items:
   with self.subTest(name=item['title']):
    r=run_trace(item['code']);self.assertIsNone(r['error']);self.assertEqual(r['stdout'],item['expectedStdout'])
