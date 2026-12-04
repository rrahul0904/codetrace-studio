# CodeTrace Studio
Independent visual programming workbench for authorized internal evaluation.

## Local setup (no Docker)
Prerequisites: Python 3.10+, Node 22, npm, Git; Java JDK 21+ for trusted Java lessons (CI uses 25); Linux GCC/G++/GDB for C/C++ receipts. macOS native GDB support is unverified.

```sh
python3 -m venv .venv
source .venv/bin/activate
npm install --ignore-scripts --no-audit --no-fund
npm run build
python -m pip install playwright==1.65.3
python -m playwright install chromium
python scripts/local_ci.py --preflight-only --profile core
python scripts/serve_local.py --port 4173
```
Open http://127.0.0.1:4173/ and check /api/health. Stop with Ctrl+C. After setup, Python and JS execution load packaged assets, not a CDN. The local native service accepts only trusted checked-in fixture IDs; never expose it externally. It is not an arbitrary-code sandbox.

## Local verification
```sh
python scripts/local_ci.py --profile core
# Linux with JDK/GCC/G++/GDB:
python scripts/local_ci.py --profile full
```
Set CT_CHROMIUM to a known installed Chromium executable if desired. Receipts, logs, debugger traces and browser screenshots are in artifacts/local-verification/. Core does not certify missing native workflows. Full fails on missing prerequisites. CI invokes the same pipeline with one job to avoid duplicated setup and redundant concurrent runs. The pipeline records SHA, environment, exit codes and logs, not independent source parity. Initial install needs network or populated cache; direct dependencies pinned; transitive lock and complete redistribution notices remain release tasks.

Python and JavaScript are restricted browser workers, not certified sandboxes. Arbitrary Java/C/C++ execution, native memory validity, direct source comparison, complete local parity and production release remain outstanding.

## Portable local bundle
After successful verification, download the CI artifact `local-verification` and extract `codetrace-local.zip`. Open its `codetrace-studio` folder and run `python3 scripts/serve_local.py --port 4173`. No Node install is necessary to run that packaged browser build. Java input is supported for the designated trusted Scanner lesson; the receipt reports bytes actually read, not token consumption. The bundle does not replace a Git checkout for engineering tests.
