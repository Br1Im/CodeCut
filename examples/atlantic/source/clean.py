"""Centred, edge-aware noise reduction. Every output originates at a Cycles frame.
No interpolation, motion estimation, skipped frames, or synthesized in-betweens."""
import cv2 as cv,numpy as np,functools,sys,os,time
from pathlib import Path
os.chdir(Path(__file__).resolve().parents[1]);cv.setNumThreads(1)
BASE=Path('frames');DST=Path('clean');DST.mkdir(exist_ok=True)
@functools.lru_cache(maxsize=12)
def load(i):
    p=BASE/f'{i:03}.jpg'
    if not p.is_file():raise FileNotFoundError(p)
    return cv.GaussianBlur(cv.imread(str(p)),(3,3),.78)
def clean(i,n=480):
    src=load(i);r=src.astype(np.float32)*1.5
    for j in [1,2,3]:
        r+=.75*load(max(i-j,0))+.75*load(min(i+j,n-1))
    mean=np.uint8(np.clip(r/6+.5,0,255))
    fg=cv.medianBlur(src,3)
    # Spatial filter only if neighbours are dissimilar (moving ridges, highlights).
    d=cv.absdiff(cv.cvtColor(mean,cv.COLOR_BGR2GRAY),cv.cvtColor(fg,cv.COLOR_BGR2GRAY))
    m=cv.GaussianBlur(np.clip((d.astype(np.float32)-10)/26,0,1),(3,3),.73)
    m=cv.merge([m]*3)
    merged=np.uint8(mean*(1-m)+fg*m)
    filt=cv.bilateralFilter(cv.medianBlur(merged,3),7,121,2.45)
    detail=cv.addWeighted(filt,1.5,cv.GaussianBlur(filt,(9,9),2.6),-.50,0)
    return detail
if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='--sample':
        i=16
        b=clean(i)
        cv.imwrite('output/detail.jpg',np.vstack((load(i)[220:720,550:1360],b[220:720,550:1360])),[cv.IMWRITE_JPEG_QUALITY,96])
    else:
        n=480
        for i in range(n):
            dest=DST/f'{i:03d}.png'
            if dest.is_file():continue
            if '--wait' in sys.argv:
                newest=BASE/f'{min(i+4,n-1):03d}.jpg'
                for j in range(120):
                    if newest.is_file():break
                    time.sleep(.5)
                else:raise FileNotFoundError(newest)
                if i>=n-5:time.sleep(.12)
            q=clean(i,n)
            part=dest.with_suffix('.partial.png')
            if not cv.imwrite(str(part),q,[cv.IMWRITE_PNG_COMPRESSION,1]):raise IOError(dest)
            os.replace(part,dest)
            if i%30==0:print(i,flush=True)
