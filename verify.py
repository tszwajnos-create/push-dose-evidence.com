import json,hashlib,zipfile,subprocess
from pathlib import Path
def read(p):return json.loads(Path(p).read_text())
ids={str(a['pmid']) for a in read('catalog.json')['studies']}
days={r['date'] for r in read('archive_index.json')['issues']}
assert all(Path('issues/'+d+'/index.html').exists() for d in days)
manifest=read('data/pdf_manifest.json')['articles']
pdfs=list(Path('pdfs/files').glob('*.pdf'))
assert all(hashlib.sha256(f.read_bytes()).hexdigest()==manifest[f.stem]['sha256'] for f in pdfs)
assert {k for k,v in manifest.items() if v['status']=='stored'}=={p.stem for p in pdfs}
print('AUDIT',len(ids),len(days),len(pdfs),len(read('reports.json')['reports']))

import subprocess
for cmd in ['python render_static.py','python build_archive.py','python -m unittest -q','node test_browser.cjs']:
 r=subprocess.run(cmd.split(),capture_output=True,text=True)
 print('VERIFY',cmd,r.returncode,(r.stdout+r.stderr)[-340:],flush=True)

import test_fieldbook_browser as smoke
from playwright.sync_api import sync_playwright
with smoke.server() as root,sync_playwright() as p:
 b=p.chromium.launch(channel='chrome',headless=True)
 for w in [1440,390,768,1024,1920]:
  tab=b.new_page(viewport={'width':w,'height':900})
  errors=[]
  tab.on('pageerror',lambda e:errors.append(str(e)))
  tab.on('console',lambda msg:errors.append(msg.text) if msg.type=='error' else None)
  for k,route in dict(home='',article='study/?pmid=43051983',archive='archive/',history='issues/2026-12-22/',sparse='issues/2026-11-04/',empty='issues/2026-12-16/',search='browse/?q=magnesium',topic='browse/?topic=Neurology',design='browse/?type=Systematic%20review%20%2F%20meta-analysis',files='pdfs/',trials='trials/',methods='editorial/',updates='?view=notices',figure='study/?pmid=43222190').items():
   tab.goto(root+route)
   try:tab.wait_for_selector('#screen h1',timeout=3500)
   except:print('FAIL',route,errors,tab.locator('body').inner_text()[:160],flush=True);raise
   tab.evaluate('document.fonts.ready')
   if tab.evaluate('document.documentElement.scrollWidth>innerWidth'):print('FAIL overflow',w,k,flush=True)
   if w in (390,1440) or k=='home':
    tab.screenshot(path=f'proofs/{k}-{w}.png',clip=dict(x=0,y=0,width=w,height=min(tab.evaluate("document.documentElement.scrollHeight"),2450 if w==390 else 1800)),full_page=True)
  print('VERIFY',w,errors[:3],flush=True)
  tab.close()
 t=b.new_page()
 t.goto(root+'pdfs/')
 t.wait_for_selector('.row')
 link=t.locator('.row a[href*="pdfs/files"]').first.get_attribute('href')
 from urllib.parse import urlsplit
 path=urlsplit(link).path
 assert t.request.get(root+path.lstrip('/')).body().startswith(b'%PDF')
 import urllib.request
 try:
  res=urllib.request.urlopen(link,timeout=15)
  print('VERIFY production PDF',res.status,res.read(5).startswith(b'%PDF'),path,flush=True)
 except Exception as err: print('VERIFY external',str(err)[:115])
 t.goto(root)
 t.locator('[data-set="more"]').click()
 assert not t.locator('#treatment').is_visible()
 t.locator('[data-set="treatment"]').click()
 assert t.locator('#treatment').is_visible()
 t.locator('.evidence summary').click()
 assert t.locator('.metric').count()==4
 t.goto(root+'study/?pmid=43051983')
 t.locator('a[href="#club"]').click()
 assert t.locator('textarea').first.is_visible()
 print('PASS index filters, inline figure and journal club navigation')
 t.route('**/surveillance.json',lambda route:route.fulfill(json={'outcome':'failure','attempt':'2099-01-01'}))
 t.goto(root)
 t.wait_for_selector('#notice')
 assert 'failed' in t.locator('#notice').inner_text()
 print('PASS failure message and stored PDF')
smoke.run()
