from playwright.sync_api import sync_playwright
import sys,os
routes=dict(home='',study='study/?pmid=43222190',archive='archive/',issue='issues/2026-12-15/',library='browse/',search='browse/?q=sepsis',topic='browse/?topic=Sepsis',design='browse/?type=Meta-analysis',pdf='pdfs/',trials='trials/',methods='editorial/',empty='issues/2026-12-16/')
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
  for w in map(int,sys.argv[2].split(',')):
   t.set_viewport_size(dict(width=w,height=960 if w>500 else 844))
   t.evaluate("document.fonts.ready")
   if t.evaluate("document.documentElement.scrollWidth")>w: print('overflow',n,w)
   t.screenshot(path=f'{out}/{n}{w}.jpg',quality=90)
 t.goto('https://push-dose-evidence.com/',timeout=12000,wait_until='domcontentloaded') if False else None
 b.close()
