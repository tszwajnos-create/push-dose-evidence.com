import subprocess,json
subprocess.run(['python','update.py'],check=True)
d=json.load(open('reports.json'))['reports'][0]
print('VERIFY',d['date'],d['note'][:600])
json.dump(d,open('proof/sweep.json','w'))
