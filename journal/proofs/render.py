"""Run from repository root with Playwright and Chromium."""
import json,html,shutil
from pathlib import Path
from playwright.sync_api import sync_playwright
out=Path(__file__).resolve().parent
a,b=json.load(open('reports.json'))['reports'][0]['articles'][:2]
summary="In eight randomized trials, late thrombolysis improved the odds of an excellent functional outcome at 90 days. Symptomatic intracranial hemorrhage was more frequent."
for n in range(1,4):
 for deep in (False,True):
  h=html.escape(a['title']) if deep else 'How late can we treat ischemic stroke?'
  intro=f'<small>NEUROLOGY　 /　 META-ANALYSIS</small><h1>{h}</h1><p>{summary}</p>'
  art='<img src="../window.webp" alt="Editorial illustration of window arteries">'
  chart='<aside>Symptomatic intracranial hemorrhage<p>Thrombolysis　3%</p><hr><p>Control　1.2%</p><hr style="width:40%"><p>Chen et al. · PMID 43051983</p></aside>'
  tail=html.escape(a['abstract'][:455]) if deep else 'Also in neurology　 /　 '+html.escape(b['title'])
  body=[f'<section>{art}<div>{intro}</div></section>',f'<section><div>{intro}</div>{chart}</section>',f'<section>{chart}<div>{intro}</div></section>'][n-1]
  (out/f'{n}-{int(deep)}.html').write_text(f'''<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width"><style>
@font-face{{font-family:N;src:url(../newsreader-regular.woff2)}}body{{margin:3% auto;width:91%;font:18px Arial;color:#101828;max-width:1260px}}header{{font:600 58px N;text-align:center;letter-spacing:-3px}}nav,footer{{padding:16px 0;border-block:1px solid;margin:18px 0 32px;text-align:center}}section{{display:grid;grid-template-columns:52fr 48fr;align-items:center;gap:4%}}img{{width:100%}}h1{{font:500 {42 if deep else 56}px/1.01 N;letter-spacing:-.045em;margin:20px 0}}p{{line-height:1.45}}small,b{{color:#1846c0}}footer{{text-align:left;font:25px/1.35 N}}aside{{padding:9%;background:#192f34;color:white}}hr{{border:0;border-top:20px solid #92dfca;margin-left:0}}
body.c2{{background:#f8f3e8}}.c2 header{{text-align:left;font:italic bold 70px Georgia}}.c2 b{{color:#943511}}.c2 section{{grid-template-columns:2fr 1fr}}.c2 aside{{background:transparent;color:black;border-left:1px solid}}.c2 hr{{border-color:#943511}}.c2 h1{{font-size:60px}}.c3 header{{background:#192f34;color:white;text-align:left;padding:16px;font:bold 32px Arial;letter-spacing:-1px}}.c3 b{{color:#92dfca}}.c3 h1{{font:bold 42px Arial}}@media(max-width:750px){{section,.c2 section{{display:block}}header,.c2 header{{font-size:34px}}h1,.c2 h1,.c3 h1{{font-size:32px}}nav{{font-size:14px}}img{{margin-bottom:20px}}}}
body{{font:18px Arial;background:#f9f8f3}}header,.c2 header,.c3 header{{font:bold 27px Arial;text-align:left;letter-spacing:-1px}}b,.c2 b{{color:#c53311}}nav{{text-align:left}}.c1 section img{{order:2}}.c1 h1,.c3 h1{{font:bold {42 if deep else 72}px/1 Arial;letter-spacing:-.05em}}.c1 section{{grid-template-columns:46fr 54fr}}small{{color:#b33717}}footer{{font:24px Arial}}.c2{{display:grid;grid-template-columns:23% 1fr;gap:30px}}.c2 section,.c2 footer{{grid-column:2}}.c2 header{{grid-row:1/4;background:#221b34;color:white;padding:20px}}.c2 h1{{font:normal 46px Georgia}}.c3 section{{display:flex;flex-direction:column-reverse}}.c3 aside{{width:90%;padding:4%}}.c3 header{{text-align:center}}@media(max-width:750px){{.c2{{display:block}}.c1 h1,.c2 h1,.c3 h1{{font-size:32px}}.c1 section{{display:flex;flex-direction:column-reverse}}}}
</style><body class=c{n}><header>Push Dose <b>Evidence</b></header><nav>23 December 2026　 /　 Emergency medicine & pharmacotherapy</nav>{body}<footer>{tail}</footer></body>''')
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path=shutil.which('chromium') or shutil.which('google-chrome'),args=['--no-sandbox'])
 for width in (1360,390):
  tab=browser.new_page(viewport={'width':width,'height':900})
  for page in sorted(out.glob('*.html')):
   tab.goto(page.as_uri());tab.evaluate('document.fonts.ready')
   tab.screenshot(path='/tmp/'+page.stem+str(width)+'.png',full_page=True)
