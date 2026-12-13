from pathlib import Path
import os,subprocess,time,sys
from build import finalize, MASTER,probe
def waitlog(name,cue):
    for i in range(1800):
        s=(Path('output')/name).read_text(errors='ignore')
        if cue in s:return
        if 'Traceback' in s:raise RuntimeError(s)
        time.sleep(.25)
    raise RuntimeError(name)
waitlog('fiber.log','fiber 480')
finalize()
for i in range(90):
    try:
        if int(probe('assets/cycles60.mp4')['nb_frames'])==480:break
    except Exception:time.sleep(.4)
if MASTER.stat().st_size>20971520:raise RuntimeError('oversize')
commands=[[sys.executable,'source/qa.py',MASTER],[sys.executable,'package.py'],[sys.executable,'source/picture.py','--preview']]
sessions=[subprocess.Popen(c) for c in commands]
for p in sessions:
    if p.wait()!=0:raise RuntimeError(p.args)
