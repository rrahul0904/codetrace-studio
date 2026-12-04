"""Loopback-only development server for trusted, checked-in curriculum fixtures.

Not a sandbox, public API, or arbitrary learner-code execution service.
Never expose this server through a tunnel, reverse proxy or external interface.
"""
import argparse, functools, json, pathlib, shutil, threading, sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from java_trace_fixture import TRUSTED as JAVA_IDS, INPUT_DEFAULTS, normalize_input, run_fixture as java_trace
from native_trace_fixture import TRUSTED as NATIVE_IDS, run_fixture as native_trace

ROOT=pathlib.Path(__file__).resolve().parents[1]
PUBLIC=ROOT/"public"
MAX_RESPONSE=5_000_000
MAX_REQUEST=8192
LOCK=threading.Lock()

def capabilities():
    available=set()
    if shutil.which("java") and shutil.which("javac"):
        available.update(JAVA_IDS)
    if sys.platform.startswith("linux") and shutil.which("gdb"):
        if shutil.which("gcc"):
            available.update(i for i in NATIVE_IDS if i.startswith("c-"))
        if shutil.which("g++"):
            available.update(i for i in NATIVE_IDS if i.startswith("cpp-"))
    catalog=json.loads((PUBLIC/"content/lessons.json").read_text())["lessons"]
    return [{"id":l["id"],"title":l["title"],"language":l["language"],"acceptsInput":l["id"] in INPUT_DEFAULTS,**({"defaultInput":INPUT_DEFAULTS[l["id"]]} if l["id"] in INPUT_DEFAULTS else {})} for l in catalog if l["id"] in available]

class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,directory=str(PUBLIC),**kwargs)
    def allowed_host(self):
        port=self.server.server_port
        return self.headers.get("Host") in {f"127.0.0.1:{port}",f"localhost:{port}"}
    def local_origin(self):
        return self.allowed_host() and self.headers.get("Origin")=="http://"+self.headers.get("Host","")
    def reply(self,status,body):
        data=json.dumps(body,ensure_ascii=False,allow_nan=False).encode("utf-8")
        if len(data)>MAX_RESPONSE:
            status=413;data=b'{"error":"Trace exceeds response limit"}'
        self.send_response(status)
        self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.end_headers()
        try:self.wfile.write(data)
        except (BrokenPipeError,ConnectionResetError):pass
    def do_GET(self):
        if not self.allowed_host():return self.reply(403,{"error":"Loopback Host required"})
        path=urlsplit(self.path).path
        if path=="/api/health":
            runtime=(PUBLIC/"vendor/pyodide/runtime-manifest.json").is_file()
            parser=(PUBLIC/"vendor/acorn.js").is_file()
            return self.reply(200 if runtime and parser else 503,{"status":"ready" if runtime and parser else "build-required","mode":"trusted-local-fixtures","pythonRuntimePackaged":runtime,"javascriptParserPackaged":parser,"nativeFixtureCount":len(capabilities())})
        if path=="/api/local-fixtures":
            return self.reply(200,{"mode":"trusted-local-fixtures","fixtures":capabilities()})
        if path.startswith("/api/"):return self.reply(404,{"error":"Unknown route"})
        # Never serve a symlink pointing outside the public directory.
        if not pathlib.Path(self.translate_path(path)).resolve().is_relative_to(PUBLIC.resolve()):
            return self.reply(403,{"error":"Path unavailable"})
        super().do_GET()
    def do_HEAD(self):
        if not self.allowed_host():
            self.send_error(403);return
        if not pathlib.Path(self.translate_path(urlsplit(self.path).path)).resolve().is_relative_to(PUBLIC.resolve()):
            self.send_error(403);return
        super().do_HEAD()
    def do_POST(self):
        if self.path!="/api/local-fixtures/run":return self.reply(404,{"error":"Unknown route"})
        if not self.local_origin() or self.headers.get("X-CodeTrace-Local")!="1":
            return self.reply(403,{"error":"Same-origin local request required"})
        if self.headers.get("Transfer-Encoding") or self.headers.get("Content-Type")!="application/json":
            return self.reply(415,{"error":"Expected bounded JSON request"})
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=MAX_REQUEST:return self.reply(413,{"error":"Request size invalid"})
            self.connection.settimeout(5)
            data=json.loads(self.rfile.read(n))
        except (ValueError,OSError):
            return self.reply(400,{"error":"Invalid request"})
        if not isinstance(data,dict) or set(data) not in ({"id"},{"id","stdin"}) or not isinstance(data.get("id"),str):
            return self.reply(400,{"error":"Only a trusted fixture ID is accepted"})
        lesson_id=data["id"]
        if len(lesson_id)>100:return self.reply(413,{"error":"Fixture ID too long"})
        supplied=data.get("stdin")
        if "stdin" in data:
            if not isinstance(supplied,str) or lesson_id not in INPUT_DEFAULTS:return self.reply(400,{"error":"Input accepted only for designated trusted lessons"})
            try:normalize_input(lesson_id,supplied)
            except (ValueError,UnicodeError):return self.reply(413,{"error":"Input exceeds allowed byte length"})
        if lesson_id not in JAVA_IDS|NATIVE_IDS:return self.reply(404,{"error":"Unknown trusted fixture"})
        if lesson_id not in {x["id"] for x in capabilities()}:
            return self.reply(503,{"error":"Required local compiler/debugger toolchain unavailable"})
        if not LOCK.acquire(blocking=False):return self.reply(429,{"error":"Another fixture is running"})
        try:
            result=java_trace(lesson_id,supplied) if lesson_id in JAVA_IDS else native_trace(lesson_id)
            if result.get("error") or result.get("exitCode")!=0:
                return self.reply(422,{"error":"Fixture debugger did not complete successfully"})
            return self.reply(200,result)
        except Exception as exc:
            print("Local fixture failed:",type(exc).__name__,file=sys.stderr)
            return self.reply(500,{"error":"Local fixture execution failed; inspect the server terminal"})
        finally:LOCK.release()
    def do_OPTIONS(self):
        return self.reply(405,{"error":"Cross-origin requests unsupported"})

def create_server(port=4173):
    return ThreadingHTTPServer(("127.0.0.1",port),Handler)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port",type=int,default=4173)
    args=parser.parse_args()
    with create_server(args.port) as server:
        print(f"Trusted local fixtures: http://127.0.0.1:{server.server_port}/",flush=True)
        server.serve_forever()
