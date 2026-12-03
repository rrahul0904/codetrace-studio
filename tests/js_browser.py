import functools,pathlib,threading
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright,expect
root=pathlib.Path(__file__).resolve().parents[1]/'public'
server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(SimpleHTTPRequestHandler,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{server.server_port}/'
try:
 with sync_playwright() as p:
  browser=p.chromium.launch()
  page=browser.new_page()
  page.goto(url+'javascript.html')
  expect(page.get_by_role('heading',name='Visualize JavaScript execution')).to_be_visible()
  expect(page.locator('#language')).to_have_value('/javascript.html')
  expect(page.locator('#inputs')).not_to_be_visible()
  page.locator('#run').click()
  expect(page.locator('#status')).to_contain_text('Recorded',timeout=15000)
  page.locator('#last').click()
  expect(page.locator('#stdout')).to_have_text('3'+chr(10))
  assert page.locator('#memory-graph [data-edge="f1→o1"]').count()==2
  page.locator('#first').click()
  expect(page.locator('#stdout')).to_have_text('')
  page.locator('#edit-code').click()
  page.locator('#example').select_option('closure')
  page.locator('#run').click()
  expect(page.locator('#status')).to_contain_text('Recorded',timeout=15000)
  page.locator('#last').click()
  expect(page.locator('#stdout')).to_have_text('1 2'+chr(10))
  assert page.locator('#memory-graph [data-kind="closure"]').count()>0
  page.locator('#share').click()
  assert 'py=js' in page.locator('#share-result').input_value()
  page.goto(url+'articles/javascript-visualizer.html')
  page.get_by_role('link',name='Run Create a discount function').click()
  expect(page.locator('#status')).to_contain_text('Recorded',timeout=15000)
  page.locator('#last').click()
  expect(page.locator('#stdout')).to_have_text('60'+chr(10))
  page.locator('#edit-code').click()
  page.locator('#source').fill('class Base { constructor(n){this.n=n;} } class Child extends Base { read(){return this.n;} } const item=new Child(8); const map=new Map([[item,2]]); const set=new Set([item,item]); console.log(item.read(),map.get(item),set.size);')
  page.locator('#run').click()
  expect(page.locator('#status')).to_contain_text('Recorded',timeout=15000)
  page.locator('#last').click()
  expect(page.locator('#stdout')).to_have_text('8 2 1'+chr(10))
  expect(page.locator('#memory-graph')).to_contain_text('Child instance')
  expect(page.locator('#memory-graph')).to_contain_text('Map')
  expect(page.locator('#memory-graph')).to_contain_text('Set')
  assert page.locator('#memory-graph [data-label="class"]').count()>0
  assert page.locator('#memory-graph [data-label="base 0"]').count()>0
  page.screenshot(path='js-browser.png')
  page.goto(url+'iframe-embed.html#code=console.log%282%2B3%29&py=js&curInstr=999')
  expect(page.locator('#stdout')).to_have_text('5'+chr(10),timeout=15000)
  expect(page.locator('#editor')).not_to_be_visible()
  browser.close()
  print('JavaScript browser: direct route, aliasing, rewind, closure, share, curriculum and embed passed.')
finally:
 server.shutdown()
