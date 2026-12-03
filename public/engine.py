"""Original educational trace engine. Restricted Python subset, not a security sandbox."""
import ast
import builtins
import contextlib
import io
import itertools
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
    def read_input(prompt=''):
        print(prompt,end=''); return next(remaining)
    env={'__builtins__':dict(SAFE,input=read_input)}
    def snapshot(frame,event):
        if len(snapshots)>=limit: raise Limit('Execution step limit reached')
        heap={}; frames=[]
        def encode(v,depth=0):
            if type(v) in (type(None),bool,int,float,str): return repr(v)[:400] if not isinstance(v,int) or v.bit_length()<1200 else '<large integer>'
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
            return {'ref':key}
        f=frame
        while f and f.f_code.co_filename==filename:
            frames.append({'name':f.f_code.co_name,'vars':{k:encode(v) for k,v in list(f.f_locals.items())[:80] if not k.startswith('_')}}); f=f.f_back
        snapshots.append({'line':frame.f_lineno,'event':event,'frames':frames[::-1],'heap':heap,'stdout':out.getvalue()[:10000]})
    def trace(frame,event,arg):
        if frame.f_code.co_filename!=filename: return None
        if event in ('line','call','return','exception'): snapshot(frame,event)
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
    return {'steps':snapshots,'error':error,'stdout':out.getvalue()[:10000]}
