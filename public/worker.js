// Restricted educational execution runs in a browser worker, not in the web server.
const runtime=new URL('./vendor/pyodide/',self.location.href).href;
const ready=(async()=>{
 importScripts(runtime+'pyodide.js');
 const p=await loadPyodide({indexURL:runtime});
 const response=await fetch('./engine.py');
 if(!response.ok)throw Error('Trace engine unavailable: '+response.status);
 p.runPython(await response.text());
 return p;
})();
self.onmessage=async({data})=>{
 try{
  const p=await ready;p.globals.set('learner_source',data.code);p.globals.set('learner_inputs',data.inputs);
  const result=p.runPython('import json\njson.dumps(run_trace(learner_source, learner_inputs.to_py()))');
  postMessage(JSON.parse(result));
 }catch(e){postMessage({steps:[],error:'Python execution unavailable: '+String(e),stdout:''});}
};
