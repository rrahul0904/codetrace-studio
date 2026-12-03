import pathlib,sys,unittest,shutil,json,os
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from java_trace_fixture import run_fixture
@unittest.skipUnless(shutil.which("java") and shutil.which("javac"),"JDK missing")
class JavaTraceTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.traces={k:run_fixture(k) for k in ("java-array","java-method","java-object")}
  if os.getenv("CT_TRACE_ARTIFACT_DIR"):
   dest=pathlib.Path(os.environ["CT_TRACE_ARTIFACT_DIR"]);dest.mkdir(parents=True,exist_ok=True)
   for k,r in cls.traces.items():(dest/(k+".json")).write_text(json.dumps(r,ensure_ascii=False))
 def test_real_output_and_trace(self):
  for k,expected in (("java-array","9\n"),("java-method","24\n"),("java-object","3\n")):
   r=self.traces[k];self.assertIsNone(r["error"],r);self.assertEqual(r["exitCode"],0);self.assertEqual(r["stdout"],expected);self.assertGreater(len(r["steps"]),2)
   self.assertTrue(all(s["language"]=="java" and s["stdoutComplete"] is False for s in r["steps"]))
 def test_array_alias(self):
  found=False
  for s in self.traces["java-array"]["steps"]:
   for f in s["frames"]:
    a=f["vars"].get("scores");b=f["vars"].get("view")
    if isinstance(a,dict) and a==b:
     self.assertIn(a["ref"],s["heap"]);found=True
  self.assertTrue(found,"No observed alias")
 def test_call_frames(self):
  self.assertTrue(any(len(s["frames"])>=2 for s in self.traces["java-method"]["steps"]))
  self.assertTrue(any(s["event"]=="return" for s in self.traces["java-method"]["steps"]))
 def test_instance_mutation_and_receiver(self):
  self.assertTrue(any("this" in f["vars"] for s in self.traces["java-object"]["steps"] for f in s["frames"]))
  values={v for s in self.traces["java-object"]["steps"] for o in s["heap"].values() if o["type"]=="instance" for k,v in o["items"] if k.endswith(".brightness") and isinstance(v,str)}
  self.assertTrue({"2","3"}<=values,values)
 def test_resolvable_edges(self):
  for r in self.traces.values():
   for s in r["steps"]:
    ids={f["id"] for f in s["frames"]}|set(s["heap"])
    for e in s["references"]:
     self.assertIn(e["source"],ids);self.assertIn(e["target"],ids)
 def test_reject_unknown(self):
  with self.assertRaises(ValueError):run_fixture("untrusted")
