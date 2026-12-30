from playwright.sync_api import sync_playwright
import pathlib,json
with sync_playwright() as p:
 b=p.chromium.launch(channel='chrome',headless=True,args=['--no-sandbox'])
 page=b.new_page()
 page.on('console',lambda m:print(m.text))
 page.on('pageerror',lambda e:print("PAGEERROR",e))
 page.goto('http://127.0.0.1:8765/runner.html')
 page.wait_for_function('window.result || window.failure',timeout=40000)
 failure=page.evaluate('window.failure');assert not failure,failure
 r=page.evaluate('window.result');pathlib.Path('browser-result.json').write_text(json.dumps(r,indent=2))
 b.close()
