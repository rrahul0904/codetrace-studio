import hashlib,json,pathlib,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
class LocalPackaging(unittest.TestCase):
 def test_worker_uses_only_local_runtime(self):
  s=(ROOT/"public/worker.js").read_text()
  self.assertIn("./vendor/pyodide/",s)
  self.assertNotIn("https://",s)
 def test_packaged_runtime_integrity(self):
  p=ROOT/"public/vendor/pyodide/runtime-manifest.json"
  if not p.exists():self.skipTest("Build assets not present; local pipeline builds first")
  m=json.loads(p.read_text());self.assertEqual(m["version"],"0.27.7")
  for name in ("pyodide.js","pyodide.asm.js","pyodide.asm.wasm","python_stdlib.zip","pyodide-lock.json"):
   data=(p.parent/name).read_bytes()
   self.assertEqual(m["files"][name]["bytes"],len(data))
   self.assertEqual(m["files"][name]["sha256"],hashlib.sha256(data).hexdigest())
