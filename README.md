# CodeTrace Studio
Independent visual programming workbench for authorized internal evaluation.

Build: `npm install --ignore-scripts` and `npm run build`. Static preview: `python -m http.server 4173 --bind 127.0.0.1 --directory public`. Trusted native local fixture execution: `python scripts/serve_local.py --port 4173`, then open http://127.0.0.1:4173/. JDK 21+ required for Java; Linux GCC/G++/GDB required for C/C++. The local server only accepts checked-in fixture IDs, not arbitrary learner code. Never expose it to the network or through a reverse proxy. Browser imports can replay debugger receipts on a static host; arbitrary Java/C/C++ execution remains unavailable. Python and JavaScript are restricted browser workers, not certified sandboxes.

Tests: `python -m unittest discover -s tests -v`; `npm test`; see CI for Chromium scripts. No public release acceptance.
