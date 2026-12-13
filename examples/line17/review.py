from pathlib import Path
import sys,json,subprocess
from PIL import Image,ImageOps
import numpy as np
p=Path(__file__).resolve().parent
import cv2 as cv
cv.setNumThreads(1)
v=p/'delivery/Line-17-TikTok.mp4'
s=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json','-i',str(v)]))
m={st['codec_type']:st for st in s['streams']}
assert (m['video']['width'],m['video']['height'],m['video']['avg_frame_rate'],int(m['video']['nb_frames']))==(1080,1920,'30/1',1050)
assert abs(float(s['format']['duration'])-35)<.04 and m['audio']['channels']==2 and m['audio']['codec_name']=='aac'
c=cv.VideoCapture(str(v))
times=[.82,4.90,8.52,11.67,14.8,17.90,21.40,26.8,29.3,31.9,33.2,34.65]
g=Image.new('RGB',(960,1281))
for i,t in enumerate(times):
 c.set(cv.CAP_PROP_POS_MSEC,t*1000);ok,f=c.read();assert ok
 f=cv.resize(f,(240,427),interpolation=cv.INTER_AREA)
 g.paste(Image.fromarray(f[:,:,::-1]),(i%4*240,i//4*427))
g.save(p/'delivery/final-review.jpg',quality=92)
print('Verified final 35 s, 9:16 Full HD, 1050 frames, AAC stereo.')
