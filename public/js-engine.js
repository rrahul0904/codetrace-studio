/* Independent educational interpreter of a restricted ES2015 subset.
 * Parses learner programs as data; never invokes eval, Function, or host APIs. */
(function(root){
'use strict';
const UNINIT=Symbol('uninitialized'), RET=Symbol('return'), BRK=Symbol('break'), CONT=Symbol('continue');
class Env {
 constructor(parent=null){this.parent=parent;this.bindings=new Map();}
 declare(name,kind){if(this.bindings.has(name))throw new SyntaxError('Duplicate binding '+name);this.bindings.set(name,{kind,value:UNINIT});}
 locate(name){if(this.bindings.has(name))return this.bindings.get(name);if(this.parent)return this.parent.locate(name);throw new ReferenceError(name+' is not defined');}
 get(name){const b=this.locate(name);if(b.value===UNINIT)throw new ReferenceError(name+' is uninitialized');return b.value;}
 init(name,value){const b=this.bindings.get(name);if(!b||b.value!==UNINIT)throw new Error('Invalid binding '+name);b.value=value;return value;}
 set(name,value){const b=this.locate(name);if(b.value===UNINIT)throw new ReferenceError(name+' is uninitialized');if(b.kind==='const')throw new TypeError('Assignment to constant '+name);b.value=value;return value;}
}
class Record {constructor(){this.fields=new Map();}}
class Fn {constructor(node,env){this.node=node;this.env=env;this.name=node.id?.name||'<anonymous>';}}
class Limit extends Error {}
const CONSOLE=Object.freeze({}), primitive=v=>v===null||['undefined','string','number','boolean'].includes(typeof v);
const types=new Set('Program BlockStatement EmptyStatement ExpressionStatement VariableDeclaration VariableDeclarator Identifier Literal ArrayExpression ObjectExpression Property FunctionDeclaration FunctionExpression ArrowFunctionExpression ReturnStatement IfStatement WhileStatement ForStatement ForOfStatement BreakStatement ContinueStatement BinaryExpression LogicalExpression UnaryExpression UpdateExpression AssignmentExpression ConditionalExpression MemberExpression CallExpression SequenceExpression'.split(' '));
function validate(ast){let count=0;
 function walk(n){if(!n||typeof n!=='object'||!n.type)return;if(++count>4000)throw new Limit('Syntax tree limit');
 if(!types.has(n.type))throw new SyntaxError('Unsupported syntax: '+n.type);
 if(n.type==='VariableDeclaration'&&!['let','const'].includes(n.kind))throw new SyntaxError('Use let or const in this subset');
 if(n.type==='VariableDeclarator'&&n.id.type!=='Identifier')throw new SyntaxError('Destructuring is unsupported');
 if(/Function/.test(n.type)&&(n.async||n.generator||n.params.some(p=>p.type!=='Identifier')||(n.type==='FunctionExpression'&&n.id)))throw new SyntaxError('Unsupported function form');
 if(n.type==='Literal'&&(n.regex||n.bigint!==undefined))throw new SyntaxError('Unsupported literal');
 if(n.type==='Property'&&(n.kind!=='init'||n.method||n.computed))throw new SyntaxError('Only simple object fields are supported');
 if(n.type==='ForOfStatement'&&(n.await||n.left.type!=='VariableDeclaration'||n.left.declarations.length!==1))throw new SyntaxError('Use for (const value of array)');
 if(['BreakStatement','ContinueStatement'].includes(n.type)&&n.label)throw new SyntaxError('Labels are unsupported');
 for(const [k,v] of Object.entries(n)){if(['loc','start','end','type'].includes(k))continue;if(Array.isArray(v))v.forEach(walk);else walk(v);}
 }walk(ast);
}
function runTrace(code,parser,options={}){
 const steps=[],ids=new WeakMap(),cellIds=new WeakMap(),active=[],global=new Env(),builtin=new Env();
 let oid=0,cid=0,fid=0,ops=0,stdout='',error=null,line=1;
 const maxSteps=Math.min(350,options.limit||350);
 const tick=()=>{if(++ops>20000)throw new Limit('Operation budget reached');};
 const check=v=>{if(typeof v==='string'&&v.length>10000)throw new Limit('String limit');return v;};
 const guard=v=>{if(!primitive(v))throw new TypeError('Object coercion is unsupported');return v;};
 const key=v=>{const k=String(guard(v));if(['__proto__','prototype','constructor'].includes(k))throw new TypeError('Restricted property');return k;};
 const index=k=>/^(0|[1-9][0-9]*)$/.test(k)?Number(k):-1;
 const display=v=>typeof v==='string'?JSON.stringify(v):String(v);
 function snap(node,event='line',extra={}){
  if(steps.length>=maxSteps)throw new Limit('Execution step limit reached');
  line=Math.max(1,node?.loc?.start?.line||line);
  const heap=Object.create(null),cells=Object.create(null),references=[],frames=[];let truncated=false;
  function encode(v,depth=0){
   if(v===UNINIT)return '<uninitialized>';
   if(primitive(v)){const s=display(v);if(s.length>400){truncated=true;return s.slice(0,400);}return s;}
   if(v===CONSOLE)return '<console>';
   if(!ids.has(v))ids.set(v,'o'+(++oid));const id=ids.get(v);
   if(Object.hasOwn(heap,id))return {ref:id};
   if(Object.keys(heap).length>=150||depth>=6){truncated=true;return '<object limit>';}
   let obj;
   if(Array.isArray(v)){obj={type:'array',items:[],length:v.length};heap[id]=obj;obj.items=v.slice(0,40).map(x=>encode(x,depth+1));if(v.length>40)truncated=true;}
   else if(v instanceof Record){obj={type:'dict',name:'object',items:[],length:v.fields.size};heap[id]=obj;obj.items=[...v.fields].slice(0,40).map(([k,x])=>[k,encode(x,depth+1)]);if(v.fields.size>40)truncated=true;}
   else if(v instanceof Fn){obj={type:'function',name:v.name,items:[],length:0,closureCells:[]};heap[id]=obj;
    const seen=new Set();for(let e=v.env;e&&e!==global&&e!==builtin;e=e.parent)for(const [name,b] of e.bindings){
     if(seen.has(name)||b.value===UNINIT)continue;seen.add(name);
     if(!cellIds.has(b))cellIds.set(b,'c'+(++cid));const c=cellIds.get(b);
     if(Object.keys(cells).length>=100&&!Object.hasOwn(cells,c)){truncated=true;continue;}
     obj.closureCells.push({name,id:c});if(!Object.hasOwn(cells,c)){cells[c]={value:'<pending>'};cells[c].value=encode(b.value,depth+1);}
    }obj.length=obj.closureCells.length;
   }else throw new TypeError('Unknown value');
   return {ref:id};
  }
  function typed(v){const a=encode(v);if(a&&typeof a==='object')return {type:Array.isArray(v)?'array':v instanceof Fn?'function':'object',ref:a.ref};
   if(v===UNINIT)return {type:'uninitialized',display:a};if(v===null)return {type:'null',value:null};
   if(typeof v==='number')return {type:'number',value:Number.isFinite(v)?v:String(v)};
   if(typeof v==='string')return {type:'string',value:v.slice(0,390),truncated:v.length>390};
   if(typeof v==='boolean')return {type:'boolean',value:v};return {type:typeof v,display:a};
  }
  const edge=(source,target,kind,label)=>references.push({source,target,kind,label});
  const ref=(v,from,label)=>{if(v&&typeof v==='object'&&v.ref&&Object.hasOwn(heap,v.ref))edge(from,v.ref,'reference',label);else if(Array.isArray(v))v.forEach((x,i)=>ref(x,from,label+'.'+i));};
  for(const [i,f] of active.entries()){
   const vars=Object.create(null),typedVars=Object.create(null),freeVariables=[],seen=new Set();
   for(let e=f.env;e&&e!==builtin;e=e.parent){if(i>0&&e===global)break;for(const [k,b] of e.bindings){if(seen.has(k))continue;seen.add(k);if(seen.size>80){truncated=true;break;}vars[k]=encode(b.value);typedVars[k]=typed(b.value);if(i>0&&f.lexical.has(e))freeVariables.push(k);}}
   frames.push({id:f.id,name:f.name,scopeKind:i?'local':'global',callerId:i?active[i-1].id:null,vars,typedVars,freeVariables,cellVariables:[]});
  }
  const returnValue=Object.hasOwn(extra,'value')?typed(extra.value):null;
  for(const f of frames){for(const [k,v] of Object.entries(f.vars))ref(v,f.id,k);if(f.callerId)edge(f.id,f.callerId,'caller','caller');}
  for(const [id,o] of Object.entries(heap)){o.items.forEach((v,i)=>ref(v,id,String(i)));for(const c of o.closureCells||[])if(Object.hasOwn(cells,c.id))edge(id,c.id,'closure',c.name);}
  for(const [id,c] of Object.entries(cells))ref(c.value,id,'cell value');
  if(returnValue?.ref&&frames.length)ref(returnValue,frames.at(-1).id,'returnValue');
  const old=steps.at(-1)||{frames:[],heap:{}},before=new Map(old.frames.map(f=>[f.id,f])),variables=[];
  for(const f of frames){const a=before.get(f.id)?.typedVars||{};for(const k of new Set([...Object.keys(a),...Object.keys(f.typedVars)])){if(JSON.stringify(a[k])!==JSON.stringify(f.typedVars[k]))variables.push({frameId:f.id,name:k,kind:!Object.hasOwn(a,k)?'added':!Object.hasOwn(f.typedVars,k)?'removed':'changed'});}}
  const diff=(a,b)=>Object.keys(a).filter(k=>!Object.hasOwn(b,k));
  const changes={variables,objectsAppeared:diff(heap,old.heap),objectsDisappeared:diff(old.heap,heap),objectsChanged:Object.keys(heap).filter(k=>Object.hasOwn(old.heap,k)&&JSON.stringify(heap[k])!==JSON.stringify(old.heap[k])),framesEntered:frames.filter(f=>!before.has(f.id)).map(f=>f.id),framesExited:old.frames.filter(f=>!frames.some(n=>n.id===f.id)).map(f=>f.id)};
  steps.push({schemaVersion:'1.0',language:'javascript',runtimeVersion:'CodeTrace JS subset 1.0',step:steps.length+1,line,previousLine:steps.at(-1)?.line??null,event,frames,heap,cells,references,changes,stdout,stdinCursor:0,truncated,visibilityComplete:!truncated&&!old.truncated,...(returnValue?{returnValue}:{}),...(extra.exception?{exception:extra.exception}:{})});
 }
 function print(v,depth=0,seen=new Set()){
  if(primitive(v))return String(v);if(depth>3||seen.has(v))return '[Circular or nested]';seen.add(v);
  if(Array.isArray(v))return '['+v.slice(0,40).map(x=>print(x,depth+1,new Set(seen))).join(', ')+']';
  if(v instanceof Record)return '{'+[...v.fields].slice(0,40).map(([k,x])=>k+': '+print(x,depth+1,new Set(seen))).join(', ')+'}';
  return v instanceof Fn?'[Function '+v.name+']':'[console]';
 }
 function read(o,k){if(o===null||o===undefined)throw new TypeError('Cannot read property of '+o);if(o instanceof Record)return o.fields.get(k);if(Array.isArray(o)||typeof o==='string'){if(k==='length')return o.length;const i=index(k);if(i>=0)return o[i];}throw new TypeError('Unsupported property '+k);}
 function write(o,k,v){if(o instanceof Record){if(o.fields.size>=500&&!o.fields.has(k))throw new Limit('Object field limit');o.fields.set(k,v);return v;}if(Array.isArray(o)){const i=index(k);if(i>=0&&i<500&&i<=o.length){o[i]=v;return v;}}throw new TypeError('Unsupported property assignment '+k);}
 function reference(n,e){if(n.type==='Identifier')return {get:()=>e.get(n.name),set:v=>e.set(n.name,v)};if(n.type==='MemberExpression'){const o=expr(n.object,e),k=key(n.computed?expr(n.property,e):n.property.name);return {get:()=>read(o,k),set:v=>write(o,k,v)};}throw new SyntaxError('Unsupported assignment target');}
 function binary(op,a,b){if(op==='===')return a===b;if(op==='!==')return a!==b;guard(a);guard(b);
  switch(op){case '+':return check(a+b);case '-':return a-b;case '*':return a*b;case '/':return a/b;case '%':return a%b;case '**':return a**b;case '<':return a<b;case '<=':return a<=b;case '>':return a>b;case '>=':return a>=b;case '==':return a==b;case '!=':return a!=b;case '&':return a&b;case '|':return a|b;case '^':return a^b;case '<<':return a<<b;case '>>':return a>>b;case '>>>':return a>>>b;default:throw new SyntaxError('Unsupported operator '+op);}
 }
 function prepare(body,e){for(const n of body){if(n.type==='VariableDeclaration'){for(const d of n.declarations)e.declare(d.id.name,n.kind);}else if(n.type==='FunctionDeclaration'){e.declare(n.id.name,'let');e.init(n.id.name,new Fn(n,e));}}}
 function invoke(fn,args,node){tick();if(!(fn instanceof Fn))throw new TypeError('Only learner functions may be called');if(active.length>=50)throw new Limit('Call depth limit');
  const e=new Env(fn.env);fn.node.params.forEach((p,i)=>{e.declare(p.name,'let');e.init(p.name,args[i]);});const lexical=new Set();for(let l=fn.env;l&&l!==global&&l!==builtin;l=l.parent)lexical.add(l);
  active.push({id:'f'+(++fid),name:fn.name,env:e,lexical});try{snap(fn.node,'call');let value;if(fn.node.body.type==='BlockStatement'){const r=block(fn.node.body.body,e,false);value=r?.tag===RET?r.value:undefined;}else value=expr(fn.node.body,e);snap(node,'return',{value});return value;}finally{active.pop();}
 }
 function method(o,k,args,node){
  if(o===CONSOLE&&k==='log'){const s=args.map(v=>print(v)).join(' ')+'\n';if(stdout.length+s.length>10000)throw new Limit('Output limit');stdout+=s;return undefined;}
  if(Array.isArray(o)){const i=index(k);if(i>=0)return invoke(read(o,k),args,node);switch(k){case 'push':if(o.length+args.length>500)throw new Limit('Array limit');return o.push(...args);case 'pop':return o.pop();case 'slice':return o.slice(...args.map(guard));case 'map':return o.map((v,i)=>invoke(args[0],[v,i,o],node));case 'filter':return o.filter((v,i)=>!!invoke(args[0],[v,i,o],node));case 'forEach':o.forEach((v,i)=>invoke(args[0],[v,i,o],node));return undefined;}}
  if(o instanceof Record)return invoke(read(o,k),args,node);throw new TypeError('Unsupported method '+k);
 }
 function expr(n,e){tick();switch(n.type){
  case 'Literal':return check(n.value);case 'Identifier':return e.get(n.name);
  case 'ArrayExpression':if(n.elements.some(x=>!x))throw new SyntaxError('Sparse arrays unsupported');if(n.elements.length>500)throw new Limit('Array limit');return n.elements.map(x=>expr(x,e));
  case 'ObjectExpression':{const o=new Record();for(const p of n.properties){const k=key(p.key.type==='Identifier'?p.key.name:p.key.value);write(o,k,expr(p.value,e));}return o;}
  case 'FunctionExpression':case 'ArrowFunctionExpression':return new Fn(n,e);
  case 'MemberExpression':return read(expr(n.object,e),key(n.computed?expr(n.property,e):n.property.name));
  case 'CallExpression':{if(n.callee.type==='MemberExpression'){const o=expr(n.callee.object,e),k=key(n.callee.computed?expr(n.callee.property,e):n.callee.property.name);return method(o,k,n.arguments.map(x=>expr(x,e)),n);}return invoke(expr(n.callee,e),n.arguments.map(x=>expr(x,e)),n);}
  case 'BinaryExpression':return binary(n.operator,expr(n.left,e),expr(n.right,e));
  case 'LogicalExpression':{const v=expr(n.left,e);if(n.operator==='&&')return v?expr(n.right,e):v;if(n.operator==='||')return v?v:expr(n.right,e);throw new SyntaxError('Unsupported logical operator');}
  case 'ConditionalExpression':return expr(expr(n.test,e)?n.consequent:n.alternate,e);
  case 'UnaryExpression':{if(n.operator==='typeof'&&n.argument.type==='Identifier'){try{e.locate(n.argument.name);}catch{return 'undefined';}}const v=expr(n.argument,e);switch(n.operator){case '!':return !v;case 'typeof':return v instanceof Fn?'function':typeof v;case 'void':return undefined;case '+':return +guard(v);case '-':return -guard(v);case '~':return ~guard(v);default:throw new SyntaxError('Unsupported unary operator');}}
  case 'AssignmentExpression':{const r=reference(n.left,e);if(n.operator==='=')return r.set(expr(n.right,e));return r.set(binary(n.operator.slice(0,-1),r.get(),expr(n.right,e)));}
  case 'UpdateExpression':{const r=reference(n.argument,e),v=+guard(r.get()),next=n.operator==='++'?v+1:v-1;r.set(next);return n.prefix?next:v;}
  case 'SequenceExpression':{let v;for(const x of n.expressions)v=expr(x,e);return v;}
  default:throw new SyntaxError('Unsupported expression '+n.type);
 }}
 function withEnv(e,fn){const f=active.at(-1),old=f.env;f.env=e;try{return fn();}finally{f.env=old;}}
 function block(body,parent,nested=true){const e=nested?new Env(parent):parent;return withEnv(e,()=>{prepare(body,e);for(const n of body){const r=stmt(n,e);if(r)return r;}});}
 function decl(n,e){for(const d of n.declarations)e.init(d.id.name,d.init?expr(d.init,e):undefined);}
 function stmt(n,e){tick();snap(n);switch(n.type){
  case 'EmptyStatement':case 'FunctionDeclaration':return;
  case 'BlockStatement':return block(n.body,e);
  case 'VariableDeclaration':decl(n,e);return;
  case 'ExpressionStatement':expr(n.expression,e);return;
  case 'ReturnStatement':return {tag:RET,value:n.argument?expr(n.argument,e):undefined};
  case 'BreakStatement':return {tag:BRK};case 'ContinueStatement':return {tag:CONT};
  case 'IfStatement':if(expr(n.test,e))return stmt(n.consequent,e);if(n.alternate)return stmt(n.alternate,e);return;
  case 'WhileStatement':while(expr(n.test,e)){tick();snap(n);const r=stmt(n.body,e);if(r?.tag===RET)return r;if(r?.tag===BRK)break;}return;
  case 'ForOfStatement':{const a=expr(n.right,e);if(!Array.isArray(a)&&typeof a!=='string')throw new TypeError('Only arrays and strings are iterable here');for(const v of a){tick();const scope=new Env(e),d=n.left.declarations[0];scope.declare(d.id.name,n.left.kind);scope.init(d.id.name,v);const r=withEnv(scope,()=>{snap(n);return stmt(n.body,scope);});if(r?.tag===RET)return r;if(r?.tag===BRK)break;}return;}
  case 'ForStatement':{let scope=new Env(e);if(n.init?.type==='VariableDeclaration'){prepare([n.init],scope);withEnv(scope,()=>decl(n.init,scope));}else if(n.init)expr(n.init,scope);while(!n.test||withEnv(scope,()=>expr(n.test,scope))){tick();const r=withEnv(scope,()=>{snap(n);return stmt(n.body,scope);});if(r?.tag===RET)return r;if(r?.tag===BRK)break;const next=new Env(e);for(const [k,b] of scope.bindings){next.declare(k,b.kind);next.init(k,b.value);}scope=next;if(n.update)withEnv(scope,()=>expr(n.update,scope));}return;}
  default:throw new SyntaxError('Unsupported statement '+n.type);
 }}
 try{
  if(typeof code!=='string'||code.length>12000)throw new Limit('Source limit is 12000 characters');
  const ast=parser.parse(code,{ecmaVersion:2015,locations:true,sourceType:'script'});validate(ast);
  for(const [k,v] of [['console',CONSOLE],['undefined',undefined],['NaN',NaN],['Infinity',Infinity]]){builtin.declare(k,'const');builtin.init(k,v);}global.parent=builtin;
  active.push({id:'f'+(++fid),name:'<global>',env:global,lexical:new Set()});
  block(ast.body,global,false);snap({loc:{start:{line:Math.max(1,code.split('\n').length)}}},'complete');
 }catch(e){error=e.name+': '+e.message;try{if(active.length&&steps.length<maxSteps)snap({loc:{start:{line}}},'exception',{exception:{type:e.name,message:e.message}});}catch{}}
 return {schemaVersion:'1.0',language:'javascript',steps,error,stdout,stdinCursor:0,inputRequest:null};
}
const api={runTrace};if(typeof module==='object'&&module.exports)module.exports=api;else root.CodeTraceJS=api;
})(typeof globalThis!=='undefined'?globalThis:this);
