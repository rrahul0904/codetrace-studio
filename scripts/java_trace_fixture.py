"""Execute checked-in, trusted Java curriculum fixtures through JDI.

This is a developer verification harness, not an untrusted-code sandbox.
No web endpoint, arbitrary file path, or external learner source is accepted.
"""
import argparse, json, pathlib, subprocess, tempfile
ROOT = pathlib.Path(__file__).resolve().parents[1]
TRUSTED = {"java-array", "java-method", "java-object", "java-static", "java-collections", "java-values", "java-input", "java-exception"}
INPUT_DEFAULTS={"java-input":"3\n7\n"}
def normalize_input(lesson_id, supplied=None):
    if supplied is not None and lesson_id not in INPUT_DEFAULTS:raise ValueError("Fixture does not accept input")
    data=INPUT_DEFAULTS.get(lesson_id,"") if supplied is None else supplied
    if not isinstance(data,str) or len(data.encode("utf-8"))>4096:raise ValueError("Input exceeds 4096 UTF-8 bytes")
    return data
def run_fixture(lesson_id, supplied=None):
    if lesson_id not in TRUSTED:
        raise ValueError("Only trusted checked-in Java fixtures are supported")
    data=normalize_input(lesson_id,supplied)
    lesson = next(x for x in json.loads((ROOT/"public/content/lessons.json").read_text())["lessons"] if x["id"] == lesson_id and x["language"] == "java")
    with tempfile.TemporaryDirectory(prefix="ct-jdi-") as tmp:
        work = pathlib.Path(tmp)
        program = work/"program"
        tracer = work/"tracer"
        program.mkdir()
        tracer.mkdir()
        (program/"Main.java").write_text(lesson["code"])
        subprocess.run(["javac","-g","-d",str(program),str(program/"Main.java"),str(ROOT/"native/java/TraceLauncher.java")],check=True,capture_output=True,timeout=20)
        subprocess.run(["javac","--add-modules","jdk.jdi","-d",str(tracer),str(ROOT/"native/java/TraceFixture.java")],check=True,capture_output=True,timeout=20)
        r = subprocess.run(["java","--add-modules","jdk.jdi","-cp",str(tracer),"TraceFixture",str(program)],check=True,capture_output=True,input=data.encode("utf-8"),timeout=25)
        receipt = json.loads(r.stdout.decode('utf-8'))
        if lesson_id in INPUT_DEFAULTS:receipt['stdin']={'text':data,'byteLength':len(data.encode('utf-8')),'semantics':'bytes read by System.in; Scanner may read ahead'}
        receipt["fixture"] = {"id":lesson_id,"title":lesson["title"],"source":lesson["code"],"kind":"trusted-curriculum"}
        return receipt
if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("lesson",choices=sorted(TRUSTED))
    p.add_argument("--input-file",type=pathlib.Path,help="UTF-8 data for input-enabled fixture only")
    args=p.parse_args()
    supplied=None
    if args.input_file:
        with args.input_file.open("rb") as f:raw=f.read(4097)
        if len(raw)>4096:p.error("Input byte limit")
        supplied=raw.decode("utf-8")
    print(json.dumps(run_fixture(args.lesson,supplied),ensure_ascii=False))
