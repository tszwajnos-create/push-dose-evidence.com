import subprocess
subprocess.run(['python','test_fieldbook_browser.py'],check=True)
open('proof/ci.txt','w').write('Fieldbook browser passed')
