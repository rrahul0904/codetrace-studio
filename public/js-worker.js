importScripts('/vendor/acorn.js','/js-engine.js');
self.onmessage=({data})=>{try{self.postMessage(CodeTraceJS.runTrace(data.code,self.acorn));}catch(e){self.postMessage({steps:[],error:String(e),stdout:''});}};
