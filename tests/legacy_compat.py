"""Trusted-fixture evaluation of the original Python Tutor runtime and renderer.
Do not accept arbitrary code, expose this harness as a service, or run it on production.
The historical logger disables its in-process security checks ONLY for these fixed fixtures.
"""
import hashlib, json, pathlib, sys, tempfile, shutil, functools, threading
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright, expect
root=pathlib.Path(__file__).resolve().parents[1]
vendor=root/'third_party/python-tutor'
sys.path.insert(0,str(vendor/'v3'))
from pg_logger import exec_script_str_local
sys.path.insert(0,str(root/'public'))
from engine import run_trace
from legacy_bridge import to_upstream

def verify_sources():
 for name in ('source-manifest.json','dependency-manifest.json','matched-runtime-manifest.json'):
  for item in json.loads((vendor/name).read_text())['files']:
   raw=(root/item['destination']).read_bytes()
   digest=hashlib.sha1(('blob '+str(len(raw))+'\0').encode()+raw).hexdigest()
   assert digest==item['blob'],item['source']

def actual_trace(source, expected):
 result=exec_script_str_local(source,'[]',False,False,lambda code,trace:{'code':code,'trace':trace})
 assert result and result['trace'],result
 for step in result['trace']:
  assert step['event'] not in ('uncaught_exception','instruction_limit_reached','exception'),step
 final=result['trace'][-1]
 assert final['stdout']==expected,(final,expected)
 modern=run_trace(source)
 assert modern['error'] is None,modern['error']
 assert modern['stdout']==final['stdout'],(modern['stdout'],final['stdout'])
 return result

def main():
 verify_sources()
 fixtures=[('alias','a = [1, 2]\nb = a\nb.append(3)\nprint(a)','[1, 2, 3]\n'),('recursion','def fact(n):\n    if n <= 1:\n        return 1\n    return n * fact(n - 1)\nprint(fact(4))','24\n')]
 traces={name:actual_trace(code,expected) for name,code,expected in fixtures}
 for name,code,expected in fixtures:
  traces['modern-'+name]=to_upstream(code,run_trace(code))
 assert traces['alias']['trace'][-1]['globals']['a']==traces['alias']['trace'][-1]['globals']['b']
 assert max(len(s['stack_to_render']) for s in traces['recursion']['trace'])>=4
 print('Original logger compatibility passed: 2 trusted executions, stdout comparison, aliasing, recursion.')
 with tempfile.TemporaryDirectory() as tmp:
  stage=pathlib.Path(tmp)
  for item in json.loads((vendor/'dependency-manifest.json').read_text())['files']:
   target=stage/pathlib.Path(item['source']).relative_to('v3')
   target.parent.mkdir(parents=True,exist_ok=True)
   shutil.copyfile(root/item['destination'],target)
  for f in ('js/pytutor.js','css/pytutor.css'):
   shutil.copyfile(vendor/'v3'/f,stage/f)
  # Instrument the temporary copy only: preserve assertion behavior, report stack.
  renderer=stage/'js/pytutor.js'
  text=renderer.read_text()
  assert "throw 'Assertion Failure';" in text
  renderer.write_text(text.replace("throw 'Assertion Failure';", "throw new Error('Assertion Failure');"))
  (stage/'trace.js').write_text('window.traces='+json.dumps(traces)+';')
  (stage/'index.html').write_text("""<!doctype html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="css/pytutor.css"><link rel="stylesheet" href="js/jquery-ui-1.11.4/jquery-ui.css"><link rel="stylesheet" href="css/jquery.qtip.css">
<script src="js/d3.v2.min.js"></script><script src="js/jquery-1.8.2.min.js"></script><script src="js/jquery.ba-bbq.min.js"></script><script src="js/jquery.ba-dotimeout.min.js"></script><script src="js/jquery.jsPlumb-1.3.10-all-min.js"></script><script src="js/jquery-ui-1.11.4/jquery-ui.min.js"></script><script src="js/jquery.qtip.min.js"></script><script src="js/pytutor.js"></script><script src="trace.js"></script></head><body><div id="viz"></div><script>
window.viz = new ExecutionVisualizer('viz', window.traces[location.hash.slice(1)], {lang:'py3',arrowLines:true,embeddedMode:false,jumpToEnd:false,startingInstruction:0});
</script></body></html>""")
  server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(SimpleHTTPRequestHandler,directory=tmp))
  threading.Thread(target=server.serve_forever,daemon=True).start()
  try:
   with sync_playwright() as p:
    browser=p.chromium.launch()
    for name,code,expected in fixtures+[(('modern-'+name),code,expected) for name,code,expected in fixtures]:
     page=browser.new_page(viewport={'width':1280,'height':900})
     errors=[]
     print('Checking renderer fixture:',name,flush=True)
     page.on('pageerror',lambda e: errors.append(getattr(e,'stack',None) or str(e)))
     page.route('**/*',lambda route:route.continue_() if route.request.url.startswith('http://127.0.0.1:'+str(server.server_port)+'/') else route.abort())
     page.goto('http://127.0.0.1:'+str(server.server_port)+'/#'+name)
     expect(page.locator('#dataViz')).to_be_visible()
     assert not errors,(name,errors)
     assert page.evaluate('window.viz.curTrace.length')>2
     if page.evaluate('window.viz.curInstr')!=0:
      page.locator('#jmpFirstInstr').click()
     assert page.evaluate('window.viz.curInstr')==0
     expect(page.locator('#jmpFirstInstr')).to_be_disabled()
     expect(page.locator('#jmpLastInstr')).to_be_enabled()
     page.locator('#jmpLastInstr').click()
     expect(page.locator('#pyStdout')).to_have_value(expected.strip())
     expect(page.locator('#jmpLastInstr')).to_be_disabled()
     page.locator('#jmpFirstInstr').click()
     expect(page.locator('#jmpFirstInstr')).to_be_disabled()
     page.locator('#jmpStepFwd').click()
     assert page.evaluate('window.viz.curInstr')==1
     assert not errors,errors
     page.screenshot(path='legacy-'+name+'.png')
     page.close()
    browser.close()
   print('Original renderer Chromium acceptance passed: two original traces and two bridged modern traces; output and navigation.')
  finally:
   server.shutdown()
if __name__=='__main__':
 main()
