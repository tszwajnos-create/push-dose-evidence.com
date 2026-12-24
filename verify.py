import subprocess,glob,shutil
subprocess.run(['python','journal/proofs/render.py'],check=True)
for p in glob.glob('/tmp/?-?*.png'):shutil.copy(p,'proofs/')
