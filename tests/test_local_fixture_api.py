import http.client,json,pathlib,sys,threading,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from serve_local import create_server,capabilities,LOCK
class LocalFixtureAPI(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.server=create_server(0);cls.port=cls.server.server_port
  threading.Thread(target=cls.server.serve_forever,daemon=True).start()
 @classmethod
 def tearDownClass(cls):
  cls.server.shutdown();cls.server.server_close()
 def request(self,method,path,body=None,headers=None):
  conn=http.client.HTTPConnection("127.0.0.1",self.port,timeout=80)
  try:
   conn.request(method,path,body=body,headers=headers or {})
   r=conn.getresponse();return r.status,json.loads(r.read())
  finally:conn.close()
 def headers(self):
  return {"Content-Type":"application/json","Origin":f"http://127.0.0.1:{self.port}","X-CodeTrace-Local":"1"}
 def test_catalog_and_host_restriction(self):
  status,body=self.request("GET","/api/local-fixtures")
  self.assertEqual(status,200);self.assertEqual(body["mode"],"trusted-local-fixtures")
  self.assertEqual(body["fixtures"],capabilities())
  self.assertEqual(self.request("GET","/api/local-fixtures",headers={"Host":"attacker.invalid"})[0],403)
 def test_cross_origin_and_arbitrary_source_rejected(self):
  self.assertEqual(self.request("POST","/api/local-fixtures/run",json.dumps({"id":"java-array"}),{"Content-Type":"application/json"})[0],403)
  self.assertEqual(self.request("POST","/api/local-fixtures/run",json.dumps({"id":"java-array","code":"arbitrary source"}),self.headers())[0],400)
  self.assertEqual(self.request("POST","/api/local-fixtures/run",json.dumps({"id":"../../unknown"}),self.headers())[0],404)
  self.assertEqual(self.request("POST","/api/local-fixtures/run",json.dumps({"id":"x"*300}),self.headers())[0],413)
 def test_single_execution_and_real_java_response(self):
  if "java-array" not in {x["id"] for x in capabilities()}:self.skipTest("Local JDK missing")
  LOCK.acquire()
  try:self.assertEqual(self.request("POST","/api/local-fixtures/run",json.dumps({"id":"java-array"}),self.headers())[0],429)
  finally:LOCK.release()
  status,body=self.request("POST","/api/local-fixtures/run",json.dumps({"id":"java-array"}),self.headers())
  self.assertEqual(status,200,body);self.assertEqual(body["fixture"]["id"],"java-array")
  self.assertEqual(body["stdout"],"9\n");self.assertGreater(len(body["steps"]),2)

 def test_input_contract(self):
  if "java-input" not in {x["id"] for x in capabilities()}:self.skipTest("JDK missing")
  status,body=self.request("POST","/api/local-fixtures/run",json.dumps({"id":"java-input","stdin":"9\n11\n"}),self.headers())
  self.assertEqual(status,200,body);self.assertEqual(body["stdout"],"Enter two quantities:\n20\n")
  self.assertEqual(self.request("POST","/api/local-fixtures/run",json.dumps({"id":"java-array","stdin":"1"}),self.headers())[0],400)
  self.assertEqual(self.request("POST","/api/local-fixtures/run",json.dumps({"id":"java-input","stdin":"x"*4097}),self.headers())[0],413)
