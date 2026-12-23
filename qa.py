from playwright.sync_api import sync_playwright
from pathlib import Path
import json,sys,subprocess,hashlib
root='http://127.0.0.1:8765/'
routes=dict(home='',paper='study/?pmid=43222190',watch='browse/?view=atlas',search='browse/?q=sepsis',week='?view=week',archive='archive/',empty='issues/2026-12-16/',single='issues/2026-12-11/',past='issues/2026-12-15/',alerts='?view=notices',trials='trials/',files='pdfs/',log='editorial/',retraction='study/?pmid=42465168')
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/google-chrome')
 t=b.new_page()
 t.set_default_timeout(3600)
 t.on('pageerror',lambda e:print('error',e))
 t.on('console',lambda e:print('error',e.text[:160]) if e.type in ['error','warning'] else None)
 t.on('response',lambda r:print('missing',r.url) if r.status>=400 else None)
 def go(n):
  t.goto(root+routes.get(n,n)); t.wait_for_selector('#screen h1')
 def snap(n):
  t.screenshot(path='proof/'+n+'.jpg',quality=92)
 for n in routes:
  try:
   go(n)
   for w in [1440,390,768,1024,1920]:
    t.set_viewport_size(dict(width=w,height=980 if w>400 else 844))
    if t.evaluate('document.documentElement.scrollWidth')>w:print('overflow',n,w)
    snap(n+str(w))
  except Exception as e:print('FAIL',n,str(e)[:140]);snap(n+'error')
 print('PASS screenshots complete')
