"""Compile and debug only trusted checked-in C/C++ curriculum fixtures.
Not a sandbox or hosted learner-code endpoint.
"""
import argparse,json,os,pathlib,signal,subprocess,tempfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
TRUSTED={"c-pointer","c-array","c-struct","cpp-reference"}
def run_fixture(lesson_id):
 if lesson_id not in TRUSTED:raise ValueError("Only trusted checked-in native fixtures are supported")
 lesson=next(x for x in json.loads((ROOT/"public/content/lessons.json").read_text())["lessons"] if x["id"]==lesson_id)
 lang=lesson["language"]
 with tempfile.TemporaryDirectory(prefix="ct-native-") as tmp:
  work=pathlib.Path(tmp);src=work/("Main.c" if lang=="c" else "Main.cpp");src.write_text(lesson["code"])
  exe=work/"program";out=work/"trace.json";stdout=work/"stdout.txt"
  subprocess.run(["gcc" if lang=="c" else "g++","-std=c17" if lang=="c" else "-std=c++17","-g","-O0","-fno-pie","-no-pie",str(src),"-o",str(exe)],check=True,capture_output=True,timeout=20)
  env={**os.environ,"CT_NATIVE_SOURCE":str(src),"CT_NATIVE_OUTPUT":str(out),"CT_NATIVE_STDOUT":str(stdout),"CT_NATIVE_LANGUAGE":lang}
  proc=subprocess.Popen(["gdb","--batch","-nx","-nh","-iex","set auto-load off","-ex","set debuginfod enabled off","-x",str(ROOT/"native/cpp/trace_fixture.py"),"--args",str(exe)],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,start_new_session=True)
  try:log,err=proc.communicate(timeout=20)
  except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.communicate();raise
  if not out.exists():raise RuntimeError("No debugger receipt: "+(log+err)[-3000:])
  receipt=json.loads(out.read_text())
  receipt["fixture"]={"id":lesson_id,"title":lesson["title"],"source":lesson["code"],"kind":"trusted-curriculum"}
  return receipt
if __name__=="__main__":
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("lesson",choices=sorted(TRUSTED));print(json.dumps(run_fixture(p.parse_args().lesson)))
