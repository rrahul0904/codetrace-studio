"""Real Chromium smoke checks using the shipped browser worker and Pyodide CDN."""
import functools, os, pathlib, threading
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright, expect
root=pathlib.Path(__file__).resolve().parents[1]/'public'
server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(SimpleHTTPRequestHandler,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start()
url=os.getenv('BASE_URL',f'http://127.0.0.1:{server.server_port}/')
try:
 with sync_playwright() as p:
  browser=p.chromium.launch()
  page=browser.new_page()
  page.goto(url)
  expect(page.get_by_role('heading',name='See your code think.')).to_be_visible()
  page.locator('#run').click()
  expect(page.locator('#status')).to_contain_text('Recorded',timeout=65000)
  page.locator('#last').click()
  expect(page.locator('#stdout')).to_have_text('[3, 5, 8]'+chr(10))
  expect(page.locator('#frames')).to_contain_text('items')
  expect(page.locator('#heap')).to_contain_text('3, 5, 8')
  expect(page.locator('#memory-graph [data-edge="f1→o1"]')).to_have_count(2)
  page.locator('#memory-graph [data-node="o1"]').click()
  expect(page.locator('#graph-selection')).to_contain_text('o1')
  slot=page.locator('#memory-graph [data-node="o1"]').get_attribute('data-slot-y')
  page.locator('#prev').click()
  expect(page.locator('#memory-graph [data-node="o1"]')).to_have_attribute('data-slot-y',slot)
  page.locator('#clear-selection').click()
  expect(page.locator('#graph-selection')).to_contain_text('Select a node')
  page.locator('#first').click()
  expect(page.locator('#stdout')).to_have_text('')
  page.locator('#example').select_option('recursion')
  page.locator('#run').click()
  expect(page.locator('#status')).to_contain_text('Recorded',timeout=65000)
  page.locator('#last').click()
  expect(page.locator('#stdout')).to_contain_text('10')
  page.locator('#example').select_option('input')
  page.locator('#inputs').fill('Ada')
  page.locator('#run').click()
  expect(page.locator('#status')).to_contain_text('Recorded',timeout=65000)
  page.locator('#last').click()
  expect(page.locator('#stdout')).to_contain_text('Hello Ada')
  for example,output in [('classes','4'),('closure','1 2'),('generator','0'+chr(10)+'1'+chr(10)+'4')]:
   page.locator('#example').select_option(example)
   page.locator('#run').click()
   expect(page.locator('#status')).to_contain_text('Recorded',timeout=65000)
   page.locator('#last').click()
   expect(page.locator('#stdout')).to_contain_text(output)
   if example=='classes':
    expect(page.locator('#heap')).to_contain_text('instance Counter')
   if example=='closure':
    expect(page.locator('#heap')).to_contain_text('count')
    assert page.locator('#memory-graph [data-kind="closure"]').count()>0
  page.set_viewport_size({'width':390,'height':844})
  expect(page.locator('#run')).to_be_visible()
  assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
  page.screenshot(path='browser-smoke.png')
  browser.close()
  print('Browser smoke passed: aliasing, rewind, recursion, stdin, classes, closures, generators, connected references, stable slots, closure edges, mobile viewport')
finally:
 server.shutdown()
