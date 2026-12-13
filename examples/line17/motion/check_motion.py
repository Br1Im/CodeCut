"""Decode the final B reel and verify duration, cadence and nonrepetition."""
import cv2 as cv
import numpy as np
from pathlib import Path
import subprocess,json
cv.setNumThreads(1)
src=Path(__file__).with_name('B.mp4')
meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries','stream=codec_type,width,height,avg_frame_rate,duration,nb_frames','-of','json',str(src)]))['streams']
assert len(meta)==1 and meta[0]['codec_type']=='video',meta
m=meta[0];assert (m['width'],m['height'],m['avg_frame_rate'],m['nb_frames'])==(1080,1920,'30/1','405'),m
assert abs(float(m['duration'])-13.5)<.0001,m
seq=cv.VideoCapture(str(src),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,1])
assert seq.isOpened()
prev=None; diff=[]
while True:
    ok,frame=seq.read()
    if not ok:break
    thumb=cv.resize(frame,(270,480),interpolation=cv.INTER_AREA)
    if prev is not None:diff.append(float(cv.absdiff(thumb,prev).mean()))
    prev=thumb
seq.release()
assert len(diff)==404 and min(diff)>0,diff
print('OK',meta, 'MAD Min/Median/Max:',np.round((min(diff),np.median(diff),max(diff)),3))
