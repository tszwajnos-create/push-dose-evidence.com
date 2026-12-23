from playwright.sync_api import sync_playwright
import sys,os
routes=dict(atlas='browse/?view=atlas',single="issues/2026-12-11/",home='',study='study/?pmid=43222190',archive='archive/',issue='issues/2026-12-15/',library='browse/',search='browse/?q=sepsis',topic='browse/?view=topics&topic=Pediatrics',design='browse/?view=designs&type=Meta-analysis',pdf='pdfs/',trials='trials/',methods='editorial/',empty='issues/2026-12-16/')
out=sys.argv[1]
os.makedirs(out,exist_ok=True)
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
 t=b.new_page()
 t.on('response',lambda r:print('missing',r.url) if r.status>=400 else None)
 t.on('pageerror',lambda e:print('error',e))
 t.on('console',lambda e:print(e.text[:100]) if e.type=='error' else None)
 for n in sys.argv[3:] or routes:
  t.goto('http://127.0.0.1:8765/'+routes[n])
  t.wait_for_timeout(180)
  t.wait_for_timeout(200)
  for w in map(int,sys.argv[2].split(',')):
   t.set_viewport_size(dict(width=w,height=960 if w>500 else 844))
   t.evaluate("document.fonts.ready")
   if t.evaluate("document.documentElement.scrollWidth")>w: print('overflow',n,w)
   t.screenshot(path=f'{out}/{n}{w}.jpg',quality=90)
 t.set_default_timeout(3500)
 t.set_viewport_size(dict(width=1440,height=960))
 t.goto('http://127.0.0.1:8765/')
 t.click('.plate-switch button:last-child')
 t.screenshot(path=out+'/toggle.jpg')
 t.locator('.edition-body').evaluate('e=>e.scrollIntoView()')
 t.screenshot(path=out+'/below.jpg')
 b.close()
