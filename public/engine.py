"""Original educational trace engine. Restricted Python subset, not a security sandbox."""
import ast
import builtins
import contextlib
import io
import itertools
import math
import dis
import types
import sys

ALLOWED = set('Module Expr Assign AugAssign AnnAssign Name Load Store Constant List Tuple Dict Set BinOp UnaryOp BoolOp Compare If IfExp For While Break Continue Pass FunctionDef arguments arg Return Call Attribute Subscript Slice Add Sub Mult Div FloorDiv Mod USub UAdd Not And Or Eq NotEq Lt LtE Gt GtE In NotIn Is IsNot ClassDef Try ExceptHandler Raise Global Nonlocal Lambda ListComp SetComp DictComp GeneratorExp comprehension FormattedValue JoinedStr Pow keyword Yield YieldFrom With withitem Import ImportFrom alias Starred Delete Del Assert BitAnd BitOr BitXor LShift RShift Invert'.split())
METHODS = {'append','extend','pop','insert','remove','clear','reverse','sort','get','keys','values','items','count','index','copy','add','discard'}
SAFE = {name:getattr(builtins,name) for name in ('print','range','len','sum','min','max','abs','int','float','str','bool','list','tuple','dict','set','enumerate','zip','sorted','reversed')}
# Educational allowlist; not a security boundary. Never execute this engine on a trusted server.
MATH_NAMES = frozenset('sqrt sin cos tan asin acos atan atan2 floor ceil trunc fabs factorial gcd lcm log log2 log10 exp isfinite isinf isnan pi e tau inf nan hypot degrees radians isclose comb perm prod fsum'.split())
SPECIAL_METHODS = frozenset(('__init__','__enter__','__exit__'))
ERRORS = {n:getattr(builtins,n) for n in ('Exception','ArithmeticError','ZeroDivisionError','ValueError','TypeError','IndexError','KeyError','NameError','RuntimeError','EOFError','AssertionError','StopIteration','OverflowError','AttributeError')}
SAFE.update(ERRORS)
SAFE.update({n:getattr(builtins,n) for n in ('all','any','round','next','iter','filter','map','pow','repr','divmod')})
class Limit(BaseException): pass
def restricted_import(name, globals=None, locals=None, fromlist=(), level=0):
    if level or name!='math' or any(x not in MATH_NAMES for x in (fromlist or ())):
        raise ImportError('Only approved math functions are available')
    return math
def validate(tree):
    fields=set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Attribute) and isinstance(n.ctx,ast.Store) and isinstance(n.value,ast.Name) and n.value.id=='self':
            fields.add(n.attr)
        if isinstance(n, ast.FunctionDef) and not n.name.startswith('_'):
            fields.add(n.name)
    allowed_attrs=METHODS | MATH_NAMES | fields
    forbidden_prefixes=('f_','gi_','cr_','ag_','tb_','co_','im_')
    for n in ast.walk(tree):
        if type(n).__name__ not in ALLOWED: raise ValueError('Unsupported syntax: '+type(n).__name__)
        if isinstance(n,(ast.Name,ast.arg,ast.ClassDef)):
            name=getattr(n,'id',getattr(n,'arg',getattr(n,'name','')))
            if name.startswith('_'): raise ValueError('Private names are not supported')
        if isinstance(n,ast.FunctionDef):
            if n.name.startswith('_') and n.name not in SPECIAL_METHODS: raise ValueError('Private function names are not supported')
            if n.decorator_list: raise ValueError('Decorators are not supported')
        if isinstance(n,ast.ClassDef):
            if n.decorator_list or n.keywords or any(not isinstance(b,ast.Name) for b in n.bases):
                raise ValueError('Only simple class definitions are supported')
        if isinstance(n,ast.Attribute):
            if n.attr.startswith('_') or n.attr.startswith(forbidden_prefixes) or n.attr not in allowed_attrs:
                raise ValueError('Unsupported attribute: '+n.attr)
        if isinstance(n,ast.Import):
            if any(a.name!='math' or (a.asname or '').startswith('_') for a in n.names):
                raise ValueError('Unsupported import: only math is supported')
        if isinstance(n,ast.ImportFrom):
            if n.level or n.module!='math' or any(a.name not in MATH_NAMES or (a.asname or '').startswith('_') for a in n.names):
                raise ValueError('Unsupported import: only approved math functions are supported')
        if isinstance(n,ast.ExceptHandler) and n.type is None: raise ValueError('Bare except is not supported; specify an exception type')
        if isinstance(n,(ast.Global,ast.Nonlocal)) and any(x.startswith('_') for x in n.names):
            raise ValueError('Private scope names are not supported')
        if isinstance(n,ast.Call) and any(k.arg is None for k in n.keywords):
            raise ValueError('Dynamic keyword expansion is not supported')

class BoundedOutput(io.StringIO):
    def write(self, s):
        if self.tell() + len(s) > 10000: raise Limit("Output limit reached")
        return super().write(s)

def attach_graph(entry, previous):
    """Observed references and adjacent snapshot differences, not a GC/lifetime oracle."""
    edges=[]
    def add(source,target,kind,label):
        edges.append({'source':source,'target':target,'kind':kind,'label':label})
    def refs(value,source,label):
        if isinstance(value,dict) and value.get('ref') in entry['heap']:
            add(source,value['ref'],'reference',label)
        elif isinstance(value,list):
            for i,v in enumerate(value): refs(v,source,label+'.'+str(i))
    for frame in entry['frames']:
        for name,value in frame['vars'].items(): refs(value,frame['id'],name)
        if frame.get('callerId'): add(frame['id'],frame['callerId'],'caller','caller')
    for oid,obj in entry['heap'].items():
        for i,value in enumerate(obj['items']):
            refs(value,oid,str(i))
        refs(obj.get('classRef'),oid,'class')
        for i,value in enumerate(obj.get('baseRefs',[])): refs(value,oid,'base '+str(i))
        for cell in obj.get('closureCells',[]):
            if cell['id'] in entry['cells']: add(oid,cell['id'],'closure',cell['name'])
    for cid,cell in entry['cells'].items(): refs(cell['value'],cid,'cell value')
    # Return/yield references are visible on the current frame.
    if entry['frames']:
        for field in ('returnValue','yieldValue'):
            refs(entry.get(field),entry['frames'][-1]['id'],field)
    entry['references']=edges
    old=previous or {'frames':[],'heap':{},'cells':{}}
    old_frames={f['id']:f for f in old['frames']}
    changes=[]
    for frame in entry['frames']:
        before=old_frames.get(frame['id'],{}).get('typedVars',{})
        after=frame['typedVars']
        for name in sorted(set(before)|set(after)):
            if name not in before: kind='added'
            elif name not in after: kind='removed'
            elif before[name]!=after[name]: kind='changed'
            else: continue
            changes.append({'frameId':frame['id'],'name':name,'kind':kind})
    entry['changes']={'variables':changes,
        'objectsAppeared':sorted(set(entry['heap'])-set(old['heap'])),
        'objectsDisappeared':sorted(set(old['heap'])-set(entry['heap'])),
        'objectsChanged':sorted(k for k in set(entry['heap'])&set(old['heap']) if entry['heap'][k]!=old['heap'][k]),
        'framesEntered':sorted(set(f['id'] for f in entry['frames'])-set(old_frames)),
        'framesExited':sorted(set(old_frames)-set(f['id'] for f in entry['frames']))}
    entry['visibilityComplete']=not entry['truncated'] and not old.get('truncated',False)

def run_trace(source, inputs=(), limit=350):
    snapshots=[]; heap_ids={}; retained=[]; out=BoundedOutput(); remaining=iter(inputs); filename='<learner>'; error=None
    frame_ids={}; retained_frames=[]; input_cursor=0; cell_ids={}; retained_cells=[]; pending_input=None
    def read_input(prompt=''):
        nonlocal input_cursor, pending_input
        print(prompt,end='')
        try: value=next(remaining)
        except StopIteration:
            pending_input={'prompt':str(prompt)[:1000],'index':input_cursor}
            raise EOFError('No input remaining') from None
        pending_input=None
        input_cursor+=1
        return value
    env={'__builtins__':dict(SAFE,input=read_input,__build_class__=builtins.__build_class__,__import__=restricted_import),'__name__':'__learner__'}
    def snapshot(frame,event,arg):
        if len(snapshots)>=limit: raise Limit('Execution step limit reached')
        heap={}; frames=[]; cells={}; truncated=False
        def encode(v,depth=0):
            nonlocal truncated
            if type(v) in (type(None),bool,int,float,str):
                if type(v) is int and v.bit_length()>=1200:
                    truncated=True; return '<large integer>'
                if type(v) is str and len(v)>390:
                    truncated=True; return repr(v[:390])[:400]
                return repr(v)[:400]
            kind=type(v)
            learner_class=isinstance(v,type) and getattr(v,'__module__',None)=='__learner__'
            learner_instance=not isinstance(v,type) and getattr(kind,'__module__',None)=='__learner__'
            if kind not in (list,tuple,dict,set,types.FunctionType,types.GeneratorType) and not learner_class and not learner_instance:
                return '<function>' if callable(v) else '<'+kind.__name__+'>'
            ident=id(v)
            if ident not in heap_ids: heap_ids[ident]=f'o{len(heap_ids)+1}'; retained.append(v)
            key=heap_ids[ident]
            if key not in heap:
                if len(heap)>=150:
                    truncated=True; return '<object limit>'
                node={'type':kind.__name__,'items':[]}
                heap[key]=node
                pairs=None
                if kind is types.FunctionType:
                    node['type']='function'; node['name']=v.__name__
                    pairs=[]; node['closureCells']=[]
                    for name,cell in zip(v.__code__.co_freevars,v.__closure__ or ()):
                        try: value=cell.cell_contents
                        except ValueError: continue
                        pairs.append((name,value))
                        if depth>=5 or len(cells)>=100:
                            truncated=True; continue
                        if id(cell) not in cell_ids:
                            cell_ids[id(cell)]=f'c{len(cell_ids)+1}'; retained_cells.append(cell)
                        cid=cell_ids[id(cell)]
                        node['closureCells'].append({'name':name,'id':cid})
                        if cid not in cells:
                            cells[cid]={'value':'<pending>'}
                            cells[cid]['value']=encode(value,depth+1)
                elif kind is types.GeneratorType:
                    node['type']='generator'; node['name']=v.__name__
                    node['state']='closed' if v.gi_frame is None else ('running' if v.gi_running else 'suspended or created')
                    pairs=[] if v.gi_frame is None else [(k,w) for k,w in v.gi_frame.f_locals.items() if not k.startswith('_')]
                elif learner_class:
                    node['type']='class'; node['name']=v.__name__
                    pairs=[(k,w) for k,w in vars(v).items() if not k.startswith('_')]
                    node['bases']=[b.__name__ for b in v.__bases__]
                    if depth<5: node['baseRefs']=[encode(b,depth+1) for b in v.__bases__ if getattr(b,'__module__',None)=='__learner__']
                elif learner_instance:
                    node['type']='instance'; node['name']=kind.__name__
                    pairs=[(k,w) for k,w in vars(v).items() if not k.startswith('_')]
                    if depth<5: node['classRef']=encode(kind,depth+1)
                elif kind is dict:
                    pairs=list(itertools.islice(v.items(),40))
                size=len(v) if kind in (list,tuple,dict,set) else len(pairs or ())
                node['length']=size
                if depth<5:
                    if pairs is not None:
                        node['items']=[[encode(k,depth+1) if kind is dict else k,encode(w,depth+1)] for k,w in itertools.islice(pairs,40)]
                    else: node['items']=[encode(x,depth+1) for x in itertools.islice(v,40)]
                if size>40 or (depth>=5 and size):
                    node['truncated']=True; truncated=True
            return {'ref':key}
        def typed(v):
            legacy=encode(v)
            if isinstance(legacy,dict): return {'type':type(v).__name__,'ref':legacy['ref']}
            if type(v) is type(None): return {'type':'null','value':None}
            if type(v) is bool: return {'type':'boolean','value':v}
            if type(v) is int: return {'type':'integer','value':v if abs(v)<=9007199254740991 else legacy}
            if type(v) is float: return {'type':'float','value':v if math.isfinite(v) else legacy}
            if type(v) is str: return {'type':'string','value':v[:390],'truncated':len(v)>390}
            return {'type':type(v).__name__,'display':legacy}
        f=frame
        while f and f.f_code.co_filename==filename:
            if id(f) not in frame_ids:
                frame_ids[id(f)]=f'f{len(frame_ids)+1}'; retained_frames.append(f)
            visible=[(k,v) for k,v in f.f_locals.items() if not k.startswith('_')]
            if len(visible)>80: truncated=True
            visible=visible[:80]
            frames.append({'id':frame_ids[id(f)],'name':f.f_code.co_name,'vars':{k:encode(v) for k,v in visible},'typedVars':{k:typed(v) for k,v in visible},'scopeKind':'global' if f.f_code.co_name=='<module>' else 'local','freeVariables':list(f.f_code.co_freevars),'cellVariables':list(f.f_code.co_cellvars)})
            f=f.f_back
        for i, item in enumerate(reversed(frames)):
            item['callerId']=frames[len(frames)-i]['id'] if i else None
        entry={'schemaVersion':'1.0','language':'python','runtimeVersion':'.'.join(map(str,sys.version_info[:3])),'step':len(snapshots)+1,'line':frame.f_lineno,'previousLine':snapshots[-1]['line'] if snapshots else None,'event':event,'frames':frames[::-1],'heap':heap,'cells':cells,'stdout':out.getvalue()[:10000],'stdinCursor':input_cursor}
        if event=='return':
            op=dis.opname[frame.f_code.co_code[frame.f_lasti]] if 0<=frame.f_lasti<len(frame.f_code.co_code) else ''
            if op in ('YIELD_VALUE','YIELD_FROM'):
                entry['event']='yield'; entry['yieldValue']=typed(arg)
            else: entry['returnValue']=typed(arg)
        if event=='exception': entry['exception']={'type':arg[0].__name__,'message':str(arg[1])[:400]}
        entry['truncated']=truncated
        attach_graph(entry,snapshots[-1] if snapshots else None)
        snapshots.append(entry)
    def trace(frame,event,arg):
        if frame.f_code.co_filename!=filename: return None
        if event in ('line','call','return','exception'): snapshot(frame,event,arg)
        return trace
    try:
        if len(source)>12000: raise ValueError('Source limit is 12000 characters')
        tree=ast.parse(source)
        validate(tree)
        old=sys.gettrace()
        with contextlib.redirect_stdout(out):
            try: sys.settrace(trace); exec(compile(tree,filename,'exec'),env,env)
            finally: sys.settrace(old)
    except (Exception,Limit) as exc: error=f'{type(exc).__name__}: {exc}'
    return {'schemaVersion':'1.0','language':'python','steps':snapshots,'error':error,'stdout':out.getvalue()[:10000],'stdinCursor':input_cursor,'inputRequest':pending_input if error=='EOFError: No input remaining' else None}
