"""Frame-level composition: native geometry, editorial type, soft optical transitions."""
import os,sys,subprocess,math,json
from pathlib import Path
import numpy as np
from PIL import Image,ImageFont,ImageDraw,ImageFilter
ROOT=Path(__file__).resolve().parent
import cv2 as cv
cv.setNumThreads(1)
W,H=1080,1920;FPS=30
FONTS=ROOT / 'motion' / 'fonts'
colors={'cream':(242,236,215),'amber':(240,185,109),'line':(137,101,63),'cyan':(167,208,203),'label':(197,196,171),'dark':(12,21,24)}
FONT={
 'caption':ImageFont.truetype(str(ROOT/'fonts'/'Inter_700Bold.ttf'),48),
 'reveal':ImageFont.truetype(str(FONTS/'Oswald_700Bold.ttf'),95),
 'title':ImageFont.truetype(str(FONTS/'Oswald_700Bold.ttf'),117),
 'digits':ImageFont.truetype(str(FONTS/'Oswald_700Bold.ttf'),160),
 'lab':ImageFont.truetype(str(FONTS/'IBMPlexSans_700Bold.ttf'),22),
 'small':ImageFont.truetype(str(FONTS/'IBMPlexSans_400Regular.ttf'),19),
 'small2':ImageFont.truetype(str(FONTS/'IBMPlexSans_700Bold.ttf'),25),
}
def smooth(x):
 x=min(1.,max(0.,x));return x*x*(3-2*x)
def ease(x):
 x=min(1.,max(0.,x));return 1-(1-x)**3
def o(f,a,b,fade=.2):
 return smooth((f-a)/fade)*smooth((b-f)/fade)
def sprite(im):
 a=np.asarray(im)
 return a[:,:,:3][:,:,::-1].copy(), a[:,:,3:4].copy()
def blit(im,over,x,y,alpha=1.):
 if alpha<0.003:return
 rgb,mask=over; h,w=rgb.shape[:2]; x=int(round(x));y=int(round(y))
 if x<0 or y<0 or x+w>W or y+h>H:return
 box=im[y:y+h,x:x+w]
 z=np.uint16(round(256*min(1.,alpha)))
 m=(mask.astype(np.uint16)*z)>>8
 box[:]=(((box.astype(np.uint16)*(255-m))+(rgb.astype(np.uint16)*m)+127)//255).astype(np.uint8)
def glyphs(text,size,fill,anchor='lt'):
 f=FONT[size]
 b=f.getbbox(text,anchor=anchor)
 ww,hh=b[2]-b[0]+22,b[3]-b[1]+24
 im=Image.new('RGBA',(ww,hh)); dr=ImageDraw.Draw(im)
 dr.text((11-b[0],12-b[1]),text,font=f,fill=fill,anchor=anchor)
 return sprite(im)
def plate(text,size='lab',tone='cream',bg=(14,22,22,223),rail=True,pad=16):
 f=FONT[size]; w=int(f.getlength(text))+2*pad+18;h=49 if size in ('lab','small','small2') else 64
 im=Image.new('RGBA',(w,h)); d=ImageDraw.Draw(im)
 d.rounded_rectangle((0,0,w-1,h-1),radius=6,fill=bg,outline=(152,137,104,75),width=1)
 if rail:d.rectangle((0,9,2,h-10),fill=(*colors['amber'],229))
 d.text((pad+4,h//2-1),text,font=f,fill=colors[tone],anchor='lm')
 return sprite(im)
def caption(t,hi,large=False):
 f=FONT['reveal' if large else 'caption']
 lines=t.split('\n'); heights=77 if large else 64; pad=38
 w=int(max(f.getlength(s) for s in lines))+2*pad
 h=heights*len(lines)+35
 base=Image.new('RGBA',(w,h))
 # Soft black occlusion only behind the words: image remains visible.
 sh=Image.new('L',(w,h))
 ImageDraw.Draw(sh).rounded_rectangle((8,7,w-9,h-7),radius=22,fill=155 if large else 188)
 sh=sh.filter(ImageFilter.GaussianBlur(12))
 under=Image.new('RGBA',(w,h),(4,7,9,0));under.putalpha(sh);base=Image.alpha_composite(base,under)
 dr=ImageDraw.Draw(base)
 for k,line in enumerate(lines):
   xpos=(w-f.getlength(line))/2
   y=16+k*heights
   a=line.casefold().find(hi.casefold()) if hi else -1
   dr.text((xpos,y),line,font=f,fill=colors['cream'],stroke_width=1,stroke_fill=(14,16,16,140),anchor='lt')
   if a>=0:
     pre=line[:a]; key=line[a:a+len(hi)]
     dr.text((xpos+f.getlength(pre),y),key,font=f,fill=colors['amber'],stroke_width=1,stroke_fill=(14,16,16,140),anchor='lt')
 if len(lines)==2:dr.line((w//2-17,h-9,w//2+17,h-9),fill=(234,187,115,130),width=2)
 return sprite(base)
subs=[(a,b,caption(txt,em,txt=='Её собственное.'),txt) for a,b,txt,em in json.loads((ROOT/'captions.json').read_text('utf8'))]
intro=glyphs('03:17','digits',colors['cream'])
intro_s=glyphs('ВХОДЯЩИЙ ЗВОНОК','lab',colors['amber'])
case=plate('ЛИНИЯ 17  /  ВЫМЫШЛЕННОЕ ДЕЛО',tone='label')
top_tags=[
 (3.25,5.95,plate('СТАТУС ЛИНИИ: ОТКЛЮЧЕНА',tone='amber')),
 (8.48,10.97,plate('СОВПАДЕНИЕ  /  АРХИВ',tone='label')),
 (19.8,23.79,plate('СИГНАЛ 03  /  НЕТ ГОЛОСА',tone='amber')),
]
climax_label=plate('СИГНАЛ 03  /  ОБНАРУЖЕН ГОЛОС',tone='cyan')
end=glyphs('ЛИНИЯ 17','title',colors['cream'])
end_sub=glyphs('ВЫМЫШЛЕННАЯ ИСТОРИЯ','lab',colors['label'])
end_canvas=np.zeros((H,W,3),np.uint8)
shade_bottom=np.linspace(0,1,365,dtype=np.float32)**1.85
shade_bottom=np.rint(256*(1-.35*shade_bottom)).astype(np.uint16)[:,None,None]
light=np.indices((H,W),dtype=np.float32)
cx,cy=W*.50,H*.46
r=np.sqrt(((light[1]-cx)/(W*.67))**2+((light[0]-cy)/(H*.51))**2)
# A little constant vignette, not a digital shake. Useful for luminance matching the acts.
mask=np.uint16(np.clip(256*(1-.105*np.clip((r-.50)/.78,0,1)),0,256))[:,:,None]
clock_cache={}
def tint_frame(f):
 # Keep existing art colors; use a fixed mask plus a soft bottom exposure falloff.
 f[:]=(f.astype(np.uint16)*mask>>8).astype(np.uint8)
 f[-365:] = (f[-365:].astype(np.uint16)*shade_bottom>>8).astype(np.uint8)
def rings(f,t,at,dt=.35):
 # Single lens-shaped mask and expanding thin ring; no hard flash or global strobe.
 d=t-at
 if abs(d)>dt:return
 alpha=(1-abs(d)/dt)
 sc=(d+dt)/(2*dt)
 radius=int(102+468*ease(sc))
 # A little darkness at the cut for a match to tape/hardware lens.
 k=int(256*(1-.27*alpha*alpha))
 f[:]=np.uint8((f.astype(np.uint16)*k)>>8)
 p=(W//2,910 if at<20 else 887)
 c=(round(42*alpha),round(81*alpha),round(131*alpha))
 if alpha>.06:
   cv.circle(f,p,radius,c,2,cv.LINE_AA)
   cv.ellipse(f,p,(radius+9,radius+9),0,205,293,(48,79,119),1,cv.LINE_AA)
def editorial(f,t):
 tint_frame(f)
 rings(f,t,11.50)
 rings(f,t,25)
 # Corner index and horizontal slit. The phone rings immediately behind it.
 if t<34.35:
   v=smooth((t-.05)/.55)*smooth((34.35-t)/.35)
   blit(f,case,75,126,v*.88)
   cv.line(f,(80,188),(166+int(55*v),188),(64,78,88),2,cv.LINE_AA)
 if t<2.70:
   b=o(t,.01,2.70,.32);q=ease(t/.38)
   blit(f,intro_s,84,246,b)
   blit(f,intro,70+round(10*(1-q)),278,b)
   # A moving amber tracer, registered on the static type.
   length=round(295*ease((t-.20)/.49))
   if b>.06 and length>1:cv.line(f,(89,471),(89+length,471),(65,124,187),3,cv.LINE_AA)
 for start,stop,label in top_tags:
   b=o(t,start,stop,.26)
   if b>0:blit(f,label,75+round(15*(1-ease((t-start)/.25))),205,b*.88)
 if 29.5<t<33.89:
   b=o(t,29.52,33.89,.36)
   blit(f,climax_label,75,206,b)
   # Twin indicator pulses at the handset edge, far below flash luminance.
   p=round(4+3*smooth((t-29.95)/.6))
   if b>.15:
    cv.circle(f,(101,273),p,(37,84,151),-1,cv.LINE_AA)
    cv.line(f,(116,273),(146+int(b*38),273),(53,76,108),1,cv.LINE_AA)
 for a,b,s,phrase in subs:
  if a<=t<b:
   w=s[0].shape[1]
   if phrase=='Её собственное.':
    # Freeze typography in screen space as camera and handset continue underneath.
    spp=o(t,a,b,.22)
    blit(f,s,(W-w)//2,1427,spp)
   else:blit(f,s,(W-w)//2,1420 if '\n' not in phrase else 1392,o(t,a,b,.12))
 if t>=33.85:
   k=int(256*(1-.86*smooth((t-33.85)/.38)))
   f[:]=np.uint8((f.astype(np.uint16)*k)>>8)
   q=smooth((t-34.02)/.30)
   blit(f,end,(W-end[0].shape[1])//2,800,q)
   blit(f,end_sub,(W-end_sub[0].shape[1])//2,951,q*.76)
 return f
def empty(t):
 f=np.zeros((H,W,3),np.uint8)
 f[:,:]=(32,27,19)
 return f
def movie(src):
 c=cv.VideoCapture(str(src))
 if not c.isOpened():raise RuntimeError('Could not decode '+str(src))
 return c
def render():
 paths=[ROOT/'three/A.mp4',ROOT/'motion/B.mp4',ROOT/'three/C.mp4']
 durations=[345,405,300]
 out=ROOT/'delivery/picture.mp4';tmp=out.with_name('picture.tmp.mp4')
 out.parent.mkdir(exist_ok=True)
 cmd=['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r','30','-i','-',
      '-an','-c:v','libx264','-preset','veryfast','-threads','2','-crf','19','-maxrate','4100k','-bufsize','8300k','-force_key_frames','11.5,25','-pix_fmt','yuv420p','-movflags','+faststart',str(tmp)]
 enc=subprocess.Popen(cmd,stdin=subprocess.PIPE);i=0
 try:
  for path,n in zip(paths,durations):
   vc=movie(path)
   rate=vc.get(cv.CAP_PROP_FPS)
   if abs(rate-FPS)>.15:raise RuntimeError(f'{path.name} rendered at {rate} fps')
   for _ in range(n):
    ok,f=vc.read()
    if not ok: raise RuntimeError(f'{path.name} truncated at frame {_}')
    if f.shape[:2]!=(H,W):
     x,y=f.shape[:2]
     if abs(y/x-W/H)>.012:raise RuntimeError(f'{path.name} not 9:16')
     f=cv.resize(f,(W,H),interpolation=cv.INTER_CUBIC)
    f=editorial(f,i/FPS);enc.stdin.write(f.tobytes());i+=1
    if i%90==0:print('composed',i,flush=True)
   vc.release()
 finally:
  enc.stdin.close();rc=enc.wait()
 if rc or i!=1050:raise RuntimeError(f'encoder status {rc}, frames {i}')
 tmp.replace(out)
 print(out,i,flush=True)
if __name__=='__main__':
 if '--test' in sys.argv:
  for i,t in enumerate([.85,4.4,8.9,14.6,20.2,29.9,32.0,34.6]):
   x=editorial(empty(t),t); cv.imwrite(str(ROOT/'delivery'/f'layout-{i}.jpg'),cv.resize(x,(324,576)))
 else:render()
