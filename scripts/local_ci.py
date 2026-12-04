"""Evidence-producing local verification. No Docker or deployment.
Full profile requires Linux native debugger support. Core is explicitly partial.
"""
import argparse, datetime, importlib.util, json, os, pathlib, platform, shutil, subprocess, sys, time
ROOT=pathlib.Path(__file__).resolve().parents[1]
def version(cmd):
    try:
        output=subprocess.run(cmd,cwd=ROOT,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=8,check=True).stdout.strip()
        return output.splitlines()[0] if output else ""
    except (OSError,subprocess.SubprocessError):return None
def preflight():
    info={n:version(cmd) for n,cmd in {"git":["git","--version"],"node":["node","--version"],"npm":["npm","--version"],"java":["java","-version"],"javac":["javac","-version"],"gcc":["gcc","--version"],"g++":["g++","--version"],"gdb":["gdb","--version"]}.items()}
    info["python"]=sys.version.split()[0];info["platform"]=platform.platform();info["machine"]=platform.machine()
    info["playwright"]=importlib.util.find_spec("playwright") is not None
    info["chromium"]=False
    if info["playwright"]:
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as p:info["chromium"]=pathlib.Path(os.environ.get("CT_CHROMIUM",p.chromium.executable_path)).is_file()
        except Exception:pass
    return info
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--profile",choices=("full","core"),default="full")
    p.add_argument("--evidence-dir",default="artifacts/local-verification")
    p.add_argument("--preflight-only",action="store_true")
    a=p.parse_args()
    dest=(ROOT/a.evidence_dir).resolve()
    if not dest.is_relative_to(ROOT/"artifacts"):p.error("Evidence directory must be within artifacts/")
    dest.mkdir(parents=True,exist_ok=True)
    env={**os.environ,"CT_TRACE_ARTIFACT_DIR":str(dest/"native-traces"),"CT_LOCAL_ONLY":"1","PYTHONUNBUFFERED":"1"}
    info=preflight()
    sha=version(["git","rev-parse","HEAD"]);dirty=version(["git","status","--porcelain"])
    receipt={"schema":"local-verification-1","revision":sha,"workingTree":"unknown" if dirty is None else "dirty" if dirty else "clean","profile":a.profile,"environment":info,"started":datetime.datetime.now(datetime.timezone.utc).isoformat(),"checks":[],"localAcceptance":"NOT_CERTIFIED","productionAcceptance":"NOT_EVALUATED"}
    def save():
        (dest/"receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
    def mark(name,status,reason):
        receipt["checks"].append({"name":name,"status":status,"reason":reason});save();print(name,status,reason,flush=True)
    def run(name,cmd,timeout=300):
        log=dest/(name+".log");start=time.monotonic();rc=None
        try:
            with log.open("w",encoding="utf-8") as out:
                proc=subprocess.run(cmd,cwd=ROOT,env=env,stdout=out,stderr=subprocess.STDOUT,timeout=timeout)
                rc=proc.returncode
            state="PASS" if rc==0 else "FAIL"
        except (OSError,subprocess.TimeoutExpired) as exc:
            state="FAIL"
            with log.open("a",encoding="utf-8") as out:out.write(str(exc)+"\n")
        receipt["checks"].append({"name":name,"status":state,"command":cmd,"returnCode":rc,"seconds":round(time.monotonic()-start,2),"log":str(log.relative_to(dest))})
        print(name,state,"log:",log,flush=True);save()
        if state=="FAIL":print(log.read_text(errors="replace")[-4000:],flush=True)
        return state=="PASS"
    missing=[n for n in ("git","node","npm") if not info.get(n)]
    if sys.version_info<(3,10):missing.append("Python >=3.10")
    native_missing=[n for n in ("java","javac","gcc","g++","gdb") if not info.get(n)]
    if not sys.platform.startswith("linux"):native_missing.append("Linux native debugger host")
    if info.get("javac"):
        try:
            if int(info["javac"].split()[1].split(".")[0])<21:native_missing.append("JDK >=21")
        except (IndexError,ValueError):native_missing.append("JDK version unverified")
    mark("core-preflight","BLOCKED" if missing else "PASS",", ".join(missing) if missing else "Required executables detected")
    mark("native-preflight","BLOCKED" if native_missing else "PASS",", ".join(native_missing) if native_missing else "JDK and native toolchain detected")
    browser_ready=info["playwright"] and info["chromium"]
    mark("browser-preflight","PASS" if browser_ready else "BLOCKED","Chromium available" if browser_ready else "Install Playwright and Chromium, or set CT_CHROMIUM to an installed executable")
    if a.preflight_only:
        receipt["result"]="PREFLIGHT_ONLY";save();return int(bool(missing or (a.profile=="full" and native_missing) or not browser_ready))
    built=run("build",["npm","run","build"]) if not missing else False
    if not built:mark("node-build-dependent","BLOCKED","Build not verified")
    else:
        run("static-js",["node","scripts/check_js.cjs"])
        run("node-tests",["npm","test"])
    run("python-tests",[sys.executable,"-m","unittest","discover","-s","tests","-v"],timeout=420)
    if built and browser_ready:
        run("python-browser",[sys.executable,"tests/browser_smoke.py"],timeout=420)
        run("javascript-browser",[sys.executable,"tests/js_browser.py"],timeout=180)
        if not native_missing:
            run("native-replay-browser",[sys.executable,"tests/native_replay_browser.py"],timeout=180)
        else:
            mark("native-browser","BLOCKED","Native toolchain incomplete; fixture receipts unavailable")
        if info.get("java") and info.get("javac") and "JDK >=21" not in native_missing and "JDK version unverified" not in native_missing:
            run("native-local-browser",[sys.executable,"tests/local_fixture_browser.py"],timeout=180)
    else:mark("browser-suites","BLOCKED","Build or browser preflight failed")
    for name in ("browser-smoke.png","js-browser.png","native-replay.png","local-fixture-browser.png"):
        src=ROOT/name
        if src.is_file() and src.stat().st_mtime>=datetime.datetime.fromisoformat(receipt["started"]).timestamp():shutil.copy2(src,dest/name)
    if built and not any(x["status"]=="FAIL" for x in receipt["checks"]):
        run("portable-bundle",[sys.executable,"scripts/package_local.py",str(dest/"codetrace-local.zip")],timeout=180)
    failed=any(x["status"]=="FAIL" for x in receipt["checks"])
    blocked=any(x["status"]=="BLOCKED" for x in receipt["checks"])
    receipt["finished"]=datetime.datetime.now(datetime.timezone.utc).isoformat()
    receipt["result"]="FAIL" if failed else "PARTIAL" if blocked else "CHECKS_PASSED"
    save();print("Receipt:",dest/"receipt.json",receipt["result"],flush=True)
    core_blocked=any(x["status"]=="BLOCKED" and x["name"] not in ("native-preflight","native-browser") for x in receipt["checks"])
    return int(failed or core_blocked or (a.profile=="full" and blocked))
if __name__=="__main__":raise SystemExit(main())
