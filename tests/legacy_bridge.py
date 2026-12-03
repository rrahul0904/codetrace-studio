"""Convert the supported trace subset for the historical renderer evaluation.
No source execution, no inferred lexical parent links, and no arbitrary HTML fields.
Not a production renderer integration; unsupported objects fail explicitly.
"""
import ast, math
def to_upstream(code,result):
 if result.get('error'): raise ValueError('Cannot convert failed execution')
 def number(ref):
  if not isinstance(ref,str) or not ref.startswith(('o','f')) or not ref[1:].isdigit(): raise ValueError('Invalid identity')
  return int(ref[1:])
 def scalar(v):
  if isinstance(v,dict) and 'ref' in v: return ['REF',number(v['ref'])]
  if not isinstance(v,str): raise ValueError('Unsupported value')
  if v in ('inf','-inf','nan'): return ['SPECIAL_FLOAT',{'inf':'Infinity','-inf':'-Infinity','nan':'NaN'}[v]]
  try: x=ast.literal_eval(v)
  except (ValueError,SyntaxError): return v
  if type(x) in (str,int,float,bool,type(None)):
   if type(x) is int and abs(x)>9007199254740991: raise ValueError('Large integer not supported by legacy bridge')
   return x
  raise ValueError('Unsupported primitive')
 def typed(v):
  if 'ref' in v: return ['REF',number(v['ref'])]
  if v['type'] in ('null','boolean','integer','float','string'):
   x=v['value']
   if v['type']=='integer' and type(x) is not int: raise ValueError('Large integer not supported by legacy bridge')
   if v['type']=='float' and type(x) is str: return scalar(x)
   return x
  return scalar(v['display'])
 trace=[]
 for step in result['steps']:
  if step.get('truncated'): raise ValueError('Truncated trace cannot be converted faithfully')
  if step['event'] not in ('line','call','return'): raise ValueError('Unsupported event')
  heap={}
  for key,obj in step['heap'].items():
   kind=obj['type']; items=obj['items']
   if kind in ('list','tuple','set'): value=[kind.upper()]+[scalar(v) for v in items]
   elif kind=='dict': value=['DICT']+[[scalar(k),scalar(v)] for k,v in items]
   elif kind=='function' and not obj.get('closureCells'): value=['FUNCTION',obj['name'],None]
   else: raise ValueError('Unsupported object: '+kind)
   heap[str(number(key))]=value
  frames=[]; globals_={}
  for f in step['frames']:
   values={k:typed(v) for k,v in f['typedVars'].items()}
   if f['scopeKind']=='global': globals_=values;continue
   fid=number(f['id'])
   if step['event']=='return' and f is step['frames'][-1] and 'returnValue' in step: values['__return__']=typed(step['returnValue'])
   frames.append({'func_name':f['name'],'frame_id':fid,'parent_frame_id_list':[],'encoded_locals':values,'ordered_varnames':list(values),'is_parent':False,'is_zombie':False,'is_highlighted':f is step['frames'][-1],'unique_hash':f['id']})
  trace.append({'line':max(1,step['line']),'event':'step_line' if step['event']=='line' else step['event'],'func_name':step['frames'][-1]['name'],'globals':globals_,'ordered_globals':list(globals_),'stack_to_render':frames,'heap':heap,'stdout':step['stdout']})
 return {'code':code,'trace':trace}
