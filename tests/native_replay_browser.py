import os
import functools,pathlib,threading,json
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright,expect
ROOT=pathlib.Path(__file__).resolve().parents[1]
server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(SimpleHTTPRequestHandler,directory=str(ROOT/'public')))
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{server.server_port}/native-replay.html'
try:
 with sync_playwright() as p:
  browser=p.chromium.launch(**({'executable_path':os.environ['CT_CHROMIUM']} if os.getenv('CT_CHROMIUM') else {}));page=browser.new_page();page.goto(url)
  traces=pathlib.Path(os.getenv('CT_TRACE_ARTIFACT_DIR',str(ROOT/'artifacts/native-traces')))
  for lesson,output in [('java-array','9'),('java-method','24'),('java-object','3'),('java-static','2'),('java-collections','5'),('java-values','true'),('java-input','10'),('java-exception','6'),('c-pointer','9'),('c-array','18'),('c-struct','15'),('cpp-reference','15')]:
   file=traces/(lesson+'.json');assert file.is_file(),file
   receipt=json.loads(file.read_text());assert receipt['error'] is None
   page.locator('#trace-file').set_input_files(str(file))
   expect(page.locator('#trace-status')).to_contain_text('Recorded trace loaded')
   if lesson.startswith('java-'):
    expect(page.locator('#native-output')).to_have_text('')
    expect(page.locator('#native-output-label')).to_have_text('Output at this step')
   else:expect(page.locator('#native-output')).to_contain_text(output)
   expect(page.locator('#native-source')).to_contain_text(receipt['fixture']['source'].splitlines()[0])
   page.locator('#native-last').click();expect(page.locator('#native-next')).to_be_disabled()
   expect(page.locator('#native-output')).to_contain_text(output)
   if lesson=='java-static':
    expect(page.locator('#native-output')).to_have_text('1'+chr(10)+'3'+chr(10)+'2'+chr(10))
    assert page.locator('#native-svg [data-label="base 0"]').count()>0
    expect(page.locator('#native-svg')).to_contain_text('created')
   if lesson=='java-collections':
    expect(page.locator('#native-svg')).to_contain_text('java.util.LinkedHashMap')
    expect(page.locator('#native-svg')).to_contain_text('[boxed 5]')
   if lesson=='java-values':
    rows=page.locator('#java-grid-view tbody tr')
    expect(rows).to_have_count(3)
    assert rows.nth(0).get_attribute('data-row-identity')==rows.nth(1).get_attribute('data-row-identity')
    expect(rows.nth(1).locator('td').first).to_have_text('9')
    expect(rows.nth(2).locator('td').last).to_have_text('—')
    page.locator('#java-grids').uncheck();expect(page.locator('#java-grid-view')).not_to_be_visible()
    page.locator('#java-grids').check()
    page.locator('#java-boxes').check()
    expect(page.locator('#native-svg')).to_contain_text('java.lang.Integer')
    expect(page.locator('#native-svg')).to_contain_text('java.lang.String')
    page.locator('#java-boxes').uncheck()
   if lesson=='java-input':
    expect(page.locator('#native-input-cursor')).to_contain_text('4 of 4 bytes')
    expect(page.locator('#native-input-text')).to_contain_text('3')
   if lesson=='java-exception':
    exception_index=next(i for i,s in enumerate(receipt['steps']) if 'exception' in s)
    page.locator('#native-step').evaluate('(el,i)=>{el.value=i;el.dispatchEvent(new Event("input"))}',exception_index)
    expect(page.locator('#native-exception')).to_contain_text('ArithmeticException')
   if lesson=='java-array':
    assert page.locator('#native-svg [data-node]').count()>0
    expect(page.locator('#native-java-graph')).to_be_visible()
   if lesson=='c-pointer':
    expect(page.locator('#native-memory-table')).to_contain_text('stock')
    expect(page.locator('#native-address-relations')).to_contain_text('validity unknown')
    page.locator('#native-bytes').uncheck();expect(page.locator('#native-memory-table')).not_to_contain_text('Raw bytes')
    page.locator('#native-bytes').check()
   page.locator('#native-first').click();expect(page.locator('#native-prev')).to_be_disabled()
  page.locator('#trace-file').set_input_files({'name':'invalid.json','mimeType':'application/json','buffer':b'{"language":"cpp","steps":[]}'})
  expect(page.locator('#trace-status')).to_contain_text('Cannot load trace')
  expect(page.locator('#native-replay')).not_to_be_visible()
  page.locator('#trace-file').set_input_files(str(traces/'c-pointer.json'));expect(page.locator('#trace-status')).to_contain_text('Recorded trace loaded')
  page.locator('#native-last').click();page.screenshot(path='native-replay.png')
  page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
  browser.close();print('Native replay: twelve actual debugger receipts, controls, invalid input and mobile passed.')
finally:server.shutdown()
