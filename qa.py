import subprocess,json,hashlib
from pathlib import Path
from update import editorial_lane,determine_design
def snapshot():
 return {str(p):hashlib.sha256(p.read_bytes()).digest() for p in [*Path('data').glob('*.json'),*Path('pdfs/files').glob('*.pdf')]}
before=snapshot()
old=json.load(open('reports.json'))
oldids={a['pmid'] for a in json.load(open('catalog.json'))['studies']}
oldpaths=set(Path('issues').glob('*/index.html'))
test=json.load(open('sweep.json'))
for a in test['articles'][:]:
 a['lane'],a['lane_reason']=editorial_lane(a)
 if 'systematic review' in a['title'].lower():a['design']=determine_design(a['title'],'')[0]
 if a['lane']=='secondary':
  test['secondary_articles'].append(a);test['articles'].remove(a)
old['reports'].insert(0,test)
json.dump(old,open('reports.json','w'))
for script in ['render_static.py','build_archive.py']:
 subprocess.run(['python',script],check=True)
newids={a['pmid'] for a in json.load(open('catalog.json'))['studies']}
assert not oldids-newids and not oldpaths-set(Path('issues').glob('*/index.html')) and before==snapshot()
manifest=json.load(open('data/pdf_manifest.json'))['articles']
pdfs=list(Path('pdfs/files').glob('*.pdf'))
assert all(hashlib.sha256(p.read_bytes()).hexdigest()==manifest[p.stem]['sha256'] for p in pdfs)
print('VERIFY',len(oldids),len(newids),len(oldpaths),len(pdfs))
subprocess.run(['python','-m','unittest','-q'],check=True)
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

 def check(n,f):
  try:
   f();print('PASS',n)
  except Exception as ex:print('FAIL',n,str(ex)[:200])
 def inbox():
  go('home')
  t.click('[data-lane=secondary_articles]')
  assert t.locator('.row').count()>=6
  t.locator('.pick').nth(1).click()
  assert t.locator('.row.active').get_attribute('data-key') in t.inner_text('#peek')
  t.click('#peek [data-save]')
  t.click('#peek [data-read]')
  go('browse/?saved=1')
  assert t.locator('.row').count()==1
  t.click('#unread')
  assert not t.locator('.row').count()
 def desk():
  go('paper')
  t.fill('textarea >> nth=0','Review')
  t.reload()
  t.wait_for_selector('#club')
  assert t.input_value('textarea >> nth=0')=='Review'
  with t.expect_download() as dl:t.click('#export')
  assert 'Review' in dl.value.path().read_text()
  with t.expect_download() as dl:t.click('#ris')
  assert '43222190' in dl.value.path().read_text()
  go('retraction')
  assert t.is_visible('.warning') and not t.is_visible('#club')
 def filt():
  go('watch')
  t.fill('#term','ketamine')
  t.click('#toggle')
  go('watch')
  assert 'ketamine' in t.inner_text('#follow')
  t.keyboard.press('/')
  t.fill('header input','sepsis')
  t.press('header input','Enter')
  t.wait_for_selector('.row')
  assert t.input_value('#term')=='sepsis'
  t.select_option('#topic',label='Pediatrics')
  assert t.locator('.row').count()>0
  t.click('#reset')
  t.select_option('#type',index=1)
  assert t.locator('.row').count()>0
  go('trials')
  t.fill('#trial','NCT07874919')
  assert t.locator('.entry').count()==1
 def pdf():
  go('files')
  href=t.locator('#peek a[href$=".pdf"]').first.get_attribute('href')
  assert t.request.get(href).body().startswith(b'%PDF')
 def mobile():
  t.set_viewport_size(dict(width=390,height=844))
  go('home')
  t.click('#menu')
  t.click('#nav a[href$="archive/"]')
  t.click('a[href$="2026-12-11/"]')
  t.locator('.pick').first.click()
  t.wait_for_selector('.paper')
 def catchup():
  go('week')
  t.click('#done')
  t.wait_for_selector('.blank')
 def fail():
  t.route('**/surveillance.json',lambda r:r.fulfill(json={'outcome':'failure','attempt':'2026-12-23'}))
  go('home')
  assert 'failed' in t.inner_text('.alert')
  t.unroute('**/surveillance.json')
 for fn in [inbox,desk,filt,pdf,mobile,catchup,fail]:check(fn.__name__,fn)
 b.close()
print('VERIFY 404s',[l[:130] for l in open('/tmp/server.log') if '404' in l][:4])

import ssl,urllib.request
for host in ['https://push-dose-evidence.com','https://www.push-dose-evidence.com','http://push-dose-evidence.com']:
 try:
  with urllib.request.urlopen(host,timeout=15) as r: print('HTTPS',host,r.status,r.url)
 except Exception as exc: print('HTTPS',host,str(exc))
