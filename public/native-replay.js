(function(root){
'use strict';
const record=x=>x!==null&&typeof x==='object'&&!Array.isArray(x);
const requireThat=(ok,message)=>{if(!ok)throw Error(message)};
const str=(v,n=1000)=>typeof v==='string'&&v.length<=n;
const id=(v,p)=>str(v,20)&&new RegExp('^'+p+'[0-9]+$').test(v);
const hex=v=>typeof v==='string'&&/^0x[0-9a-f]{1,32}$/i.test(v);
const integer=(v,low,high)=>Number.isInteger(v)&&v>=low&&v<=high;
function validate(doc){
 requireThat(record(doc)&&['java','c','cpp'].includes(doc.language),'Unsupported trace language.');
 const java=doc.language==='java';
 if(doc.stdin!==undefined)requireThat(java&&record(doc.stdin)&&str(doc.stdin.text,4096)&&integer(doc.stdin.byteLength,0,4096)&&new TextEncoder().encode(doc.stdin.text).length===doc.stdin.byteLength,'Invalid standard input receipt.');
 requireThat(doc.schemaVersion===(java?'1.0':'native-observation-1'),'Unsupported trace schema.');
 requireThat(Array.isArray(doc.steps)&&doc.steps.length>0&&doc.steps.length<=350,'Trace must contain 1–350 steps.');
 requireThat(str(doc.stdout,10000),'Invalid final output.');
 requireThat(doc.error===null||str(doc.error,1000),'Invalid error field.');
 if(doc.fixture!==undefined)requireThat(record(doc.fixture)&&str(doc.fixture.id,100)&&str(doc.fixture.title,200)&&str(doc.fixture.source,50000),'Invalid source receipt.');
 for(const [i,s] of doc.steps.entries()){
  requireThat(record(s)&&s.step===i+1&&s.language===doc.language&&integer(s.line,1,200000)&&Array.isArray(s.frames)&&s.frames.length<=80,'Invalid step '+(i+1));
  const frameIds=new Set();
  for(const f of s.frames){requireThat(record(f)&&id(f.id,'f')&&!frameIds.has(f.id)&&str(f.name,500)&&record(f.vars)&&Object.keys(f.vars).length<=80,'Invalid frame');frameIds.add(f.id);}
  if(java){
   if(s.stdinBytesRead!==undefined&&s.stdinBytesRead!==null)requireThat(integer(s.stdinBytesRead,0,doc.stdin?.byteLength??4096),'Invalid input cursor.');
   if(s.exception!==undefined)requireThat(record(s.exception)&&str(s.exception.type,500)&&str(s.exception.message,400)&&typeof s.exception.caught==='boolean','Invalid exception event.');
   if(s.stdoutComplete===true)requireThat(str(s.stdout,10000),'Invalid step output.');
   requireThat(record(s.heap)&&Object.keys(s.heap).length<=150&&record(s.cells)&&Object.keys(s.cells).length===0&&Array.isArray(s.references)&&s.references.length<=12000,'Invalid Java graph.');
   const objects=new Set(Object.keys(s.heap));const all=new Set([...frameIds,...objects]);
   function value(v,depth=0){requireThat(depth<=3,'Nested value limit');if(str(v,1000)||v===null||typeof v==='number'||typeof v==='boolean')return;if(Array.isArray(v)){requireThat(v.length<=2,'Invalid object field');v.forEach(x=>value(x,depth+1));return;}requireThat(record(v)&&Object.keys(v).length===1&&objects.has(v.ref),'Invalid Java reference value.');}
   for(const f of s.frames)for(const v of Object.values(f.vars))value(v);
   for(const [k,o] of Object.entries(s.heap)){requireThat(id(k,'o')&&record(o)&&['array','instance','class','list','map','set','boxed','string'].includes(o.type)&&str(o.name,500)&&integer(o.length,0,100000000)&&Array.isArray(o.items)&&o.items.length<=40,'Invalid object.');o.items.forEach(x=>value(x));if(o.classRef!==undefined)value(o.classRef);if(o.baseRefs!==undefined){requireThat(Array.isArray(o.baseRefs)&&o.baseRefs.length<=20,'Invalid bases.');o.baseRefs.forEach(x=>value(x));}}
   for(const e of s.references)requireThat(record(e)&&all.has(e.source)&&all.has(e.target)&&str(e.label,500)&&['caller','reference'].includes(e.kind),'Invalid graph edge.');
  }else{
   requireThat(s.initializationKnown===false&&s.stdoutComplete===false&&Array.isArray(s.addressRelations)&&s.addressRelations.length<=4000,'Unsupported native validity model.');
   let count=0;
   function observed(v,depth=0){requireThat(record(v)&&depth<=4&&++count<=8000&&str(v.type,1000)&&v.initialization==='unknown','Invalid native observation.');if(v.address!==undefined&&v.address!==null)requireThat(hex(v.address),'Invalid storage address.');if(v.targetAddress!==undefined&&v.targetAddress!==null)requireThat(hex(v.targetAddress),'Invalid target address.');if(v.value!==undefined)requireThat(v.value===null||str(v.value,1000),'Invalid observed value.');if(v.bytesHex!==undefined)requireThat(str(v.bytesHex,128)&&/^(?:[0-9a-f]{2})*$/i.test(v.bytesHex),'Invalid byte data.');for(const k of ['items','fields'])if(v[k]!==undefined){requireThat(Array.isArray(v[k])&&v[k].length<=40,'Invalid members.');v[k].forEach(x=>{if(k==='fields')requireThat(str(x?.name,500),'Invalid field name.');observed(x,depth+1);});}}
   for(const f of s.frames)for(const v of Object.values(f.vars))observed(v);
   for(const e of s.addressRelations)requireThat(record(e)&&frameIds.has(e.sourceFrame)&&frameIds.has(e.targetFrame)&&str(e.sourcePath,1000)&&str(e.targetPath,1000)&&hex(e.address)&&integer(e.byteOffset,0,100000000)&&e.validity==='unknown','Invalid address relation.');
  }
 }
 return doc;
}
function javaDisplay(s,showObjects){
 if(showObjects)return s;
 const inline=new Map(Object.entries(s.heap).filter(([,o])=>['boxed','string'].includes(o.type)&&!o.truncated&&o.items.length===1&&Array.isArray(o.items[0])&&typeof o.items[0][1]==='string').map(([id,o])=>[id,o.type==='boxed'?'[boxed '+o.items[0][1]+']':o.items[0][1]]));
 function convert(v){if(record(v)&&inline.has(v.ref))return inline.get(v.ref);if(Array.isArray(v))return v.map(convert);return v;}
 return {...s,frames:s.frames.map(f=>({...f,vars:Object.fromEntries(Object.entries(f.vars).map(([k,v])=>[k,convert(v)]))})),heap:Object.fromEntries(Object.entries(s.heap).filter(([k])=>!inline.has(k)).map(([k,o])=>[k,{...o,items:o.items.map(convert)}])),references:s.references.filter(e=>!inline.has(e.source)&&!inline.has(e.target))};
}
if(typeof module==='object'&&module.exports){module.exports={validate,javaDisplay};return;}
const $=id=>document.getElementById(id);
let trace=null,index=0,slots=null,inlineSlots=null,selectedNode=null;
function el(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=String(text);if(cls)n.className=cls;return n;}
function display(v){if(record(v)&&v.ref)return '→ '+v.ref;if(Array.isArray(v))return v.map(display).join(': ');return String(v);}
function render(){
 const raw=trace.steps[index],java=trace.language==='java';const s=java?javaDisplay(raw,$('java-boxes').checked):raw;
 const hasStepOutput=java&&s.stdoutComplete===true;
 $('native-output-label').textContent=hasStepOutput?'Output at this step':'Final process output (not synchronized)';$('native-output').textContent=(hasStepOutput?s.stdout:trace.stdout)+(trace.error?'\nRecorded error: '+trace.error:'');
 $('native-input-history').hidden=!trace.stdin;
 if(trace.stdin){$('native-input-text').textContent=trace.stdin.text;$('native-input-cursor').textContent=s.stdinBytesRead===null||s.stdinBytesRead===undefined?'Input read state unavailable':s.stdinBytesRead+' of '+trace.stdin.byteLength+' bytes fetched from System.in (Scanner may read ahead).';}
 $('native-exception').hidden=!s.exception;if(s.exception)$('native-exception').textContent=s.exception.type+': '+s.exception.message+(s.exception.caught?' (caught)':' (uncaught)');
 $('native-position').textContent='Step '+(index+1)+' / '+trace.steps.length+' · line '+s.line;
 $('native-step').value=index;$('native-first').disabled=$('native-prev').disabled=index===0;$('native-next').disabled=$('native-last').disabled=index===trace.steps.length-1;
 $('native-source').replaceChildren();const src=trace.fixture?.source;
 if(src){src.split('\n').forEach((line,i)=>$('native-source').append(el('div',(i+1)+'  '+line,i+1===s.line?'active':'')));}else $('native-source').append(el('p','Source was not included in this receipt.'));
 $('native-frames').replaceChildren();for(const f of s.frames){const card=el('div',undefined,'native-frame');card.append(el('strong',f.name+' · '+f.id));if(java)for(const [k,v] of Object.entries(f.vars))card.append(el('div',k+': '+display(v)));else card.append(el('div',Object.keys(f.vars).join(', ')||'No captured variables','native-label'));$('native-frames').append(card);}
 $('native-java-graph').hidden=!java;$('native-memory').hidden=java;
 if(java){
  const graphSlots=$('java-boxes').checked?slots:inlineSlots;
  TraceGraph.draw($('native-svg'),$('native-java-refs'),s,graphSlots,selectedNode,id=>{selectedNode=selectedNode===id?null:id;render();});
  const panel=$('java-grid-view');panel.replaceChildren();panel.hidden=!$('java-grids').checked;
  if(!panel.hidden)for(const matrix of TraceGraph.matrices(s)){
   const wrap=el('div',undefined,'native-table-scroll'),table=el('table',undefined,'native-table'),caption=el('caption','Array '+matrix.id+' · '+matrix.rows.length+' rows');
   table.append(caption);const body=el('tbody');
   matrix.rows.forEach((row,i)=>{const tr=el('tr');tr.dataset.rowIdentity=row.id;const th=el('th',i+' · '+row.id);th.scope='row';tr.append(th);
    for(let j=0;j<matrix.width;j++){const td=el('td',j<row.values.length?display(row.values[j]):'—');if(j>=row.values.length)td.className='matrix-missing';tr.append(td);}body.append(tr);});
   table.append(body);wrap.append(table);panel.append(wrap);
  }
  return;
 }
 const wrap=el('div',undefined,'native-table-scroll'),table=el('table',undefined,'native-table'),head=el('thead'),tr=el('tr');for(const h of ['Frame / variable','Type','Observed value','Storage address','Target address',...($('native-bytes').checked?['Raw bytes (unknown definedness)']:[])])tr.append(el('th',h));head.append(tr);table.append(head);const body=el('tbody');
 function row(fid,name,v){const tr=el('tr');const values=[fid+' · '+name,v.type,v.value??v.kind??'Not captured',v.address??'Not captured',v.targetAddress??'—'];for(const x of values)tr.append(el('td',x));if($('native-bytes').checked){const bytes=v.bytesHex;const binary=bytes?bytes.match(/../g).map(x=>parseInt(x,16).toString(2).padStart(8,'0')).join(' '):'';tr.append(el('td',bytes?bytes+' · '+binary:'Not captured','native-bytes'));}body.append(tr);(v.items||[]).forEach((item,i)=>row(fid,name+'['+i+']',item));(v.fields||[]).forEach(field=>row(fid,name+'.'+field.name,field));}
 for(const f of s.frames)for(const [k,v] of Object.entries(f.vars))row(f.id,k,v);table.append(body);wrap.append(table);$('native-memory-table').replaceChildren(wrap);
 $('native-address-relations').replaceChildren(...s.addressRelations.map(e=>el('li',e.sourceFrame+'.'+e.sourcePath+' → '+e.targetFrame+'.'+e.targetPath+' ('+e.address+', offset '+e.byteOffset+' bytes; validity unknown)')));if(!s.addressRelations.length)$('native-address-relations').append(el('li','No address match was captured at this step.'));
}
function move(n){if(!trace)return;index=Math.max(0,Math.min(trace.steps.length-1,n));render();}
let loadSequence=0;
function clearTrace(){
 trace=null;slots=null;inlineSlots=null;selectedNode=null;$('native-replay').hidden=true;
}
function loadReceipt(candidate,origin){
 trace=validate(candidate);index=0;slots=trace.language==='java'?TraceGraph.slots(trace.steps):null;inlineSlots=trace.language==='java'?TraceGraph.slots(trace.steps.map(s=>javaDisplay(s,false))):null;
 $('trace-title').textContent=trace.fixture?.title||'Imported '+trace.language+' trace';
 $('trace-metadata').textContent=trace.language.toUpperCase()+' · '+(trace.runtimeVersion||trace.debugger||'Runtime version unavailable')+' · '+trace.steps.length+' events · exit '+String(trace.exitCode??'unknown');
 $('native-step').max=trace.steps.length-1;$('native-replay').hidden=false;render();
 $('trace-status').textContent=origin;
}
$('trace-file').onchange=async()=>{
 const seq=++loadSequence,file=$('trace-file').files[0];clearTrace();if(!file)return;
 try{requireThat(file.size<=5000000,'Trace file exceeds 5 MB.');const candidate=JSON.parse(await file.text());if(seq!==loadSequence)return;loadReceipt(candidate,'Recorded trace loaded. No source executed.');}
 catch(e){if(seq!==loadSequence)return;clearTrace();$('trace-status').textContent='Cannot load trace: '+String(e.message||e);}
};
const fixtureInputs=new Map();
function updateLocalInput(){const input=fixtureInputs.get($('local-fixture').value);$('local-input-panel').hidden=input===undefined;$('local-stdin').value=input??'';}
$('local-fixture').onchange=updateLocalInput;
async function initializeLocal(){
 const desired=new URLSearchParams(location.search).get('fixture');
 try{
  const response=await fetch('/api/local-fixtures',{cache:'no-store'});
  if(!response.ok)throw Error('Local service not available');
  const info=await response.json();requireThat(info.mode==='trusted-local-fixtures'&&Array.isArray(info.fixtures),'Not a local fixture service');
  const select=$('local-fixture');select.replaceChildren();
  for(const f of info.fixtures){if(!str(f.id,100)||!str(f.title,200)||!['java','c','cpp'].includes(f.language))continue;const opt=el('option',f.language.toUpperCase()+' · '+f.title);opt.value=f.id;select.append(opt);if(f.acceptsInput===true&&str(f.defaultInput,4096))fixtureInputs.set(f.id,f.defaultInput);}
  if(!select.options.length)throw Error('No local toolchains detected');
  if(desired&&Array.from(select.options).some(o=>o.value===desired))select.value=desired;
  updateLocalInput();$('local-fixture-panel').hidden=false;$('local-fixture-run').disabled=false;
  if(desired&&select.value!==desired)$('local-fixture-status').textContent='Requested fixture is not available with the local toolchain.';
 }catch(e){$('local-fixture-unavailable').hidden=false;}
}
$('local-fixture-run').onclick=async()=>{
 const seq=++loadSequence,button=$('local-fixture-run'),select=$('local-fixture');const fixture=select.value;
 clearTrace();button.disabled=true;select.disabled=true;$('trace-file').value='';$('local-fixture-status').textContent='Compiling and recording the trusted local lesson…';$('trace-status').textContent='Running locally.';
 try{
  const r=await fetch('/api/local-fixtures/run',{method:'POST',headers:{'Content-Type':'application/json','X-CodeTrace-Local':'1'},body:JSON.stringify(fixtureInputs.has(fixture)?{id:fixture,stdin:$('local-stdin').value}:{id:fixture}),cache:'no-store'});
  const text=await r.text();requireThat(text.length<=5000000,'Trace response too large');const receipt=JSON.parse(text);
  if(!r.ok)throw Error(receipt.error||'Local execution failed');
  requireThat(receipt.fixture?.id===fixture,'Returned fixture does not match selection');
  if(seq!==loadSequence)return;
  loadReceipt(receipt,'Local fixture executed and recorded.');$('local-fixture-status').textContent='Completed using the local debugger.';
 }catch(e){if(seq===loadSequence){clearTrace();$('trace-status').textContent='Local execution failed: '+String(e.message||e);$('local-fixture-status').textContent='Execution did not complete.';}}
 finally{button.disabled=false;select.disabled=false;}
};
initializeLocal();
$('native-first').onclick=()=>move(0);$('native-prev').onclick=()=>move(index-1);$('native-next').onclick=()=>move(index+1);$('native-last').onclick=()=>move(trace.steps.length-1);$('native-step').oninput=()=>move(Number($('native-step').value));$('native-bytes').onchange=()=>{if(trace)render();};$('java-boxes').onchange=()=>{selectedNode=null;if(trace)render();};$('java-grids').onchange=()=>{if(trace)render();};
document.addEventListener('keydown',e=>{if(!trace||e.target.closest('input,button,select,textarea')||e.ctrlKey||e.metaKey||e.altKey)return;if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();move(index+(e.key==='ArrowRight'?1:-1));}});
})(typeof globalThis!=='undefined'?globalThis:this);