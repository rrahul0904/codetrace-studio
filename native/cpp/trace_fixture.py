"""GDB Python script for checked-in, trusted native fixtures only."""
import gdb, json, os, pathlib, shlex

source=pathlib.Path(os.environ["CT_NATIVE_SOURCE"]).resolve()
output=pathlib.Path(os.environ["CT_NATIVE_OUTPUT"])
stdout=pathlib.Path(os.environ["CT_NATIVE_STDOUT"])
language=os.environ["CT_NATIVE_LANGUAGE"]
steps=[]
exit_code=None
error=None
frame_ids={}
next_frame=0
MAX_STEPS=350

def exited(event):
 global exit_code
 exit_code=getattr(event,"exit_code",None)
gdb.events.exited.connect(exited)

def addr(v):
 try:return int(v.address) if v.address is not None else None
 except (gdb.error,ValueError,TypeError):return None

def hexaddr(n):
 return hex(n) if n is not None else None

def capture(v,depth=0):
 t=v.type.strip_typedefs()
 r={"type":str(t),"address":hexaddr(addr(v)),"initialization":"unknown"}
 try:r["size"]=int(t.sizeof)
 except (gdb.error,ValueError,TypeError):r["size"]=None
 try:
  if v.is_optimized_out:r["value"]="<optimized out>";return r
  if getattr(v,"is_unavailable",False):r["value"]="<unavailable>";return r
  if t.code==gdb.TYPE_CODE_PTR:
   r["kind"]="pointer";r["targetAddress"]=hexaddr(int(v));r["value"]=r["targetAddress"]
  elif t.code in (gdb.TYPE_CODE_REF,getattr(gdb,"TYPE_CODE_RVALUE_REF",-1)):
   r["kind"]="reference";referent=v.referenced_value();r["targetAddress"]=hexaddr(addr(referent));r["value"]=str(referent)[:200]
  elif t.code==gdb.TYPE_CODE_ARRAY and depth<3:
   lo,hi=t.range();r["kind"]="array";r["length"]=int(hi-lo+1);r["items"]=[capture(v[i],depth+1) for i in range(lo,min(hi+1,lo+40))];r["truncated"]=len(r["items"])<r["length"]
  elif t.code in (gdb.TYPE_CODE_STRUCT,gdb.TYPE_CODE_UNION) and depth<3 and not str(t).startswith("std::"):
   r["kind"]="struct" if t.code==gdb.TYPE_CODE_STRUCT else "union";fields=[]
   for f in t.fields()[:40]:
    if f.name is None or f.is_base_class:continue
    try:fields.append({"name":f.name,**capture(v[f.name],depth+1)})
    except (gdb.error,ValueError,TypeError):pass
   r["fields"]=fields
  elif t.code in (gdb.TYPE_CODE_STRUCT,gdb.TYPE_CODE_UNION,gdb.TYPE_CODE_ARRAY):r["kind"]="opaque";r["value"]="<not expanded>"
  else:r["kind"]="scalar";r["value"]=str(v)[:200]
 except (gdb.error,ValueError,TypeError,OverflowError):r["value"]="<unavailable>"
 # Bytes are actual debugger reads, not proof of definedness. Never dereference an unknown pointer.
 n=addr(v)
 if n is not None and r["size"] is not None and 0<r["size"]<=64 and r.get("kind")!="reference":
  try:r["bytesHex"]=bytes(gdb.selected_inferior().read_memory(n,r["size"])).hex()
  except (gdb.error,ValueError,TypeError):pass
 return r

def learner_frame(f):
 try:return pathlib.Path(f.find_sal().symtab.fullname()).resolve()==source
 except (AttributeError,gdb.error):return False

def snapshot():
 global next_frame,frame_ids
 frames=[];f=gdb.newest_frame()
 while f is not None:
  if learner_frame(f):frames.append(f)
  f=f.older()
 frames.reverse()
 new_ids={};out=[];regions=[];pointers=[]
 for depth,f in enumerate(frames):
  try:sp=int(f.read_register("sp"))
  except (gdb.error,ValueError,TypeError):sp=None
  key=(depth,f.name(),sp)
  fid=frame_ids.get(key)
  if fid is None:next_frame+=1;fid="f"+str(next_frame)
  new_ids[key]=fid
  vars={};block=f.block()
  while block is not None and not block.is_global and not block.is_static:
   for sym in block:
    if not (sym.is_variable or sym.is_argument) or sym.name in vars or len(vars)>=80:continue
    try:vars[sym.name]=capture(f.read_var(sym))
    except (gdb.error,ValueError,TypeError):vars[sym.name]={"type":str(sym.type),"value":"<unavailable>","initialization":"unknown"}
   if block.function is not None:break
   block=block.superblock
  out.append({"id":fid,"name":f.name(),"line":f.find_sal().line,"scopeKind":"local","vars":vars})
  def visit(node,path):
   if node.get("kind") in ("pointer","reference"):pointers.append((fid,path,node))
   if node.get("address") and node.get("size") and node.get("kind")!="reference":regions.append((int(node["address"],16),node["size"],fid,path))
   for i,item in enumerate(node.get("items",[])):visit(item,path+"["+str(i)+"]")
   for field in node.get("fields",[]):visit(field,path+"."+field["name"])
  for name,node in vars.items():visit(node,name)
 frame_ids=new_ids
 edges=[]
 for fid,path,v in pointers:
  if not v.get("targetAddress"):continue
  n=int(v["targetAddress"],16)
  matching=[r for r in regions if r[0]<=n<r[0]+r[1]]
  if matching:
   start,size,target,member=min(matching,key=lambda x:x[1])
   edges.append({"sourceFrame":fid,"sourcePath":path,"targetFrame":target,"targetPath":member,"byteOffset":n-start,"address":hexaddr(n),"validity":"unknown","relation":"observed-address-match"})
 if out:steps.append({"step":len(steps)+1,"language":language,"line":out[-1]["line"],"frames":out,"addressRelations":edges,"initializationKnown":False,"stdoutComplete":False,"memoryModel":"debugger-observed stack storage only"})

try:
 gdb.execute("set pagination off",to_string=True)
 gdb.execute("set confirm off",to_string=True)
 gdb.execute("set auto-load off",to_string=True)
 gdb.execute("set disable-randomization off",to_string=True)
 try:gdb.execute("set debuginfod enabled off",to_string=True)
 except gdb.error:pass
 pcs=set()
 for line in range(1,len(source.read_text().splitlines())+1):
  try:
   _,locations=gdb.decode_line(str(source)+":"+str(line))
   for loc in locations or []:
    if loc.pc is not None and loc.symtab is not None and pathlib.Path(loc.symtab.fullname()).resolve()==source and loc.pc not in pcs:
     # Source breakpoints permit GDB's prologue adjustment, unlike a raw PC.
     gdb.Breakpoint(str(source)+":"+str(line),internal=True);pcs.add(loc.pc)
     table=loc.symtab.linetable()
     for entry in table or []:
      if entry.line==line and entry.pc not in pcs:
       gdb.Breakpoint("*"+hex(entry.pc),internal=True);pcs.add(entry.pc)
  except gdb.error:pass
 if not pcs:raise RuntimeError("No source breakpoints resolved")
 gdb.execute("run > "+shlex.quote(str(stdout)),to_string=True)
 while gdb.selected_thread() is not None:
  if len(steps)>=MAX_STEPS:error="Step limit";gdb.execute("kill",to_string=True);break
  snapshot()
  gdb.execute("continue",to_string=True)
except Exception as e:error=type(e).__name__+": "+str(e)
finally:
 if exit_code!=0 and error is None:error="Debuggee exit not successful: "+str(exit_code)
 result={"schemaVersion":"native-observation-1","language":language,"debugger":gdb.VERSION,"steps":steps,"stdout":stdout.read_text(errors="replace")[:10000] if stdout.exists() else "","stdoutTiming":"final-only","exitCode":exit_code,"error":error,"limitations":["No initialized-byte tracking","No allocation or lifetime classification","Address matches are not proof of pointer validity","No unrestricted learner execution"]}
 output.write_text(json.dumps(result))
