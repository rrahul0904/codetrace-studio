import com.sun.jdi.*;
import com.sun.jdi.connect.*;
import com.sun.jdi.event.*;
import com.sun.jdi.request.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.*;
import java.util.concurrent.TimeUnit;

/** Trusted, local fixture debugger. NOT a sandbox or learner execution endpoint. */
public final class TraceFixture {
 static final int STEP_LIMIT=350, OBJECT_LIMIT=150, FIELD_LIMIT=40, OUTPUT_LIMIT=10000;
 static final Map<Long,String> objectIds=new HashMap<>();
 static final List<Map<String,Object>> steps=new ArrayList<>();
 static final List<String> stackKeys=new ArrayList<>(), stackIds=new ArrayList<>();
 static int frameCount=0;
 static boolean isLearner(ReferenceType t){String n=t.name();return n.equals("Main")||n.startsWith("Main$");}
 static Map<String,Object> m(Object... pairs){Map<String,Object> out=new LinkedHashMap<>();for(int i=0;i<pairs.length;i+=2)out.put((String)pairs[i],pairs[i+1]);return out;}
 static String q(String s){StringBuilder b=new StringBuilder("\"");for(int i=0;i<s.length();i++){char c=s.charAt(i);switch(c){case '"':b.append("\\\"");break;case '\\':b.append("\\\\");break;case '\n':b.append("\\n");break;case '\r':b.append("\\r");break;case '\t':b.append("\\t");break;default:if(c<32||Character.isSurrogate(c))b.append(String.format("\\u%04x",(int)c));else b.append(c);}}return b.append('"').toString();}
 static String json(Object x){if(x==null)return "null";if(x instanceof String s)return q(s);if(x instanceof Number||x instanceof Boolean)return x.toString();if(x instanceof Map<?,?> mm){List<String> p=new ArrayList<>();mm.forEach((k,v)->p.add(q(k.toString())+":"+json(v)));return "{"+String.join(",",p)+"}";}if(x instanceof Iterable<?> a){List<String> p=new ArrayList<>();for(Object v:a)p.add(json(v));return "["+String.join(",",p)+"]";}throw new IllegalArgumentException("Not JSON: "+x.getClass());}
 static String trim(String s,int limit){return s.length()>limit?s.substring(0,limit):s;}
 static final class Capture {
  final Map<String,Object> heap=new LinkedHashMap<>();boolean truncated=false;
  Object encodeClass(ReferenceType t,int depth){
   if(!isLearner(t))return "<library class>";
   String id=objectIds.computeIfAbsent(t.classObject().uniqueID(),k->"o"+(objectIds.size()+1));
   if(heap.containsKey(id))return m("ref",id);
   if(depth>=6||heap.size()>=OBJECT_LIMIT){truncated=true;return "<class limit>";}
   List<Object> items=new ArrayList<>();
   Map<String,Object> node=m("type","class","name",t.name(),"items",items,"length",0,"baseRefs",new ArrayList<>());
   heap.put(id,node);
   List<Field> fields=t.fields().stream().filter(f->f.isStatic()&&!f.isSynthetic()).toList();
   node.put("length",fields.size());
   if(fields.size()>FIELD_LIMIT){node.put("truncated",true);truncated=true;}
   for(Field f:fields.subList(0,Math.min(FIELD_LIMIT,fields.size()))){
    Object value;
    try{value=encode(t.getValue(f),depth+1);}catch(Exception e){value="<unavailable>";truncated=true;}
    items.add(Arrays.asList(f.name(),value));
   }
   if(t instanceof ClassType ct&&ct.superclass()!=null&&isLearner(ct.superclass()))node.put("baseRefs",List.of(encodeClass(ct.superclass(),depth+1)));
   return m("ref",id);
  }
  static final Set<String> BOXES=Set.of("java.lang.Boolean","java.lang.Byte","java.lang.Short","java.lang.Integer","java.lang.Long","java.lang.Character","java.lang.Float","java.lang.Double");
  Value field(ObjectReference o,String name){
   Field f=o.referenceType().fieldByName(name);
   if(f==null)throw new IllegalStateException("Missing layout field "+name);
   return o.getValue(f);
  }
  int count(ObjectReference o,String name){
   int n=((IntegerValue)field(o,name)).value();
   if(n<0||n>100000000)throw new IllegalStateException("Invalid collection size");
   return n;
  }
  void mark(Map<String,Object> node){node.put("truncated",true);truncated=true;}
  void readList(ObjectReference o,Map<String,Object> node,List<Object> items,int depth,boolean linked){
   int n=count(o,"size");node.put("type","list");node.put("length",n);
   int max=Math.min(n,FIELD_LIMIT);
   if(linked){
    Value p=field(o,"first");Set<Long> seen=new HashSet<>();
    while(items.size()<max&&p instanceof ObjectReference entry&&seen.add(entry.uniqueID())){
     items.add(encode(field(entry,"item"),depth+1));p=field(entry,"next");
    }
   }else{
    ArrayReference arr=(ArrayReference)field(o,"elementData");
    for(Value v:arr.getValues(0,Math.min(max,arr.length())))items.add(encode(v,depth+1));
   }
   if(items.size()!=n)mark(node);
  }
  void readMap(ObjectReference o,Map<String,Object> node,List<Object> items,int depth,boolean set,boolean ordered){
   int n=count(o,"size");node.put("type",set?"set":"map");node.put("length",n);
   int max=Math.min(n,FIELD_LIMIT);
   Set<Long> seen=new HashSet<>();
   if(ordered){
    Value p=field(o,"head");
    while(items.size()<max&&p instanceof ObjectReference e&&seen.add(e.uniqueID())){
     Object key=encode(field(e,"key"),depth+1);
     items.add(set?key:Arrays.asList(key,encode(field(e,"value"),depth+1)));
     p=field(e,"after");
    }
   }else{
    Value table=field(o,"table");
    if(table instanceof ArrayReference arr){
     // Bound inspection of backing capacity as well as visible entries.
     int slots=Math.min(arr.length(),4096);
     for(Value p:arr.getValues(0,slots)){
      while(items.size()<max&&p instanceof ObjectReference e&&seen.add(e.uniqueID())){
       Object key=encode(field(e,"key"),depth+1);
       items.add(set?key:Arrays.asList(key,encode(field(e,"value"),depth+1)));
       p=field(e,"next");
      }
      if(items.size()>=max)break;
     }
    }
   }
   if(items.size()!=n)mark(node);
  }
  boolean readLibrary(ObjectReference o,Map<String,Object> node,List<Object> items,int depth){
   String name=o.referenceType().name();
   try{
    if(o instanceof StringReference sr){String t=sr.value();node.put("type","string");node.put("length",1);items.add(Arrays.asList("value",q(trim(t,390))));if(t.length()>390)mark(node);return true;}
    if(BOXES.contains(name)){node.put("type","boxed");node.put("length",1);items.add(Arrays.asList("value",encode(field(o,"value"),depth+1)));return true;}
    if(name.equals("java.util.ArrayList")||name.equals("java.util.LinkedList")){readList(o,node,items,depth,name.endsWith("LinkedList"));return true;}
    if(name.equals("java.util.HashMap")||name.equals("java.util.LinkedHashMap")){readMap(o,node,items,depth,false,name.endsWith("LinkedHashMap"));return true;}
    if(name.equals("java.util.HashSet")||name.equals("java.util.LinkedHashSet")){ObjectReference map=(ObjectReference)field(o,"map");readMap(map,node,items,depth,true,map.referenceType().name().equals("java.util.LinkedHashMap"));return true;}
   }catch(Exception e){items.clear();node.put("type","instance");node.put("length",0);node.put("opaque",true);node.put("layoutUnavailable",true);mark(node);return true;}
   return false;
  }
  Object encode(Value v,int depth){
   if(v==null)return "null";
   if(v instanceof PrimitiveValue)return v.toString();
   if(!(v instanceof ObjectReference o))return "<unavailable>";
   String id=objectIds.computeIfAbsent(o.uniqueID(),k->"o"+(objectIds.size()+1));
   if(heap.containsKey(id))return m("ref",id);
   if(depth>=6||heap.size()>=OBJECT_LIMIT){truncated=true;return "<object limit>";}
   List<Object> items=new ArrayList<>();Map<String,Object> node=m("type",o instanceof ArrayReference?"array":"instance","name",o.referenceType().name(),"items",items,"length",0);heap.put(id,node);
   if(o instanceof ArrayReference arr){node.put("length",arr.length());if(arr.length()>FIELD_LIMIT)mark(node);for(Value el:arr.getValues(0,Math.min(FIELD_LIMIT,arr.length())))items.add(encode(el,depth+1));}
   else if(isLearner(o.referenceType())){node.put("classRef",encodeClass(o.referenceType(),depth+1));List<Field> fields=o.referenceType().allFields().stream().filter(f->!f.isStatic()&&!f.isSynthetic()).toList();node.put("length",fields.size());if(fields.size()>FIELD_LIMIT)truncated=true;
    for(Field f:fields.subList(0,Math.min(FIELD_LIMIT,fields.size()))){Object val;try{val=encode(o.getValue(f),depth+1);}catch(ObjectCollectedException ex){truncated=true;val="<collected>";}items.add(Arrays.asList(f.declaringType().name()+"."+f.name(),val));}}
   else if(!readLibrary(o,node,items,depth)){node.put("opaque",true);mark(node);}
   return m("ref",id);
  }
  Object typed(Value v){Object a=encode(v,0);if(a instanceof Map<?,?> mm)return m("type",v.type().name(),"ref",mm.get("ref"));if(v==null)return m("type","null","value",null);if(v instanceof BooleanValue b)return m("type","boolean","value",b.value());if(v instanceof IntegerValue i)return m("type","int","value",i.value());if(v instanceof LongValue l)return m("type","long","value",Long.toString(l.value()));if(v instanceof StringReference sr)return m("type","string","value",trim(sr.value(),400));return m("type",v.type().name(),"display",a);}
 }
 static void edge(Object value,String from,String label,Map<String,Object> heap,List<Object> edges){if(value instanceof Map<?,?> mm&&mm.get("ref") instanceof String id&&heap.containsKey(id))edges.add(m("source",from,"target",id,"kind","reference","label",label));else if(value instanceof List<?> a)for(int i=0;i<a.size();i++)edge(a.get(i),from,label+"."+i,heap,edges);}
 static Map<String,Object> captureOutput(VirtualMachine vm){
  try{
   List<ReferenceType> ts=vm.classesByName("TraceLauncher");
   if(ts.size()!=1)return m("stdout",null,"stdoutComplete",false);
   ReferenceType t=ts.get(0);
   int length=((IntegerValue)t.getValue(t.fieldByName("length"))).value();
   boolean clipped=((BooleanValue)t.getValue(t.fieldByName("truncated"))).value();
   ArrayReference bytes=(ArrayReference)t.getValue(t.fieldByName("captured"));
   if(length<0||length>OUTPUT_LIMIT||length>bytes.length())return m("stdout",null,"stdoutComplete",false);
   byte[] copy=new byte[length];List<Value> values=bytes.getValues(0,length);
   for(int i=0;i<length;i++)copy[i]=((ByteValue)values.get(i)).value();
   return m("stdout",new String(copy,StandardCharsets.UTF_8),"stdoutComplete",!clipped);
  }catch(Exception e){return m("stdout",null,"stdoutComplete",false);}
 }
 static Integer captureInputCursor(VirtualMachine vm){
  try{
   List<ReferenceType> ts=vm.classesByName("TraceLauncher");if(ts.size()!=1)return null;
   ReferenceType t=ts.get(0);return ((IntegerValue)t.getValue(t.fieldByName("stdinBytesRead"))).value();
  }catch(Exception e){return null;}
 }
 static Map<String,Object> exceptionInfo(ExceptionEvent e){
  ObjectReference ex=e.exception();String msg="";
  try{Field f=ex.referenceType().fieldByName("detailMessage");if(f!=null&&ex.getValue(f) instanceof StringReference sr)msg=trim(sr.value(),400);}catch(Exception ignored){}
  return m("type",ex.referenceType().name(),"message",msg,"caught",e.catchLocation()!=null);
 }
 static void snapshot(LocatableEvent event,String kind,Value returnValue,boolean hasReturn)throws IncompatibleThreadStateException{
  Capture c=new Capture();List<StackFrame> frames=new ArrayList<>(event.thread().frames().stream().filter(f->isLearner(f.location().declaringType())).toList());Collections.reverse(frames);
  List<String> keys=frames.stream().map(f->f.location().declaringType().name()+"."+f.location().method().name()+f.location().method().signature()).toList();
  int common=0;while(common<keys.size()&&common<stackKeys.size()&&keys.get(common).equals(stackKeys.get(common)))common++;
  while(stackKeys.size()>common){stackKeys.removeLast();stackIds.removeLast();}
  for(int i=common;i<keys.size();i++){stackKeys.add(keys.get(i));stackIds.add("f"+(++frameCount));}
  List<Object> out=new ArrayList<>(),refs=new ArrayList<>();
  for(int i=0;i<frames.size();i++){
   StackFrame f=frames.get(i);String id=stackIds.get(i);Map<String,Object> vars=new LinkedHashMap<>(),typed=new LinkedHashMap<>();
   if(f.thisObject()!=null){vars.put("this",c.encode(f.thisObject(),0));typed.put("this",c.typed(f.thisObject()));}
   Object declaring=c.encodeClass(f.location().declaringType(),0);
   vars.put("[class]",declaring);typed.put("[class]",m("type","class","display",declaring));
   try{for(LocalVariable v:f.visibleVariables()){if(vars.size()>=80){c.truncated=true;break;}Value x=f.getValue(v);vars.put(v.name(),c.encode(x,0));typed.put(v.name(),c.typed(x));}}
   catch(AbsentInformationException ex){c.truncated=true;}
   String caller=i==0?null:stackIds.get(i-1);out.add(m("id",id,"name",f.location().declaringType().name()+"."+f.location().method().name(),"scopeKind","local","callerId",caller,"vars",vars,"typedVars",typed,"freeVariables",List.of(),"cellVariables",List.of()));
   vars.forEach((k,v)->edge(v,id,k,c.heap,refs));if(caller!=null)refs.add(m("source",id,"target",caller,"kind","caller","label","caller"));
  }
  Object rv=hasReturn?c.typed(returnValue):null;
  if(rv!=null&&!stackIds.isEmpty())edge(rv,stackIds.getLast(),"returnValue",c.heap,refs);
  for(var entry:c.heap.entrySet()){Map<?,?> o=(Map<?,?>)entry.getValue();List<?> items=(List<?>)o.get("items");for(int i=0;i<items.size();i++)edge(items.get(i),entry.getKey(),Integer.toString(i),c.heap,refs);edge(o.get("classRef"),entry.getKey(),"class",c.heap,refs);if(o.get("baseRefs") instanceof List<?> bases)for(int i=0;i<bases.size();i++)edge(bases.get(i),entry.getKey(),"base "+i,c.heap,refs);}
  Map<String,Object> record=m("schemaVersion","1.0","language","java","runtimeVersion",event.virtualMachine().version(),"step",steps.size()+1,"line",Math.max(1,event.location().lineNumber()),"previousLine",steps.isEmpty()?null:steps.getLast().get("line"),"event",kind,"frames",out,"heap",c.heap,"cells",m(),"references",refs,"stdout",null,"stdoutComplete",false,"stdinCursor",0,"truncated",c.truncated,"visibilityComplete",!c.truncated,"changes",m());
  record.putAll(captureOutput(event.virtualMachine()));
  record.put("stdinBytesRead",captureInputCursor(event.virtualMachine()));
  if(event instanceof ExceptionEvent e)record.put("exception",exceptionInfo(e));
  if(rv!=null)record.put("returnValue",rv);steps.add(record);
  if(kind.equals("return")&&!stackIds.isEmpty()){stackIds.removeLast();stackKeys.removeLast();}
 }
 static final class Drain extends Thread {
  final InputStream in;final ByteArrayOutputStream bytes=new ByteArrayOutputStream();volatile boolean truncated=false;
  Drain(InputStream in){this.in=in;setDaemon(true);}
  public void run(){byte[] b=new byte[1024];try{for(int n;(n=in.read(b))!=-1;){int keep=Math.min(n,Math.max(0,OUTPUT_LIMIT-bytes.size()));if(keep>0)bytes.write(b,0,keep);if(keep<n)truncated=true;}}catch(IOException ignored){}}
  String value(){return bytes.toString(StandardCharsets.UTF_8);}
 }
 public static void main(String[] args)throws Exception{
  if(args.length!=1)throw new IllegalArgumentException("Trusted compiled fixture directory required");
  byte[] input=System.in.readNBytes(4097);if(input.length>4096)throw new IllegalArgumentException("Input byte limit");
  Path cp=Path.of(args[0]).toAbsolutePath().normalize();if(cp.toString().contains("\"")||cp.toString().contains("\n"))throw new IllegalArgumentException("Invalid path");
  LaunchingConnector connector=Bootstrap.virtualMachineManager().defaultConnector();var a=connector.defaultArguments();a.get("main").setValue("TraceLauncher");a.get("options").setValue("-Xmx64m -cp \""+cp+"\"");a.get("suspend").setValue("true");
  VirtualMachine vm=connector.launch(a);Process proc=vm.process();Drain stdout=new Drain(proc.getInputStream()),stderr=new Drain(proc.getErrorStream());stdout.start();stderr.start();String error=null;String version=vm.version();
  try{
   try(OutputStream in=proc.getOutputStream()){in.write(input);in.flush();}
   EventRequestManager rm=vm.eventRequestManager();ClassPrepareRequest prepare=rm.createClassPrepareRequest();prepare.addClassFilter("Main*");prepare.setSuspendPolicy(EventRequest.SUSPEND_ALL);prepare.enable();
   MethodEntryRequest entry=rm.createMethodEntryRequest();entry.addClassFilter("Main*");entry.setSuspendPolicy(EventRequest.SUSPEND_ALL);entry.enable();
   MethodExitRequest exit=rm.createMethodExitRequest();exit.addClassFilter("Main*");exit.setSuspendPolicy(EventRequest.SUSPEND_ALL);exit.enable();
   ExceptionRequest exception=rm.createExceptionRequest(null,true,true);exception.addClassFilter("Main*");exception.setSuspendPolicy(EventRequest.SUSPEND_ALL);exception.enable();
   long deadline=System.nanoTime()+TimeUnit.SECONDS.toNanos(12);boolean done=false;
   while(!done){
    if(System.nanoTime()>deadline){error="Debugger deadline";break;}
    EventSet set=vm.eventQueue().remove(250);if(set==null)continue;
    for(Event ev:set){
     if(ev instanceof ClassPrepareEvent p&&isLearner(p.referenceType())){
      try{Set<Location> seen=new HashSet<>();for(Location loc:p.referenceType().allLineLocations()){if(loc.lineNumber()<1||!seen.add(loc))continue;BreakpointRequest bp=rm.createBreakpointRequest(loc);bp.setSuspendPolicy(EventRequest.SUSPEND_ALL);bp.enable();}}
      catch(AbsentInformationException ignored){}
     }else if(ev instanceof VMDeathEvent||ev instanceof VMDisconnectEvent){done=true;}
     else if(ev instanceof LocatableEvent loc&&isLearner(loc.location().declaringType())){
      if(steps.size()>=STEP_LIMIT){error="Step budget";done=true;break;}
      if(ev instanceof MethodEntryEvent)snapshot(loc,"call",null,false);
      else if(ev instanceof MethodExitEvent e)snapshot(loc,"return",vm.canGetMethodReturnValues()?e.returnValue():null,vm.canGetMethodReturnValues());
      else if(ev instanceof ExceptionEvent)snapshot(loc,"exception",null,false);
      else if(ev instanceof BreakpointEvent)snapshot(loc,"line",null,false);
     }
    }
    if(!done)set.resume();
   }
  }catch(VMDisconnectedException ignored){}catch(Exception ex){error=ex.getClass().getSimpleName()+": "+ex.getMessage();}
  finally{try{vm.dispose();}catch(Exception ignored){}if(!proc.waitFor(3,TimeUnit.SECONDS)){proc.destroyForcibly();proc.waitFor(3,TimeUnit.SECONDS);if(error==null)error="Process did not exit";}stdout.join(1000);stderr.join(1000);}
  int code=proc.isAlive()?-1:proc.exitValue();if(code!=0&&error==null)error="Debuggee exited "+code;
  System.out.println(json(m("schemaVersion","1.0","language","java","runtimeVersion",version,"steps",steps,"stdout",stdout.value(),"stderr",stderr.value(),"exitCode",code,"error",error,"outputTruncated",stdout.truncated||stderr.truncated,"stdoutTiming","debuggee-captured at each debugger event; final process output separate")));
 }
}
