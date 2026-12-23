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
 t.set_default_timeout(3000)
 def goto(n):
  t.goto('http://127.0.0.1:8765/'+routes[n])
  t.wait_for_timeout(300)
 def check(name,fn):
  try:
   fn()
   print('PASS',name)
  except Exception as e: print('FAIL',name,str(e)[:300])
 def verify(x):
  assert x
 def home():
  goto('home')
  t.click('.lead-study [data-reading-action=save]')
  t.click('#theme-button')
  t.screenshot(path=out+'/dark.jpg')
  t.click('#theme-button')
  t.click('.issue-filter-panel summary')
  t.fill('#search','norecordhere')
  verify(t.is_visible('.empty-state'))
  t.fill('#search','')
  t.fill('#issue-calendar','2026-12-16')
  verify(t.is_visible('.empty-state'))
  t.fill('#issue-calendar','2026-12-22')
  t.click('.study-link >> nth=0')
  t.wait_for_selector('.research-header')
  t.click('#reading-mode')
  verify(t.is_visible('.reading-mode'))
  with t.expect_download() as dl:t.click('#export-ris')
  verify(dl.value.suggested_filename.endswith('.ris'))
 def browse():
  goto('library')
  t.click('.more-filters summary')
  t.select_option('#rank','80')
  verify(t.locator('.browse-item').count()>0)
  t.click('#study-reset')
  t.fill('#study-search','sepsis')
  t.locator('[data-compare]').first.click()
  t.locator('[data-compare]').nth(1).click()
  verify(t.is_visible('.compare-table'))
  t.click('.saved-nav')
  t.wait_for_selector('.browse-item')
  verify(t.locator('.browse-item').count()==1)
 def pdf():
  goto('pdf')
  t.select_option('#pdf-date','')
  t.select_option('#pdf-filters label select >> nth=3',index=1)
  verify(t.locator('.pdf-entry:visible').count()>0)
 def arch():
  goto('archive')
  t.fill('#archive-date','2026-12-15')
  t.click('#archive-open')
  t.wait_for_selector('.static-study')
 def mobile():
  t.set_viewport_size(dict(width=390,height=844))
  goto('home')
  t.click('.menu')
  t.click('#sections a[href$="browse/"]'); t.click('.index-links a[href*="view=topics"]')
  t.wait_for_selector('.directory')
  t.click('.directory a >> nth=0')
  t.wait_for_selector('.browse-item')
 def desk():
  goto('study')
  t.fill('#worksheet textarea >> nth=0','appraisal')
  t.reload()
  t.wait_for_selector('#worksheet')
  verify(t.input_value('#worksheet textarea >> nth=0')=='appraisal')
  with t.expect_download() as dl:t.click('#worksheet button')
  verify('appraisal' in dl.value.path().read_text())
  t.click('.lookup')
  t.fill('dialog input','sepsis')
  t.press('dialog input','Enter')
  t.wait_for_selector('.browse-item')
 def extra():
  goto('study')
  t.locator('.table-switch').first.click()
  verify('1.27' in t.locator('table.values').first.inner_text())
  t.locator('#outcomes').evaluate('e=>e.scrollIntoView()')
  t.screenshot(path=out+'/table.jpg')
  t.locator('#club').evaluate('e=>e.scrollIntoView()')
  t.screenshot(path=out+'/worksheet.jpg')
  goto('home')
  t.keyboard.press('/')
  t.wait_for_selector('dialog[open]')
  t.keyboard.press('Escape')
  verify(not t.is_visible('dialog'))
  goto('atlas')
  t.locator('[data-month]').first.click()
  verify(t.input_value('#study-from')!='')
  t.set_viewport_size(dict(width=390,height=844))
  t.select_option('.choose-collection select',index=1)
  t.wait_for_url('**/*collection=push')
  t.wait_for_selector('.browse-item')
  t.set_viewport_size(dict(width=1440,height=960))
  goto('pdf')
  t.click('#pdf-results+button')
  verify(t.input_value('#pdf-date')=='')
 def trial():
  goto('trials')
  t.fill('.registry-tools input','zzzzz')
  verify(not t.locator('.trial-card:visible').count())
  t.fill('.registry-tools input','')
  t.select_option('.registry-tools select >> nth=1',index=1)
  verify(t.locator('.trial-card:visible').count()>0)
 def atlas():
  goto('atlas')
  t.locator('.atlas-nav a').nth(2).click()
  t.wait_for_selector('.browse-item')
 for fn in [home,browse,pdf,arch,desk,trial,atlas,extra,mobile]:check(fn.__name__,fn)
 goto('study')
 t.locator('#outcomes').scroll_into_view_if_needed()
 t.screenshot(path=out+'/outcomes.jpg')
 t.set_viewport_size(dict(width=1440,height=960))
 goto('home')
 t.locator('.following').scroll_into_view_if_needed()
 t.screenshot(path=out+'/continued.jpg')
 t.locator('.following').evaluate("e=>e.scrollIntoView()")
 t.screenshot(path=out+'/continued.jpg')
 t.goto('http://127.0.0.1:8765/study/?pmid=42403165')
 t.wait_for_selector('.research-header')
 print('PASS historical secondary')
 b.close()

from pathlib import Path
import re,json,urllib.parse
missing=set()
paths=set()
ids={str(a['pmid']) for a in json.load(open('catalog.json'))['studies']}
for path in Path('.').rglob('index.html'):
 for href in re.findall(r'(?:href|src)="([^"]+)"',path.read_text()):
  u=urllib.parse.urlsplit(href)
  if u.scheme or not u.path:continue
  target=path.parent/u.path
  if target.is_dir():target=target/'index.html'
  paths.add(target.resolve())
  if not target.is_file():missing.add(str(target))
  if 'pmid=' in u.query and u.query.split('pmid=')[-1] not in ids:missing.add(href)
print('LINKS',len(paths),'missing',len(missing),sorted(missing)[:8])


import subprocess, hashlib
def snapshot():
 return {str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in Path('.').rglob('*.json')}
before=snapshot()
manifest=json.load(open('data/pdf_manifest.json'))['articles']
stored=[k for k,v in manifest.items() if v['status']=='stored']
bad=[k for k in stored if hashlib.sha256(Path(f'pdfs/files/{k}.pdf').read_bytes()).hexdigest()!=manifest[k]['sha256']]
print('VERIFY PDF checksums',len(stored),'invalid',bad[:4])
for script in ['render_static.py','build_archive.py']:
 subprocess.run(['python',script],check=True)
after=snapshot()
print('VERIFY',len(before),'json files changed',sorted(k for k in before if before[k]!=after.get(k)),len(ids),'same study IDs',ids=={str(a['pmid']) for a in json.load(open('catalog.json'))['studies']})
print('VERIFY generated pages',len(list(Path('issues').glob('*/index.html'))),'missing reader',sum('reader.js' not in p.read_text() for p in Path('issues').glob('*/index.html')))

import http.client,socket
for host,path in [('push-dose-evidence.com','/'),('www.push-dose-evidence.com','/'),('tszwajnos-create.github.io','/push-dose-evidence.com/')]:
 try:
  print('DNS',host,socket.gethostbyname_ex(host))
  c=http.client.HTTPSConnection(host,timeout=10);c.request('GET',path)
  resp=c.getresponse(); print('HTTPS',host,resp.status,resp.getheader('Location'))
 except Exception as e:print('HTTPS',host,str(e)[:230])
