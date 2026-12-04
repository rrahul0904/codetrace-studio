import os
import pathlib,sys,threading
from playwright.sync_api import sync_playwright,expect
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from serve_local import create_server
server=create_server(0)
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{server.server_port}"
try:
 with sync_playwright() as p:
  browser=p.chromium.launch(**({'executable_path':os.environ['CT_CHROMIUM']} if os.getenv('CT_CHROMIUM') else {}));page=browser.new_page()
  page.goto(url+"/java.html")
  page.locator('article[data-example="java-array"]').get_by_role('link',name='Open native lesson replay').click()
  expect(page.locator('#local-fixture-panel')).to_be_visible()
  expect(page.locator('#local-fixture')).to_have_value('java-array')
  page.locator('#local-fixture-run').click()
  expect(page.locator('#trace-status')).to_have_text('Local fixture executed and recorded.',timeout=80000)
  expect(page.locator('#native-output')).to_have_text('')
  page.locator('#native-last').click()
  expect(page.locator('#native-output')).to_have_text('9'+chr(10))
  expect(page.locator('#native-svg')).to_contain_text('scores')
  page.locator('#native-first').click()
  expect(page.locator('#native-output')).to_have_text('')
  page.screenshot(path='local-fixture-browser.png')
  page.locator('#local-fixture').select_option('java-input')
  expect(page.locator('#local-input-panel')).to_be_visible()
  page.locator('#local-stdin').fill('15'+chr(10)+'5'+chr(10))
  page.locator('#local-fixture-run').click()
  expect(page.locator('#trace-status')).to_have_text('Local fixture executed and recorded.',timeout=80000)
  page.locator('#native-last').click()
  expect(page.locator('#native-output')).to_have_text('Enter two quantities:'+chr(10)+'20'+chr(10))
  expect(page.locator('#native-input-cursor')).to_contain_text('5 of 5 bytes')
  page.locator('#native-first').click()
  expect(page.locator('#native-input-cursor')).to_contain_text('0 of 5 bytes')
  browser.close();print('Local native fixture: lesson navigation, actual Java execution, trace replay and rewind passed.')
finally:
 server.shutdown();server.server_close()
