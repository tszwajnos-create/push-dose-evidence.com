from urllib.request import urlopen
from pathlib import Path
for name in ['newsreader','source-sans-3']:
 for style in ['regular','italic','license']:
  leaf='LICENSE' if style=='license' else 'files/'+name+'-latin-wght-'+('normal' if style=='regular' else style)+'.woff2'
  try:
   d=urlopen('https://cdn.jsdelivr.net/npm/@fontsource-variable/'+name+'/'+leaf,timeout=14).read()
   assert d[:4]==b'wOF2' or b'FONT LICENSE' in d.upper()
   Path('proofs/'+name+'-'+style+('.txt' if style=='license' else '.woff2')).write_bytes(d)
   print('VERIFY',name,style,len(d))
  except Exception as e:print('FAIL',name,style,e)