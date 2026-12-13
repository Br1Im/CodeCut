"""If Blender is currently rendering, process each denoised frame after it arrives."""
from pathlib import Path
import time,os
import picture as edit
def monitor(t,u,s):
    frame=round(t*edit.fps)
    f=Path('clean')/f'{frame:03}.png'
    if not f.exists():
        for i in range(160):
            time.sleep(.25)
            if f.is_file():break
        else:raise FileNotFoundError(f)
        time.sleep(.12)
    return edit.fiber(t,u,s)
if __name__=='__main__':
    edit.SHOTS['fiber']=monitor
    edit.render(4)
