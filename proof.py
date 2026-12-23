import http.client,socket
for host,path in [('push-dose-evidence.com','/'),('www.push-dose-evidence.com','/'),('tszwajnos-create.github.io','/push-dose-evidence.com/')]:
 try:
  print('DNS',host,socket.gethostbyname_ex(host))
  c=http.client.HTTPSConnection(host,timeout=10);c.request('GET',path)
  resp=c.getresponse(); print('HTTPS',host,resp.status,resp.getheader('Location'))
 except Exception as e:print('HTTPS',host,str(e)[:230])

from pathlib import Path
Path("proof").mkdir(exist_ok=True)
Path("proof/result.txt").write_text("See checks in build log.")
for cls in [http.client.HTTPSConnection,http.client.HTTPConnection]:
 try:
  c=cls('push-dose-evidence.com',timeout=12)
  c.request('GET','/?revision=30e4b889')
  resp=c.getresponse()
  print('LIVE',cls.__name__,resp.status,resp.getheader('Location'),'release marker',b'20261223atlas' in resp.read())
 except Exception as e:print('LIVE',str(e)[:230])

import hashlib
for fn in ['app.js','reader.js','browse.js','study.js','styles.css','archive.css','folio.svg']:
 try:
  c=http.client.HTTPConnection('push-dose-evidence.com',timeout=6)
  c.request('GET','/'+fn+'?release=30e4b889')
  r=c.getresponse()
  print('VERIFY',fn,r.status,'matches release',hashlib.sha256(r.read()).digest()==hashlib.sha256(Path(fn).read_bytes()).digest())
 except Exception as e:print('LIVE',str(e)[:150])