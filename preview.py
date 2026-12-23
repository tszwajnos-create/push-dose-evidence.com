from pathlib import Path
import socket,ssl,http.client
from playwright.sync_api import sync_playwright
Path("proof").mkdir(exist_ok=True)
with sync_playwright() as p:
 b=p.chromium.launch(executable_path="/usr/bin/google-chrome",args=["--no-sandbox"])
 t=b.new_page(viewport={"width":1440,"height":960})
 for host,path in [('push-dose-evidence.com','/'),('www.push-dose-evidence.com','/'),('tszwajnos-create.github.io','/push-dose-evidence.com/')]:
  try:
   print('LIVE DNS',host,socket.gethostbyname_ex(host))
   c=http.client.HTTPSConnection(host,timeout=10)
   c.request('GET',path)
   resp=c.getresponse()
   print('LIVE HTTP',host,resp.status,resp.getheader('Location'))
   if resp.status==200:
    t.goto('https://'+host+path)
    t.wait_for_selector('.brand img[src$="folio.svg"]',timeout=8000)
    print('LIVE verified',host,t.title())
    t.screenshot(path='proof/'+host+'.jpg')
  except Exception as e:print('BROKEN',host,str(e)[:280])
 b.close()
Path("proof/result.txt").write_text("See workflow log for HTTPS results.")
