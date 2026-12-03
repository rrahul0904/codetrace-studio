/* Original memory graph: stable identity slots across the recorded run. */
(function(root){
'use strict';
const NS='http://www.w3.org/2000/svg';
function numeric(id){return Number(id.slice(1))||0;}
function slots(steps){
 const ids={frames:new Set(),heap:new Set(),cells:new Set()};
 for(const s of steps){for(const f of s.frames)ids.frames.add(f.id);for(const k of Object.keys(s.heap))ids.heap.add(k);for(const k of Object.keys(s.cells||{}))ids.cells.add(k);}
 const result=Object.fromEntries(Object.entries(ids).map(([k,v])=>[k,[...v].sort((a,b)=>numeric(a)-numeric(b))]));result.rowCounts={};for(const s of steps){for(const f of s.frames)result.rowCounts[f.id]=Math.max(result.rowCounts[f.id]||1,Object.keys(f.vars||{}).length);for(const [id,o] of Object.entries(s.heap))result.rowCounts[id]=Math.max(result.rowCounts[id]||1,objectRows(o).length);for(const id of Object.keys(s.cells||{}))result.rowCounts[id]=1;}return result;
}
function layout(s,all){
 const nodes=[];
 const add=(ids,x,items,type)=>{ids.forEach((id,i)=>{if(items[id])nodes.push({id,x,y:40+i*88,w:230,h:68,type,item:items[id]});});};
 add(all.frames,20,Object.fromEntries(s.frames.map(f=>[f.id,f])),'frame');
 add(all.heap,310,s.heap,'object');
 add(all.cells,600,s.cells||{},'cell');
 const byId=Object.fromEntries(nodes.map(n=>[n.id,n]));
 const edges=(s.references||[]).filter(e=>byId[e.source]&&byId[e.target]).map(e=>({...e,from:byId[e.source],to:byId[e.target]}));
 return {nodes,edges,width:850,height:Math.max(160,...nodes.map(n=>n.y+n.h+20))};
}
function summary(node){
 const n=node.item;
 if(node.type==='frame')return [n.name+' · '+node.id,Object.keys(n.vars).slice(0,5).join(', ')||'No visible variables'];
 if(node.type==='cell')return ['Closure cell '+node.id,display(n.value)];
 return [node.id+' · '+n.type+(n.name?' '+n.name:''),n.items.slice(0,3).map(display).join(', ')||'No visible members'];
}
function display(v){return v&&typeof v==='object'&&v.ref?'→ '+v.ref:Array.isArray(v)?v.map(display).join(': '):String(v);}
function svg(name,attrs,text){const e=document.createElementNS(NS,name);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,String(v));if(text!==undefined)e.textContent=text;return e;}
function objectRows(o){
 const pairs=['dict','class','instance','function','generator','map','boxed','string'].includes(o.type);
 const rows=(o.items||[]).flatMap((v,i)=>pairs&&Array.isArray(v)?(v[0]&&typeof v[0]==='object'&&v[0].ref?[{label:'key '+i,value:v[0],edge:String(i)+'.0'},{label:'value '+i,value:v[1],edge:String(i)+'.1'}]:[{label:display(v[0]),value:v[1],edge:String(i)+'.1'}]):[{label:String(i),value:v,edge:String(i)}]);
 if(o.classRef)rows.push({label:'class',value:o.classRef,edge:'class'});
 for(const [i,v] of (o.baseRefs||[]).entries())rows.push({label:'base '+i,value:v,edge:'base '+i});
 for(const c of o.closureCells||[])rows.push({label:c.name,value:{ref:c.id},edge:c.name});
 return rows;
}
function detailedLayout(s,all){
 const nodes=[],cols=[{ids:all.frames,x:12,w:186,type:'frame',items:Object.fromEntries(s.frames.map(f=>[f.id,f]))},{ids:all.heap,x:270,w:200,type:'object',items:s.heap},{ids:all.cells,x:530,w:130,type:'cell',items:s.cells||{}}];
 for(const col of cols){let y=36;for(const id of col.ids){const item=col.items[id],rows=item?(col.type==='frame'?Object.entries(item.vars||{}).map(([label,value])=>({label,value,edge:label})):col.type==='object'?objectRows(item):[{label:'value',value:item.value,edge:'cell value'}]):[];const h=26+Math.max(1,all.rowCounts?.[id]||rows.length)*24;if(item)nodes.push({id,x:col.x,y,w:col.w,h,type:col.type,item,rows});y+=h+13;}}
 const byId=Object.fromEntries(nodes.map(n=>[n.id,n]));
 const edges=(s.references||[]).filter(e=>byId[e.source]&&byId[e.target]).map(e=>{const from=byId[e.source],to=byId[e.target];let index=from.rows.findIndex(r=>r.edge===e.label);if(index<0&&from.type==='object')index=from.rows.findIndex(r=>e.label===r.edge.split('.')[0]);return {...e,from,to,anchorY:index>=0?from.y+30+24*index:from.y+14};});
 return {nodes,edges,width:690,height:Math.max(110,...nodes.map(n=>n.y+n.h+15))};
}
function draw(target,list,step,all,selected,onSelect){
 target.replaceChildren();list.replaceChildren();
 if(!step){target.setAttribute('viewBox','0 0 690 110');target.style.height='110px';target.append(svg('text',{x:12,y:35,fill:'#777'},'Run a program to see its memory diagram.'));return;}
 const model=detailedLayout(step,all);target.setAttribute('viewBox','0 0 '+model.width+' '+model.height);target.style.height=model.height+'px';
 const defs=svg('defs',{});for(const [id,color] of [['active','#12618a'],['quiet','#a7a7a7']]){const m=svg('marker',{id:'ct-'+id,viewBox:'0 0 10 10',refX:9,refY:5,markerWidth:5,markerHeight:5,orient:'auto-start-reverse'});m.append(svg('path',{d:'M0 0 L10 5 L0 10z',fill:color}));defs.append(m);}target.append(defs);
 for(const [x,label] of [[12,'Frames'],[270,'Objects'],[530,'Closure cells']])target.append(svg('text',{x,y:19,class:'graph-heading'},label));
 const activeFrame=step.frames.at(-1)?.id;
 for(const n of model.nodes){const g=svg('g',{'data-node':n.id,'data-slot-y':n.y,tabindex:'0',role:'button','aria-label':'Inspect '+n.id,'aria-pressed':String(selected===n.id),class:'graph-node'});
 const title=n.type==='frame'?(n.item.scopeKind==='global'?'Global frame':n.item.name):n.type==='cell'?'Closure cell '+n.id:(n.item.name||n.item.type)+(n.item.name&&n.item.type==='instance'?' instance':'');
 g.append(svg('rect',{x:n.x,y:n.y,width:n.w,height:n.h,fill:n.type==='frame'?(activeFrame===n.id?'#dfe9f5':'#fff'):'#fffcc6',stroke:selected===n.id?'#12618a':n.type==='frame'?'#c4c4c4':'#777','stroke-width':selected===n.id?2:1}),svg('text',{x:n.x+6,y:n.y+17,class:'graph-title'},title.slice(0,28)));
 for(const [i,r] of n.rows.entries()){const y=n.y+20+i*24;
 g.append(svg('line',{x1:n.x+2,y1:y,x2:n.x+n.w-2,y2:y,stroke:'#ccc'}),svg('text',{x:n.x+7,y:y+16,class:'graph-detail'},String(r.label).slice(0,15)));
 if(r.value&&typeof r.value==='object'&&r.value.ref)g.append(svg('circle',{cx:n.x+n.w-9,cy:y+10,r:3,fill:'#12618a'}));
 else g.append(svg('text',{x:n.x+n.w-7,y:y+16,'text-anchor':'end',class:'graph-title'},display(r.value).slice(0,17)));
 }
 g.append(svg('title',{},title+' · '+n.id));g.addEventListener('click',()=>onSelect(n.id));g.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();onSelect(n.id);}});target.append(g);}
 for(const e of model.edges){const a=e.from,b=e.to,x1=a.x+a.w-9,y1=e.anchorY,x2=b.x,y2=b.y+14;let d;
 if(a.id===b.id)d='M '+x1+' '+y1+' C '+(a.x+a.w+34)+' '+y1+' '+(a.x+a.w+34)+' '+(a.y-10)+' '+(a.x+a.w-10)+' '+(a.y+3);
 else if(a.x===b.x)d='M '+x1+' '+y1+' C '+(a.x+a.w+32)+' '+y1+' '+(b.x+b.w+32)+' '+y2+' '+(b.x+b.w)+' '+y2;
 else{const endX=a.x<b.x?x2:b.x+b.w,mid=(x1+endX)/2;d='M '+x1+' '+y1+' C '+mid+' '+y1+' '+mid+' '+y2+' '+endX+' '+y2;}
 const active=selected?e.source===selected||e.target===selected:e.source===activeFrame||a.type!=='frame';
 const p=svg('path',{d,fill:'none',stroke:active?'#12618a':'#aaa','stroke-width':active?1.6:1,opacity:selected&&!active?.25:1,'marker-end':'url(#ct-'+(active?'active':'quiet')+')','data-edge':e.source+'→'+e.target,'data-kind':e.kind,'data-anchor-y':y1,'data-label':e.label,'pointer-events':'none'});
 if(e.kind==='caller')p.setAttribute('stroke-dasharray','4 3');p.append(svg('title',{},e.source+' → '+e.target+' ('+e.label+')'));target.append(p);
 const li=document.createElement('li');li.textContent=e.source+' → '+e.target+' · '+e.label+' ('+e.kind+')';list.append(li);}
 if(!model.edges.length){const li=document.createElement('li');li.textContent='No visible references at this step.';list.append(li);}
}
function matrices(step){
 const heap=step?.heap||{},result=[];
 const sequence=o=>o&&['array','list','tuple'].includes(o.type)&&Array.isArray(o.items);
 for(const [id,o] of Object.entries(heap)){
  if(!sequence(o)||o.truncated||o.items.length!==o.length||!o.items.length||o.items.length>40)continue;
  const rows=[];let valid=true;
  for(const v of o.items){
   const row=v&&typeof v==='object'&&v.ref!==id?heap[v.ref]:null;
   if(!sequence(row)||row.truncated||row.items.length!==row.length||row.items.length>40||row.items.some(x=>x&&typeof x==='object'&&x.ref&&sequence(heap[x.ref]))){valid=false;break;}
   rows.push({id:v.ref,values:row.items.slice()});
  }
  if(valid)result.push({id,rows,width:Math.max(0,...rows.map(r=>r.values.length))});
 }
 return result;
}
function nestedSnapshot(step){
 const heap=step?.heap||{},expanded=new Set();let remaining=450;
 function visit(v,path,depth){
  if(--remaining<0)return {kind:'limit',value:'Display limit reached'};
  if(!v||typeof v!=='object'||!v.ref)return {kind:'value',value:display(v)};
  const id=v.ref,o=heap[id];if(!o)return {kind:'unavailable',id};
  if(path.has(id))return {kind:'cycle',id};
  if(expanded.has(id))return {kind:'alias',id};
  if(depth>=5)return {kind:'depth',id};
  expanded.add(id);const next=new Set(path);next.add(id);
  return {kind:'object',id,type:o.type,name:o.name||'',truncated:!!o.truncated,members:objectRows(o).slice(0,80).map(r=>({label:r.label,node:visit(r.value,next,depth+1)}))};
 }
 return (step?.frames||[]).map(f=>({id:f.id,name:f.name,variables:Object.entries(f.vars||{}).map(([label,v])=>({label,node:visit(v,new Set(),0)}))}));
}
const api={slots,layout,detailedLayout,draw,matrices,nestedSnapshot};if(typeof module==='object'&&module.exports)module.exports=api;else root.TraceGraph=api;
})(typeof globalThis!=='undefined'?globalThis:this);
