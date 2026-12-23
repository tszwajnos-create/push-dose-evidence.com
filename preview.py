from playwright.sync_api import sync_playwright
from pathlib import Path
import time
Path("proof").mkdir(exist_ok=True)
with sync_playwright() as p:
 b=p.chromium.launch(executable_path="/usr/bin/google-chrome",args=["--no-sandbox"])
 t=b.new_page(viewport={"width":1440,"height":960})
 t.on("pageerror",lambda e:print("BROKEN",e))
 t.on("response",lambda r:print("BROKEN",r.status,r.url) if r.status>=400 else None)
 for i in range(10):
  try:
   resp=t.request.get("https://push-dose-evidence.com/?release=1f8de80&check="+str(i),timeout=8000)
   if resp.ok and '20261222folio' in resp.text():break
  except Exception as error:print('availability',str(error)[:120])
  time.sleep(10)
 for path,selector,name in [("",".forest","homepage"),("browse/?view=topics",".directory","topics"),("study/?pmid=43222190",".research-header","reader"),("pdfs/","#pdf-filters label:nth-last-child(1) select","pdfs"),("archive/",".weekday","calendar")]:
  try:
   url="https://push-dose-evidence.com/"+path
   response=t.goto(url,wait_until="domcontentloaded",timeout=15000)
   t.wait_for_selector(selector,timeout=8000)
   t.wait_for_selector('.brand img[src$="folio.svg"]',timeout=5000)
   t.evaluate('document.fonts.ready')
   print("LIVE",name,response.status,t.title(),t.locator("main").inner_text()[:110])
   t.screenshot(path=f"proof/{name}.jpg",quality=90)
  except Exception as e:
   print("BROKEN",name,str(e)[:260])
   t.screenshot(path="proof/error.jpg")
   if not path:break
 b.close()
