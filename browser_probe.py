from playwright.sync_api import sync_playwright
import json,pathlib,shutil
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path=shutil.which('google-chrome') or shutil.which('google-chrome-stable') or shutil.which('chromium'),args=['--no-sandbox','--disable-dev-shm-usage'])
 page=browser.new_page()
 page.goto('about:blank')
 out=page.evaluate(pathlib.Path('browser_probe.js').read_text(),{'bytes':list(pathlib.Path('browser-guest.wasm').read_bytes())})
 pathlib.Path('browser-results.json').write_text(json.dumps(out,indent=2))
 print(json.dumps({k:v for k,v in out.items() if k!='samples'},indent=2))
 browser.close()
