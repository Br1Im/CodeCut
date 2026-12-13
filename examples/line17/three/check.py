import numpy as np,subprocess as sp,sys,json
from PIL import Image,ImageDraw
for f,n,t,frames in [('A',345,0,[0,18,25,45,84,86,120,164,203,251,281,342]),('C',300,25,[2,34,41,52,77,87,135,187,190,205,256,269])]:
 if f not in sys.argv:continue
 md=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v','-show_entries','stream=nb_frames,duration,r_frame_rate,width,height','-of','json',f+'.mp4']))['streams'][0]
 print(f,md)
 assert int(md['nb_frames'])==n and md['r_frame_rate']=='30/1'
 proc=sp.Popen(['ffmpeg','-v','error','-threads','1','-i',f+'.mp4','-filter_threads','1','-vf','scale=252:448:flags=lanczos','-pix_fmt','rgb24','-f','rawvideo','-'],stdout=sp.PIPE)
 size=252*448*3
 changes=[];sheet=Image.new('RGB',(252*6,448*2))
 for i in range(n):
  rgb=proc.stdout.read(size);assert len(rgb)==size;i16=np.frombuffer(rgb,dtype='u1').astype('i2')
  if i>0: changes.append(np.abs(i16-last).mean())
  last=i16
  if i in frames:
   I=Image.frombytes('RGB',(252,448),rgb);ImageDraw.Draw(I).text((7,6),'%.3f'%(t+i/30),fill='white')
   r=frames.index(i);sheet.paste(I,(r%6*252,r//6*448))
 assert not proc.stdout.read(1); assert proc.wait()==0
 print('Mean abs. difference vs previous: min,median,max',np.round(np.percentile(changes,[0,50,100]),3),'; duplicate frames',np.count_nonzero(np.array(changes)<=.03))
 sheet.save(f+'-preview.jpg',quality=96)

