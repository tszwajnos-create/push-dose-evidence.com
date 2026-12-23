from playwright.sync_api import sync_playwright
import sys,os
routes=dict(single="issues/2026-12-11/",home='',study='study/?pmid=43222190',archive='archive/',issue='issues/2026-12-15/',library='browse/',search='browse/?q=sepsis',topic='browse/?view=topics&topic=Pediatrics',design='browse/?view=designs&type=Meta-analysis',pdf='pdfs/',trials='trials/',methods='editorial/',empty='issues/2026-12-16/')
out=sys.argv[1]
os.makedirs(out,exist_ok=True)
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
 t=b.new_page()
 t.on('response',lambda r:print('missing',r.url) if r.status>=400 else None)
 t.on('pageerror',lambda e:print('error',e))
 t.on('console',lambda e:print(e.text[:100]) if e.type=='error' else None)
 for n in sys.argv[3:] or ['home','study','archive','library']:
  t.goto('http://127.0.0.1:8765/'+routes[n])
  t.wait_for_timeout(180)
  t.wait_for_timeout(200)
  for w in map(int,sys.argv[2].split(',')):
   t.set_viewport_size(dict(width=w,height=960 if w>500 else 844))
   t.evaluate("document.fonts.ready")
   if t.evaluate("document.documentElement.scrollWidth")>w: print('overflow',n,w)
   t.screenshot(path=f'{out}/{n}{w}.jpg',quality=90)
 import json,html
 t.set_viewport_size(dict(width=1240,height=760))
 a=json.load(open('reports.json'))['reports'][0]['articles']
 f=json.load(open('feature_figures.json'))[a[0]['pmid']]
 titles=[html.escape(s['title']) for s in a]
 listing=''.join(f'<div><b>0{i+1} / {s["topic"]}</b><p>{titles[i]}</p></div>' for i,s in enumerate(a))
 for i,body in enumerate([
 '<div style="width:340px;border-right:1px solid #aaa;float:left;padding-right:25px;margin-right:40px">'+listing+'</div><b>READING DESK</b><h1>'+titles[0]+'</h1><h2>'+f['deck']+'</h2>',
 '<b>FIELD ATLAS &nbsp; / &nbsp; 22 DEC 2026</b><div style="background:#0a353b;color:#c4f8da;margin:25px 0;padding:40px;display:flex"><h1>Can adjunctive therapy reverse pediatric septic shock faster?</h1><aside style="padding:30px;font-size:20px;width:60%">'+f['deck']+'</aside></div><section>'+listing+'</section>',
 '<b>PUBLICATION INDEX &nbsp; / &nbsp; CLINICAL QUESTIONS</b><h1>What are you investigating?</h1><h2>Shock &nbsp; / &nbsp; Sepsis &nbsp; / &nbsp; Antidotes &nbsp; / &nbsp; Hyperkalemia</h2><hr>'+listing,
 '<b>FIGURE BOOK &nbsp; / &nbsp; PRIMARY ENDPOINT</b><h2>'+titles[0]+'</h2>'+t.locator('.forest').first.inner_html() if False else '<b>RESULTS FIRST</b><h1>'+f['figure']['title']+'</h1>'+''.join(f'<h2>{r["label"]}</h2><strong style="font-size:52px">{r["value"]} days</strong> &nbsp; 95% simultaneous CI {r["low"]} to {r["high"]}' for r in f['figure']['rows'])+'<p>'+f['deck']+'</p>'
 ]):
  t.set_content('<style>body{padding:30px 60px;color:#102730;font:18px Arial}h1{font-size:58px;letter-spacing:-3px}p{margin:6px 0 20px}b{font:14px monospace;color:#146463}section{display:grid;grid-template-columns:1fr 1fr;gap:20px}h2{font:30px Georgia}</style><h3>Push Dose Evidence</h3><hr>'+body)
  t.screenshot(path=f'{out}/concept{i}.jpg')
 b.close()
import http.client,socket
for host,path in [('push-dose-evidence.com','/'),('www.push-dose-evidence.com','/'),('tszwajnos-create.github.io','/push-dose-evidence.com/')]:
 try:
  print('DNS',host,socket.gethostbyname_ex(host))
  c=http.client.HTTPSConnection(host,timeout=10);c.request('GET',path)
  resp=c.getresponse(); print('HTTPS',host,resp.status,resp.getheader('Location'))
 except Exception as e:print('HTTPS',host,str(e)[:230])
