import json,urllib.request,time
from pathlib import Path
from playwright.sync_api import sync_playwright
root='https://push-dose-evidence.com/'
for i in range(20):
 try:
  with urllib.request.urlopen(root+'reports.json?verify='+str(i)+'-'+str(time.time()),timeout=15) as r:
   cur=json.load(r)['reports'][0]
  with urllib.request.urlopen(root+'reader.js?verify='+str(i)+'-'+str(time.time()),timeout=15) as r:
   reader=r.read()
  if cur['date']=='2026-12-23' and b'Only an explicitly headed results section' in reader:
   break
 except Exception as e:print('WAIT',str(e))
 time.sleep(6)
else:raise RuntimeError('Daily issue or release still not live')
print('LIVE REPORT',cur['date'],cur['search_status'],len(cur['articles']),len(cur.get('secondary_articles',[])))
print('LIVE NOTE',cur.get('note',''))
with urllib.request.urlopen(root+'surveillance.json',timeout=20) as r:
 health=json.load(r)
 print('LIVE SOURCES',health.get('attempt'),health.get('outcome'),[(k,v.get('status'),v.get('checked')) for k,v in health['sources'].items()])
with urllib.request.urlopen(root+'catalog.json',timeout=20) as r:print('LIVE CATALOG',len(json.load(r)['studies']))
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/google-chrome',headless=True)
 page=b.new_page(viewport={'width':1440,'height':1000})
 errors=[]
 page.on('pageerror',lambda err:errors.append(str(err)))
 page.on('response',lambda r:errors.append(str(r.status)+' '+r.url) if r.status>=400 and r.url.startswith(root) else None)
 for name,path in [('Desktop',''),('Search','browse/?q=magnesium'),('Catchup','?view=week'),('Study','study/?pmid=43222190'),('SourceUpdates','?view=notices'),('Archive','archive/'),('TrialWatch','trials/'),('PDFs','pdfs/')]:
  response=page.goto(root+path,wait_until='networkidle')
  assert response.ok,(name,response.status)
  page.locator('#screen h1').wait_for()
  assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
  page.screenshot(path='proof/'+name+'.jpg',quality=94)
  print('LIVE PAGE',name,page.locator('#screen h1').inner_text()[:110])
 page.set_viewport_size({'width':390,'height':844})
 page.goto(root,wait_until='networkidle')
 page.locator('#screen h1').wait_for()
 assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
 page.screenshot(path='proof/Mobile.jpg',quality=94)
 assert not errors,errors
 print('LIVE BROWSER verified, no route or browser errors')
 b.close()
