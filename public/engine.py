"""Original educational trace engine. Restricted Python subset, not a security sandbox."""
import ast
import builtins
import contextlib
import io
import itertools
import math
import sys

ALLOWED = set('Module Expr Assign AugAssign AnnAssign Name Load Store Constant List Tuple Dict Set BinOp UnaryOp BoolOp Compare If IfExp For While Break Continue Pass FunctionDef arguments arg Return Call Attribute Subscript Slice Add Sub Mult Div FloorDiv Mod USub UAdd Not And Or Eq NotEq Lt LtE Gt GtE In NotIn Is IsNot'.split())
METHODS = {'append','extend','pop','insert','remove','clear','reverse','sort','get','keys','values','items','count','index','copy','add','discard'}
SAFE = {name:getattr(builtins,name) for name in ('print','range','len','sum','min','max','abs','int','float','str','bool','list','tuple','dict','set','enumerate','zip','sorted','reversed')}
class Limit(Exception): pass
class BoundedOutput(io.StringIO):
    def write(self, s):
        if self.tell() + len(s) > 10000: raise Limit("Output limit reached")
        return super().write(s)

def run_trace(source, inputs=(), limit=350):
    snapshots=[]; heap_ids={}; retained=[]; out=BoundedOutput(); remaining=iter(inputs); filename='<learner>'; error=None
    frame_ids={}; retained_frames=[]; input_cursor=0
    def read_input(prompt=''):
        nonlocal input_cursor
        print(prompt,end='')
        try: value=next(remaining)
        except StopIteration: raise EOFError('No input remaining') from None
        input_cursor+=1
        return value
    env={'__builtins__':dict(SAFE,input=read_input)}
    def snapshot(frame,event,arg):
        if len(snapshots)>=limit: raise Limit('Execution step limit reached')
        heap={}; frames=[]; truncated=False
        def encode(v,depth=0):
            nonlocal truncated
            if type(v) in (type(None),bool,int,float,str):
                if type(v) is int and v.bit_length()>=1200:
                    truncated=True; return '<large integer>'
                if type(v) is str and len(v)>390:
                    truncated=True; return repr(v[:390])[:400]
                return repr(v)[:400]
            if type(v) not in (list,tuple,dict,set): return '<function>' if callable(v) else '<value>'
            ident=id(v)
            if ident not in heap_ids: heap_ids[ident]=f'o{len(heap_ids)+1}'; retained.append(v)
            key=heap_ids[ident]
            if key not in heap:
                heap[key]={'type':type(v).__name__,'items':[]}
                if depth<5:
                    if type(v) is dict: heap[key]['items']=[[encode(k,depth+1),encode(w,depth+1)] for k,w in itertools.islice(v.items(),40)]
                    else: heap[key]['items']=[encode(x,depth+1) for x in itertools.islice(v,40)]
                heap[key]['length']=len(v)
                if len(v)>40 or (depth>=5 and len(v)):
                    heap[key]['truncated']=True; truncated=True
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
            frames.append({'id':frame_ids[id(f)],'name':f.f_code.co_name,'vars':{k:encode(v) for k,v in visible},'typedVars':{k:typed(v) for k,v in visible}})
            f=f.f_back
        entry={'schemaVersion':'1.0','language':'python','runtimeVersion':'.'.join(map(str,sys.version_info[:3])),'step':len(snapshots)+1,'line':frame.f_lineno,'previousLine':snapshots[-1]['line'] if snapshots else None,'event':event,'frames':frames[::-1],'heap':heap,'stdout':out.getvalue()[:10000],'stdinCursor':input_cursor}
        if event=='return': entry['returnValue']=typed(arg)
        if event=='exception': entry['exception']={'type':arg[0].__name__,'message':str(arg[1])[:400]}
        entry['truncated']=truncated
        snapshots.append(entry)
    def trace(frame,event,arg):
        if frame.f_code.co_filename!=filename: return None
        if event in ('line','call','return','exception'): snapshot(frame,event,arg)
        return trace
    try:
        if len(source)>12000: raise ValueError('Source limit is 12000 characters')
        tree=ast.parse(source)
        funcs={n.name for n in ast.walk(tree) if isinstance(n,ast.FunctionDef)}
        for n in ast.walk(tree):
            if type(n).__name__ not in ALLOWED: raise ValueError('Unsupported syntax: '+type(n).__name__)
            if isinstance(n,(ast.Name,ast.arg,ast.FunctionDef)) and (getattr(n,'id',getattr(n,'arg',getattr(n,'name',''))).startswith('_')): raise ValueError('Private names are not supported')
            if isinstance(n,ast.Attribute) and n.attr not in METHODS: raise ValueError('Unsupported attribute: '+n.attr)
            if isinstance(n,ast.Call) and not ((isinstance(n.func,ast.Name) and n.func.id in set(SAFE)|funcs|{'input'}) or (isinstance(n.func,ast.Attribute) and n.func.attr in METHODS)): raise ValueError('Unsupported call')
        old=sys.gettrace()
        with contextlib.redirect_stdout(out):
            try: sys.settrace(trace); exec(compile(tree,filename,'exec'),env,env)
            finally: sys.settrace(old)
    except Exception as exc: error=f'{type(exc).__name__}: {exc}'
    return {'schemaVersion':'1.0','language':'python','steps':snapshots,'error':error,'stdout':out.getvalue()[:10000],'stdinCursor':input_cursor}
