/* Original memory graph: stable identity slots across the recorded run. */
(function(root){
'use strict';
const NS='http://www.w3.org/2000/svg';
function numeric(id){return Number(id.slice(1))||0;}
function slots(steps){
 const ids={frames:new Set(),heap:new Set(),cells:new Set()};
 for(const s of steps){for(const f of s.frames)ids.frames.add(f.id);for(const k of Object.keys(s.heap))ids.heap.add(k);for(const k of Object.keys(s.cells||{}))ids.cells.add(k);}
 return Object.fromEntries(Object.entries(ids).map(([k,v])=>[k,[...v].sort((a,b)=>numeric(a)-numeric(b))]));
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
function draw(target,list,step,all,selected,onSelect){
 target.replaceChildren();list.replaceChildren();
 if(!step){target.setAttribute('viewBox','0 0 850 160');target.append(svg('text',{x:20,y:55,fill:'#64748b'},'Run a program to explore its memory graph.'));return;}
 const model=layout(step,all);
 target.setAttribute('viewBox','0 0 '+model.width+' '+model.height);target.style.height=model.height+'px';
 const defs=svg('defs',{}),marker=svg('marker',{id:'ct-arrow',viewBox:'0 0 10 10',refX:9,refY:5,markerWidth:6,markerHeight:6,orient:'auto-start-reverse'});marker.append(svg('path',{d:'M 0 0 L 10 5 L 0 10 z',fill:'#0e7490'}));defs.append(marker);target.append(defs);
 for(const [x,label] of [[20,'STACK / GLOBALS'],[310,'OBJECT HEAP'],[600,'CLOSURE CELLS']])target.append(svg('text',{x,y:22,class:'graph-heading'},label));
 const changes=step.changes||{};
 const changed=new Set([...(changes.objectsChanged||[]),...(changes.objectsAppeared||[]),...(changes.variables||[]).map(v=>v.frameId)]);
 for(const e of model.edges){
  const a=e.from,b=e.to;let d;
  if(a.id===b.id)d='M '+(a.x+a.w-22)+' '+(a.y+a.h)+' C '+(a.x+a.w+35)+' '+(a.y+a.h+34)+' '+(a.x+a.w+35)+' '+(a.y-20)+' '+(a.x+a.w)+' '+(a.y+14);
  else if(a.x===b.x)d='M '+(a.x+a.w)+' '+(a.y+34)+' C '+(a.x+a.w+40)+' '+(a.y+34)+' '+(b.x+b.w+40)+' '+(b.y+34)+' '+(b.x+b.w)+' '+(b.y+34);
  else {const right=a.x<b.x,x1=right?a.x+a.w:a.x,x2=right?b.x:b.x+b.w,mid=(x1+x2)/2;d='M '+x1+' '+(a.y+34)+' C '+mid+' '+(a.y+34)+' '+mid+' '+(b.y+34)+' '+x2+' '+(b.y+34);}
  const active=!selected||e.source===selected||e.target===selected;
  const p=svg('path',{d,fill:'none',stroke:'#0e7490','stroke-width':active?2:1,opacity:active?0.85:0.15,'marker-end':'url(#ct-arrow)','data-edge':e.source+'→'+e.target,'data-kind':e.kind});
  if(e.kind==='caller')p.setAttribute('stroke-dasharray','5 4');
  p.append(svg('title',{},e.source+' → '+e.target+' ('+e.label+')'));target.append(p);
  const li=document.createElement('li');li.textContent=e.source+' → '+e.target+' · '+e.label+' ('+e.kind+')';list.append(li);
 }
 for(const n of model.nodes){
  const g=svg('g',{'data-node':n.id,'data-slot-y':n.y,tabindex:'0',role:'button','aria-label':'Inspect '+n.id,'aria-pressed':String(selected===n.id),class:'graph-node'});
  g.append(svg('rect',{x:n.x,y:n.y,width:n.w,height:n.h,rx:9,fill:changed.has(n.id)?'#e2f8ea':'#ffffff',stroke:selected===n.id?'#0d9488':'#94a3b8','stroke-width':selected===n.id?3:1}));
  const [title,detail]=summary(n);g.append(svg('text',{x:n.x+10,y:n.y+22,class:'graph-title'},title.slice(0,31)),svg('text',{x:n.x+10,y:n.y+44,class:'graph-detail'},detail.slice(0,32)),svg('title',{},title+' — '+detail));
  g.addEventListener('click',()=>onSelect(n.id));g.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();onSelect(n.id);}});target.append(g);
 }
 if(!model.edges.length){const li=document.createElement('li');li.textContent='No visible references at this step.';list.append(li);}
}
const api={slots,layout,draw};if(typeof module==='object'&&module.exports)module.exports=api;else root.TraceGraph=api;
})(typeof globalThis!=='undefined'?globalThis:this);
