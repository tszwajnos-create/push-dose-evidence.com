import surveillance as s,shutil
s.refresh("probe")
for n,url in s.FEEDS.items():
 try:
  r=s.request_bytes(url)
  print('VERIFY',n,str(r[:150]),str(s.parse_feed(r,n))[:250])
 except Exception as e:print('FAIL',n,str(e))
shutil.copy("surveillance.json","proof/check.json")
