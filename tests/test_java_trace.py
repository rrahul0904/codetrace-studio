import pathlib,sys,unittest,shutil,json,os
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from java_trace_fixture import run_fixture
@unittest.skipUnless(shutil.which("java") and shutil.which("javac"),"JDK missing")
class JavaTraceTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.traces={k:run_fixture(k) for k in ("java-array","java-method","java-object","java-static","java-collections","java-values","java-input","java-exception")}
  if os.getenv("CT_TRACE_ARTIFACT_DIR"):
   dest=pathlib.Path(os.environ["CT_TRACE_ARTIFACT_DIR"]);dest.mkdir(parents=True,exist_ok=True)
   for k,r in cls.traces.items():(dest/(k+".json")).write_text(json.dumps(r,ensure_ascii=False))
 def test_real_output_and_trace(self):
  for k,expected in (("java-array","9\n"),("java-method","24\n"),("java-object","3\n"),("java-static","1\n3\n2\n"),("java-collections","2\n3\n5\n1\n"),("java-values","9\ntrue\ntrue\n"),("java-input","Enter two quantities:\n10\n"),("java-exception","Recovered\n6\n")):
   r=self.traces[k];self.assertIsNone(r["error"],r);self.assertEqual(r["exitCode"],0);self.assertEqual(r["stdout"],expected);self.assertGreater(len(r["steps"]),2)
   self.assertTrue(all(s["language"]=="java" and s["stdoutComplete"] is True for s in r["steps"]))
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

 def test_output_prefix_at_each_event(self):
  r=self.traces["java-static"];outputs=[s["stdout"] for s in r["steps"]]
  self.assertEqual(outputs[0],"");self.assertEqual(outputs[-1],r["stdout"])
  self.assertIn("1\n",outputs);self.assertIn("1\n3\n",outputs)
  self.assertTrue(all(b.startswith(a) for a,b in zip(outputs,outputs[1:])))
 def test_static_fields_and_inherited_class_identity(self):
  r=self.traces["java-static"]
  observed={v for s in r["steps"] for o in s["heap"].values() if o["type"]=="class" and o["name"]=="Main$Shipment" for k,v in o["items"] if k=="created"}
  self.assertTrue({"0","1","2"}<=observed,observed)
  self.assertTrue(any(o.get("baseRefs") for s in r["steps"] for o in s["heap"].values() if o["type"]=="class" and o["name"]=="Main$Urgent"))
  self.assertTrue(any(e["label"]=="base 0" for s in r["steps"] for e in s["references"]))

 def test_java_collection_state(self):
  r=self.traces["java-collections"]
  def literal(s,v):
   if isinstance(v,dict):
    o=s["heap"][v["ref"]]
    return o["items"][0][1] if o["type"] in ("boxed","string") else v
   return v
  def contents(s,o):
   return tuple(tuple(literal(s,x) for x in v) if isinstance(v,list) else literal(s,v) for v in o["items"])
  states={}
  for s in r["steps"]:
   for o in s["heap"].values():
    if o["type"] in ("list","map","set") and not o.get("truncated"):
     states.setdefault(o["name"],set()).add(contents(s,o))
  self.assertIn(("12","15","18"),states["java.util.ArrayList"])
  self.assertIn(("15","18"),states["java.util.ArrayList"])
  self.assertIn(("12","15","18"),states["java.util.LinkedList"])
  self.assertIn((('"east"',"5"),('"west"',"4")),states["java.util.LinkedHashMap"])
  self.assertIn(('"east"',),states["java.util.LinkedHashSet"])
 def test_boxed_string_and_grid_identity(self):
  s=self.traces["java-values"]["steps"][-1];v=s["frames"][0]["vars"]
  self.assertEqual(v["number"],"12")
  self.assertEqual(v["boxed"],v["alias"]);self.assertEqual(v["label"],v["same"])
  self.assertEqual(s["heap"][v["boxed"]["ref"]]["type"],"boxed")
  self.assertEqual(s["heap"][v["label"]["ref"]]["type"],"string")
  grid=s["heap"][v["grid"]["ref"]]["items"]
  self.assertEqual(grid[0],grid[1])
  self.assertEqual(s["heap"][grid[0]["ref"]]["items"],["9","5"])
  self.assertEqual(s["heap"][grid[2]["ref"]]["items"],["7"])

 def test_scanner_input_and_actual_exception(self):
  r=self.traces["java-input"];self.assertEqual(r["stdin"]["byteLength"],4)
  self.assertEqual(r["steps"][0]["stdinBytesRead"],0)
  self.assertEqual(r["steps"][-1]["stdinBytesRead"],4)
  self.assertTrue(all(a["stdinBytesRead"]<=b["stdinBytesRead"] for a,b in zip(r["steps"],r["steps"][1:])))
  events=[s["exception"] for s in self.traces["java-exception"]["steps"] if "exception" in s]
  self.assertTrue(any(e["type"]=="java.lang.ArithmeticException" and e["caught"] and "zero" in e["message"] for e in events),events)
 def test_different_input_changes_real_result(self):
  r=run_fixture("java-input","12\n8\n");self.assertIsNone(r["error"],r);self.assertEqual(r["stdout"],"Enter two quantities:\n20\n")
  bad=run_fixture("java-input","12\nwrong\n");self.assertIsNone(bad["error"],bad);self.assertEqual(bad["stdout"],"Enter two quantities:\nSecond quantity must be an integer.\n")
  with self.assertRaises(ValueError):run_fixture("java-array","1")
  with self.assertRaises(ValueError):run_fixture("java-input","a"*4097)
