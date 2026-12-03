import json, pathlib, sys, unittest, hashlib
project=pathlib.Path(__file__).resolve().parents[1]
root=project/'public'
archive=project/'third_party/python-tutor/example-archive'
sys.path.insert(0,str(root))
from engine import run_trace
class LicensedExamples(unittest.TestCase):
 def test_upstream_blob_integrity(self):
  m=json.loads((archive/'manifest.json').read_text())
  self.assertEqual(len(m['examples']),20)
  for item in m['examples']:
   data=(archive/item['file'].removeprefix('/examples/upstream/')).read_bytes()
   self.assertEqual(hashlib.sha1(('blob '+str(len(data))+'\0').encode()+data).hexdigest(),item['upstreamBlob'],item['source'])
 def test_licensed_python_examples_execute(self):
  m=json.loads((archive/'manifest.json').read_text())
  items=[x for x in m['examples'] if x['language']=='python']
  self.assertEqual(len(items),14)
  for item in items:
   with self.subTest(name=item['title']):
    r=run_trace(item['code']);self.assertIsNone(r['error']);self.assertEqual(r['stdout'],item['expectedStdout'])
