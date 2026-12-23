import json,html,urllib.request,concurrent.futures
from playwright.sync_api import sync_playwright
d=json.load(open('reports.json'))['reports'][0]
a=d['articles']
def listing(rows):
 return ''.join('<section><small>'+html.escape(x['topic'])+'</small><h3>'+html.escape(x['title'])+'</h3></section>' for x in rows)
nav='<nav>Push Dose Evidence</nav>'
short=listing(a[:3])
quote=html.escape(json.load(open('briefs.json'))['briefs'][a[0]['pmid']]['result_quotes'][1])
layouts=[
 '<aside>Push Dose<br>Evidence<hr>Inbox<br>Following<br>Saved<br>Calendar</aside><article><h1>Tuesday, Dec 22</h1>'+short+'</article><article style="background:#f5f2e7"><small>Quick read</small><h2>'+a[0]['title']+'</h2>'+quote+'</article>',
 '<article>'+nav+'<h1>Follow a treatment</h1><h2>Vasopressors / Sepsis / Epinephrine</h2>'+listing(a[:1])+'</article><article style="background:#f4eaf5"><h1>Related studies</h1>'+listing([x for x in json.load(open('catalog.json'))['studies'] if 'sepsis' in x['title'].lower()][:3])+'</article>',
 '<article style="background:#242121;color:white">'+nav+'<h1>01 / 06</h1><h2>'+a[0]['title']+'</h2><hr>Skip &nbsp; · &nbsp; Read &nbsp; · &nbsp; Keep</article><article><h1>Results</h1>'+quote+'</article>',
 '<article>'+nav+'<h1>Journal club</h1><h2>On the agenda</h2>'+short+'</article><article><h1>Discussion</h1>Who was enrolled?<hr>What was the primary endpoint?<hr>How certain is the effect?</article>',
 '<article>'+nav+'<h1>Seven days of research</h1>'+''.join('<section>'+x['date']+' &nbsp; '+'▮'*len(x['articles'])+'</section>' for x in json.load(open('reports.json'))['reports'][:7])+'</article><article><h1>Dec 22</h1>'+short+'</article>'
]
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/google-chrome')
 t=b.new_page()
 for i,l in enumerate(layouts):
  t.set_content('<style>body{display:flex;margin:0;font:20px/1.5 Arial}article,aside{padding:42px;flex:1}aside{flex:none;background:#fbf292;line-height:2.3}section{padding:12px 0;border-top:1px solid}h2,h3{font:normal 26px/1.15 Georgia;margin:5px 0 18px}h2{font-size:38px}small{color:#a82c0f}</style>'+l)
  t.screenshot(path=f'proof/proposal{i}.jpg')
 b.close()
def check(url):
 try:
  with urllib.request.urlopen(url,timeout=12) as r:print('PROBE',url[:55],r.status,r.read(45))
 except Exception as e:print('PROBE',url[:55],str(e)[:150])
with concurrent.futures.ThreadPoolExecutor(5) as pool:
 list(pool.map(check,['https://push-dose-evidence.com','https://www.push-dose-evidence.com','https://api.crossref.org/works?rows=1','https://api.openalex.org/works?per_page=1','https://www.fda.gov/about-fda/contact-fda/stay-informed/rss-feeds/drug-safety-communications/rss.xml','https://www.fda.gov/about-fda/contact-fda/stay-informed/rss-feeds/medwatch/rss.xml','https://api.fda.gov/drug/enforcement.json?limit=1','https://www.nejm.org/action/showFeed?jc=nejm&type=etoc&feed=rss','https://www.who.int/clinical-trials-registry-platform','https://api.biorxiv.org/details/medrxiv/2026-12-21/2026-12-22','https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=EXT_ID:43222190&format=json']))
