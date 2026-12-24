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
with zipfile.ZipFile('proofs/source.zip','w',zipfile.ZIP_DEFLATED) as z:
 for p in subprocess.check_output(['git','ls-files'],text=True).splitlines():
  if not p.endswith('.pdf') and p not in ('verify.py','.github/workflows/proofs.yml'):z.write(p)
from playwright.sync_api import sync_playwright
with sync_playwright() as playwright:
 b=playwright.chromium.launch(channel='chrome')
 for name,site in [('nature','www.nature.com/nm/'),('bmj','www.bmj.com/research'),('science','www.science.org'),('ft','www.ft.com'),('nejm','www.nejm.org'),('stat','www.statnews.com')]:
  t=b.new_page(viewport={'width':1300,'height':940})
  try:
   response=t.goto('https://'+site,wait_until='domcontentloaded',timeout=13000)
   t.wait_for_timeout(1200)
   print('REFERENCE',name,response.status,t.title()[:60])
   if response.ok:t.screenshot(path='proofs/'+name+'.jpg',timeout=8000)
  except Exception as ex:print('REFERENCE',name,str(ex)[:55])
  t.close()
 b.close()
