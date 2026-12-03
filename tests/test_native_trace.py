import pathlib,sys,unittest,shutil,json,os
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from native_trace_fixture import run_fixture
@unittest.skipUnless(all(shutil.which(x) for x in ("gcc","g++","gdb")),"Native debugger toolchain missing")
class NativeTraceTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.traces={k:run_fixture(k) for k in ("c-pointer","c-array","c-struct","cpp-reference")}
  if os.getenv("CT_TRACE_ARTIFACT_DIR"):
   dest=pathlib.Path(os.environ["CT_TRACE_ARTIFACT_DIR"]);dest.mkdir(parents=True,exist_ok=True)
   for k,r in cls.traces.items():(dest/(k+".json")).write_text(json.dumps(r,ensure_ascii=False))
 def test_real_execution(self):
  for k,expected in (("c-pointer","9\n"),("c-array","18\n"),("c-struct","15\n"),("cpp-reference","15\n")):
   r=self.traces[k];self.assertIsNone(r["error"],r);self.assertEqual(r["stdout"],expected);self.assertEqual(r["exitCode"],0);self.assertGreater(len(r["steps"]),2)
 def test_observed_pointer_addresses(self):
  r=self.traces["c-pointer"];self.assertTrue(any(e["sourcePath"]=="p" and e["targetPath"]=="stock" for s in r["steps"] for e in s["addressRelations"]))
  self.assertTrue(any(v.get("bytesHex") for s in r["steps"] for f in s["frames"] for v in f["vars"].values()))
 def test_array_storage_and_pointer(self):
  r=self.traces["c-array"];self.assertTrue(any(e["sourcePath"]=="p" and e["targetPath"]=="a[0]" for s in r["steps"] for e in s["addressRelations"]))
  self.assertTrue(any(v.get("kind")=="array" and v["length"]==3 for s in r["steps"] for f in s["frames"] for v in f["vars"].values()))
 def test_struct_fields(self):
  self.assertTrue(any(field["name"]=="count" and field.get("value")=="5" for s in self.traces["c-struct"]["steps"] for f in s["frames"] for v in f["vars"].values() for field in v.get("fields",[])))
 def test_cpp_reference(self):
  r=self.traces["cpp-reference"];self.assertTrue(any(len(s["frames"])>=2 for s in r["steps"]))
  self.assertTrue(any(e["sourcePath"]=="total" and e["targetPath"]=="price" for s in r["steps"] for e in s["addressRelations"]),[(s["line"],s["frames"],s["addressRelations"]) for s in r["steps"] if len(s["frames"])>=2])
 def test_no_false_validity_claim(self):
  for r in self.traces.values():
   for s in r["steps"]:
    self.assertFalse(s["initializationKnown"])
    self.assertTrue(all(e["validity"]=="unknown" for e in s["addressRelations"]))
 def test_reject_unknown(self):
  with self.assertRaises(ValueError):run_fixture("untrusted")
