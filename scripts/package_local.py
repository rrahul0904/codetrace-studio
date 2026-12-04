"""Package verified static runtime and trusted local service without secrets or dependencies."""
import hashlib,json,pathlib,subprocess,zipfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
def package(dest):
    dest=pathlib.Path(dest).resolve()
    if not dest.is_relative_to(ROOT/"artifacts"):raise ValueError("Package must stay under artifacts/")
    required=ROOT/"public/vendor/pyodide/runtime-manifest.json"
    if not required.is_file():raise RuntimeError("Build first")
    sha=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    names=["README.md","scripts/serve_local.py","scripts/java_trace_fixture.py","scripts/native_trace_fixture.py"]
    paths=[ROOT/n for n in names]
    for folder in ("public","native"):
        paths.extend(p for p in (ROOT/folder).rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix!=".pyc")
    dest.parent.mkdir(parents=True,exist_ok=True)
    manifest={"revision":sha,"kind":"portable-local-runtime","files":{}}
    with zipfile.ZipFile(dest,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(paths):
            if p.is_symlink() or not p.resolve().is_relative_to(ROOT):raise ValueError("Unexpected symlink")
            name=p.relative_to(ROOT).as_posix()
            if any(part.startswith(".") for part in p.relative_to(ROOT).parts):raise ValueError("Hidden file in package")
            data=p.read_bytes()
            manifest["files"][name]={"size":len(data),"sha256":hashlib.sha256(data).hexdigest()}
            z.writestr("codetrace-studio/"+name,data)
        z.writestr("codetrace-studio/BUNDLE_MANIFEST.json",json.dumps(manifest,indent=2)+"\n")
        z.writestr("codetrace-studio/START_HERE.txt","Extract the entire folder, open a terminal there, run: python3 scripts/serve_local.py --port 4173\nOpen http://127.0.0.1:4173/. Stop with Ctrl+C.\nPython and JS assets are included. JDK 21+ required for Java trusted fixtures, Linux GCC/GDB for C/C++. No arbitrary native execution; no independent acceptance.\n")
    with zipfile.ZipFile(dest) as z:
        if z.testzip() is not None:raise RuntimeError("Zip integrity error")
        for name,info in manifest["files"].items():
            if hashlib.sha256(z.read("codetrace-studio/"+name)).hexdigest()!=info["sha256"]:raise RuntimeError("Bundle integrity error "+name)
    print("Portable bundle:",dest,"bytes",dest.stat().st_size,"revision",sha)
if __name__=="__main__":
 import sys
 package(sys.argv[1] if len(sys.argv)>1 else ROOT/"artifacts/local-verification/codetrace-local.zip")
