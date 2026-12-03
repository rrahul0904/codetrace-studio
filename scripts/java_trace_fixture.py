"""Execute checked-in, trusted Java curriculum fixtures through JDI.

This is a developer verification harness, not an untrusted-code sandbox.
No web endpoint, arbitrary file path, or external learner source is accepted.
"""
import argparse, json, pathlib, subprocess, tempfile
ROOT = pathlib.Path(__file__).resolve().parents[1]
TRUSTED = {"java-array", "java-method", "java-object", "java-static", "java-collections", "java-values"}
def run_fixture(lesson_id):
    if lesson_id not in TRUSTED:
        raise ValueError("Only trusted checked-in Java fixtures are supported")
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
        r = subprocess.run(["java","--add-modules","jdk.jdi","-cp",str(tracer),"TraceFixture",str(program)],check=True,capture_output=True,text=True,timeout=25)
        receipt = json.loads(r.stdout)
        receipt["fixture"] = {"id":lesson_id,"title":lesson["title"],"source":lesson["code"],"kind":"trusted-curriculum"}
        return receipt
if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("lesson",choices=sorted(TRUSTED))
    args=p.parse_args()
    print(json.dumps(run_fixture(args.lesson),ensure_ascii=False))
