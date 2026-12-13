"""Measure pacing of decoded film, original audio hash, still-text stability and unique frames."""
import cv2 as cv,numpy as np,subprocess,sys,json
from pathlib import Path
from fractions import Fraction
cv.setNumThreads(1)
def qa(path):
    def ff(*cmd):
        return subprocess.check_output(cmd,text=True).strip()
    checks=ff('ffmpeg','-v','error','-xerror','-threads','5','-i',path,'-map','0:v:0','-vf','crop=736:384:584:224','-fps_mode','passthrough','-f','framehash','-hash','adler32','-','-map','0:a:0','-f','null','-')
    samples=[p.split(',')[-1].strip() for p in checks.splitlines() if p.startswith('0,')]
    stream=json.loads(ff('ffprobe','-v','error','-select_streams','v','-show_entries','stream=nb_frames,avg_frame_rate,time_base,duration,width,height:packet=pts','-of','json',path))
    meta=stream['streams'][0];fps=Fraction(meta['avg_frame_rate']);t=Fraction(meta['time_base'])
    pts=sorted(p['pts'] for p in stream['packets'])
    timing=all(x*t==i/fps for i,x in enumerate(pts))
    audio=ff('ffmpeg','-v','error','-i',path,'-map','0:a','-c:a','copy','-f','hash','-')
    print(path,meta,'Pacing:',timing,'Audio',audio,flush=True)
    assert timing and len(samples)==len(pts)==round(38.5*fps)
    frames3d=samples[round(21.5*fps):round(29.5*fps)]
    print('3D centre: different decoded regions',len(set(frames3d)),'of',len(frames3d),flush=True)
    cap=cv.VideoCapture(str(path))
    for label,a,b,x0,y0,x1,y1 in [('clock',2.2,4.90,80,385,605,599),('year',24.6,27.8,75,585,596,815),('title',35.72,37.54,60,280,610,408)]:
        cap.set(cv.CAP_PROP_POS_FRAMES,round(a*fps))
        coords=[]
        for i in range(round(a*fps),round(b*fps)):
            ok,frame=cap.read()
            assert ok
            roi=frame[y0:y1,x0:x1,:]
            v=cv.inRange(roi,(161,161,161),(255,255,255))
            m=cv.moments(v,True)
            coords.append((m['m10']/m['m00'],m['m01']/m['m00']))
        xy=np.array(coords);delta=np.linalg.norm(np.diff(xy,axis=0),axis=1)
        print(label,'spans',np.ptp(xy,axis=0).round(3),'max frame step',round(delta.max(),3),'steps >0.6 px',int((delta>.6).sum()),'of',len(delta),flush=True)
    cap.release()
if __name__=='__main__':
    for p in sys.argv[1:]:qa(p)
