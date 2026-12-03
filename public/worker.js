// Learner code executes in the browser worker, not on Vercel.
importScripts('https://cdn.jsdelivr.net/pyodide/v0.27.7/full/pyodide.js');
const ready=(async()=>{const p=await loadPyodide({indexURL:'https://cdn.jsdelivr.net/pyodide/v0.27.7/full/'});p.runPython(await (await fetch('./engine.py')).text());return p;})();
self.onmessage=async({data})=>{try{const p=await ready;p.globals.set('learner_source',data.code);p.globals.set('learner_inputs',data.inputs);const result=p.runPython('import json\njson.dumps(run_trace(learner_source, learner_inputs.to_py()))');postMessage(JSON.parse(result));}catch(e){postMessage({steps:[],error:String(e),stdout:''});}};
