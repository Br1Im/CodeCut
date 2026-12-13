"""Atlantic Motion 60. All geometry evaluated at output time. No frame interpolation."""
from pathlib import Path
import cv2 as cv,numpy as np,math,sys,os,json,subprocess,functools,argparse
from concurrent.futures import ProcessPoolExecutor
from PIL import Image,ImageDraw,ImageFont
from math import sin,cos,pi,exp
os.chdir(Path(__file__).resolve().parents[1]);cv.setNumThreads(1)
W,H=1920,1080;AA=cv.LINE_AA
J=json.loads(Path('scenes.json').read_text('utf-8'));fps=J['fps'];scenes=J['scenes']
O=Path('output');O.mkdir(exist_ok=True)
paper=(231,235,236);warm=(85,163,246);red=(43,55,218);ice=(244,210,111);dark=(27,29,30)
def clamp(t):return min(1,max(0,t))
def smooth(t):
    x=clamp(t);return x*x*(3-2*x)
def ease(t):return 1-(1-clamp(t))**3
def affine(cx,cy,ox,oy,z,deg=0):
    m=cv.getRotationMatrix2D((cx,cy),deg,z)
    m[0,2]+=ox-cx;m[1,2]+=oy-cy
    return m
def cam(a,x,y,z,deg=0):
    h,w=a.shape[:2];m=affine(x*w/W,y*h/H,W/2,H/2,z*W/w,deg)
    return cv.warpAffine(a,m,(W,H),borderMode=cv.BORDER_REFLECT_101)
def mxy(mat,pt):return tuple(mat @ np.array([*pt,1.0]))
def fixed(x,y):return round(x*256),round(y*256)
def move(x):return smooth(x)*.66+.34*clamp(x)
def drift(a,b,t):return a+(b-a)*t
def shade(a,factor):
    if factor>.999 and factor<1.001:return a
    return cv.convertScaleAbs(a,alpha=max(.0,factor))
def glow(a,pt,radius,color,g=1,squeeze=1):
    if g<=0:return
    x,y=pt;rx=max(2,round(radius));ry=max(1,int(rx*squeeze))
    x0=max(round(x)-rx,0);x1=min(round(x)+rx,W);y0=max(round(y)-ry,0);y1=min(round(y)+ry,H)
    if x0>=x1 or y0>=y1:return
    u=((np.arange(x0,x1,dtype=np.float32)-x)/rx)**2
    v=((np.arange(y0,y1,dtype=np.float32)-y)/ry)**2
    mat=1-(u[None,:]+v[:,None]);mat=np.maximum(mat,0)**3
    area=a[y0:y1,x0:x1]
    cv.add(area,np.uint8(np.minimum(mat[:,:,None]*np.float32(color)*g,255)),dst=area)
def flare(a,x,y,g=.9,color=ice):
    for rad,s,fac in ((140,.75,.19),(75,.76,.53),(32,1,1.1),(14,.9,1.3),(242,.022,.36)):
        glow(a,(x,y),rad,color,g*fac,s)
    if g>.7:cv.circle(a,fixed(x,y),2*256,(255,255,255),-1,AA,8)
@functools.lru_cache(maxsize=48)
def font(f,size):
    fonts=['oswald/Oswald_700Bold.ttf','oswald/Oswald_400Regular.ttf','inter/Inter_700Bold.ttf','inter/Inter_400Regular.ttf']
    return ImageFont.truetype('assets/fonts/'+fonts[f],size)
@functools.lru_cache(maxsize=160)
def mask(s,size,f=0,space=0):
    F=font(f,size)
    if space:
        w=round(sum(F.getlength(c)+space for c in s))+10
    else:w=round(F.getlength(s))+12
    a=Image.new('L',(w,size*2+20));d=ImageDraw.Draw(a);x=3
    if space:
        for c in s:
            d.text((round(x),size*1.5),c,font=F,fill=255,anchor='ls');x+=F.getlength(c)+space
    else:d.text((x,size*1.5),s,font=F,fill=255,anchor='ls')
    return np.array(a.crop(a.getbbox()))
def text(a,s,x,y,size,c=paper,f=0,space=0,alpha=1,anchor='l',reveal=1):
    if alpha<=0 or not s or reveal<=0:return
    z=mask(s,size,f,space);h,w=z.shape
    x=round(x-w*{'l':0,'r':1,'c':.5}[anchor]);y=round(y)
    x0=max(0,x);y0=max(0,y);x1=min(a.shape[1],x+round(w*clamp(reveal)));y1=min(a.shape[0],y+h)
    if x0>=x1 or y0>=y1:return
    b=a[y0:y1,x0:x1];m=z[y0-y:y1-y,x0-x:x1-x].astype(np.float32)[:,:,None]*(min(1,alpha)/255)
    b[:]=b*(1-m)+np.float32(c)*m
def tag(a,s,x,y,size=23,fg=paper,bg=dark,f=2,space=3,opacity=1,anchor='l'):
    if opacity<=0:return
    z=mask(s,size,f,space);h,w=z.shape
    x=round(x-w*{'l':0,'r':1,'c':.5}[anchor]);y=round(y)
    if x>=W or y>=H or x+w<=0 or y+h<=0:return
    roi=a[max(y-14,0):y+h+14,max(0,x-18):x+w+18]
    cv.addWeighted(roi,1-opacity,np.full_like(roi,bg),opacity,0,dst=roi)
    text(a,s,x,y,size,fg,f,space,opacity)
def line(a,x,y,x2,y2,c,thickness=2):
    cv.line(a,fixed(x,y),fixed(x2,y2),c,thickness,AA,8)
def graincloud(seed=640):
    R=np.random.default_rng(seed)
    return R.uniform(0,1,(126,6))
DUST=graincloud()
def dust(a,t,amount=1,color=(80,110,135),flow=1):
    for x,y,z,phi,sz,theta in DUST[:int(amount*len(DUST))]:
        dx=((x*2040+t*flow*(z*40-4)+12*sin(t+theta*6))%2040)-60;dy=((y*1190-t*(3+15*z)+17*sin(phi*6+t*z))%1190)-55
        k=(.61+.28*cos(t*1.6+theta*6))*(.5+.45*z)
        if sz>.855:glow(a,(dx,dy),3+9*z,color,k*.38)
        elif 3<dy<H-2 and 3<dx<W-2:
            yy,xx=round(dy),round(dx);p=a[yy,xx]
            cv.circle(a,fixed(dx,dy),256,tuple(int(min(255,p[q]+color[q]*k*.55)) for q in range(3)),-1,AA,8)
def vignette(a,f=.65):
    v=vig(round(f*100))
    cv.multiply(a,v,dst=a,scale=1/255)
@functools.lru_cache(maxsize=20)
def vig(n):
    x=(np.arange(W,dtype=np.float32)-960)/960;y=(np.arange(H,dtype=np.float32)-540)/540
    r=(x[None,:]**2+y[:,None]**2)/2
    q=1-n/100*(r**1.25)
    return cv.merge([np.uint8(255*np.maximum(.04,q))]*3)
@functools.lru_cache(maxsize=6)
def static(name):
    a=cv.imread('assets/'+name);assert a is not None,name
    return a
def drums(a,end,x,y,size,clock,alpha=1,first=None):
    """Fixed cells. Pitch is independent of every digit's optical width.
    Settle vertically through an antialiased aperture; no counter flicker."""
    c=0
    base=mask('8',size);height=base.shape[0]+16
    for i,d in enumerate(end):
        glyph=mask(d,size)
        w=round(size*(.53 if d!=':' else .22))
        lane=np.zeros((height,w),np.uint8)
        f=smooth((clock-i*.094)/.68)
        def paint(mark,top):
            g=mask(mark,size);gh,gw=g.shape
            M=np.float32([[1,0,(w-gw)/2],[0,1,(height-gh)/2+top]])
            cv.max(lane,cv.warpAffine(g,M,(w,height)),dst=lane)
        if first and first[i]==d:paint(d,0)
        else:
            if first and f<1:paint(first[i],-height*f)
            if f>0:paint(d,(1-f)*height)
        lane[:6]=lane[:6]*np.linspace(0,1,6)[:,None]
        lane[-6:]=lane[-6:]*np.linspace(1,0,6)[:,None]
        v=lane.astype(np.float32)[:,:,None]*(alpha/255)
        roi=a[y:y+height,x+c:x+c+w];roi[:]=roi*(1-v)+v*np.float32(paper)
        c+=w

def key(t,u,s):
    e=move(u)
    a=cam(static('key.png'),954+18*e,538+6*e,1.02+.089*e)
    vignette(a,.42);dust(a,t,.55,flow=.68)
    glow(a,(1730-290*e,300),440,(11,47,114),.14+.15*sin(pi*e))
    x=136;y=390;h=smooth((t+.03)/.62)
    line(a,x,y-54,x+291*h,y-54,warm,3)
    text(a,s['label'],x,y-34,23,warm,2,4,h)
    drums(a,s['line'],x-12,y+7,198,t+.02)
    yy=y+229
    for i in range(50):
        k=smooth((t-.35-i*.026)/.22)
        if k:
            line(a,x+i*8.95,yy,x+i*8.95,yy+k*(17 if i%7==0 else 6),warm if i%7==0 else (108,132,142),1)
    text(a,'ЧАСЫ',x,yy+40,16,paper,2,4,smooth((t-.58)/.45))
    text(a,'МИНУТЫ',x+436,yy+40,16,paper,2,4,smooth((t-1.10)/.4),'r')
    # A glint follows the brass, staying away from the face of the clock.
    k=smooth((t-1.38)/3.18)
    glow(a,(980+680*k,532-31*k),197,(18,52,93),sin(pi*k)*.32,.37)
    return shade(a,.65+.35*smooth(t/.32))
@functools.lru_cache(maxsize=3)
def card(which):
    if which==0:
        q=static('polka.jpg')[267:590,98:646];title='«НИАГАРА» И «АГАМЕМНОН»';key='01'
    else:
        q=static('laying.jpg')[100:656,67:969];title='ПРОКЛАДКА КАБЕЛЯ';key='02'
    w=750;h=round(w*q.shape[0]/q.shape[1]);z=cv.resize(q,(w,h),interpolation=cv.INTER_CUBIC)
    m=cv.cvtColor(z,cv.COLOR_BGR2GRAY);z=cv.addWeighted(z,.54,cv.cvtColor(m,cv.COLOR_GRAY2BGR),.46,0)
    ret=np.full((h+111,w+46,3),(195,216,230),np.uint8);ret[21:h+21,23:-23]=z
    text(ret,key,26,h+54,29,(49,54,164),0)
    text(ret,title,99,h+56,21,(35,38,38),2,2)
    line(ret,73,h+43,73,h+86,(119,132,140),2)
    A=np.random.default_rng(42).normal(0,3.8,ret.shape[:2]);return np.uint8(np.clip(ret.astype(np.float32)+A[:,:,None],0,255))
@functools.lru_cache(maxsize=4)
def deskprint(which,angle,zoom):
    if which==2:
        q=np.full((99,830,3),(193,215,233),np.uint8)
        text(q,'ВИКТОРИЯ',32,31,42,(36,38,43),0,1)
        text(q,'ДЖЕЙМС БЬЮКЕНЕН',800,31,42,(36,38,43),0,1,1,'r')
        line(q,260,52,383,52,red,4);line(q,383,52,367,39,red,4);line(q,383,52,367,65,red,4)
    else:q=card(which)
    h,w=q.shape[:2];theta=math.radians(angle)
    W0=math.ceil(zoom*(w*abs(cos(theta))+h*abs(sin(theta))))+142
    H0=math.ceil(zoom*(h*abs(cos(theta))+w*abs(sin(theta))))+142
    m=affine(w/2,h/2,W0//2,H0//2,zoom,angle)
    b=cv.warpAffine(q,m,(W0,H0),borderMode=cv.BORDER_REPLICATE)
    mask=cv.warpAffine(np.full((h,w),255,np.uint8),m,(W0,H0))
    M=m.copy();M[:,2]+=[9,19]
    shadow=cv.warpAffine(np.full((h,w),200,np.uint8),M,(W0,H0))
    shadow=cv.GaussianBlur(shadow,(71,71),14)
    def mul(arr,g):return cv.multiply(arr,cv.merge([g]*3),scale=1/255)
    trans=cv.multiply(255-shadow,255-mask,scale=1/255)
    return mul(b,mask),cv.merge([trans]*3),mxy(m,(w/2,23))
def printcard(a,which,cx,cy,angle,zoom,h):
    img,inv,pin=deskprint(which,angle,zoom);bh,bw=img.shape[:2]
    bx=cx-bw//2;by=cy-bh//2
    assert bx>=0 and by>=0 and bx+bw<=W and by+bh<=H,(bx,by,bw,bh)
    if h>0:
        area=a[by:by+bh,bx:bx+bw]
        if h<1:
            M=np.float32([[1,0,0],[0,1,(1-h)*42]])
            img=cv.warpAffine(img,M,(bw,bh));inv=cv.warpAffine(inv,M,(bw,bh),borderValue=(255,)*3)
        layer=cv.add(img,cv.multiply(area,inv,scale=1/255))
        cv.addWeighted(area,1-h,layer,h,0,dst=area)
    return bx+pin[0],by+pin[1]
def pushpin(a,pt,scale=1):
    x,y=pt
    if scale<=0:return
    for ox,oy,r,c in [(4,9,17,(23,27,42)),(1,3,16,(34,38,104)),(0,0,14,(40,58,189)),(-2,-3,10,(61,79,224)),(-5,-6,3,(164,187,255))]:
        cv.circle(a,fixed(x+ox*scale,y+oy*scale),round(256*r*scale),c,-1,AA,8)
def thread(a,p1,p2,progress=1,bend=-30,th=7):
    points=np.linspace(0,clamp(progress),158)
    x=drift(p1[0],p2[0],points);y=drift(p1[1],p2[1],points)+bend*np.sin(points*pi)
    p=np.rint(np.stack((x,y),axis=1)*256).astype('int32')
    for offset,c,w in (([3,7],(34,39,58),th-2),([0,0],(25,33,133),th+2),([-1,-1],(37,49,208),th),([-2,-2],(84,101,251),1)):
        cv.polylines(a,[p+np.int32(offset)*256],False,c,w,AA,8)
    return x[-1],y[-1]
def atlas(t):
    # One shared registration through the desk/map edit. Zero terminal velocity.
    k=smooth((t-7)/3.26);e=smooth(t/7)
    mat=affine(1330+47*e-140*k,731-7*e-15*k,960,540,1.029+.072*e-.085*k,2.4-2.4*e)
    return cv.warpAffine(static('atlas.jpg'),mat,(W,H),borderMode=cv.BORDER_REFLECT),mat
def evidence(t,u,s):
    surface,_=atlas(t);exit=smooth((t-6.28)/.72)
    a=shade(surface,.395);vignette(a,.82)
    h1=smooth((t+.09)/.64);h2=smooth((t-1.22)/.67)
    c1=printcard(a,0,545,553,5,.975,h1)
    c2=printcard(a,1,1375,544,-4,.959,h2)
    p=smooth((t-2.04)/1.56)
    if p>0:thread(a,c1,c2,p,bend=58,th=6)
    pushpin(a,c1,smooth((t-.52)/.17));pushpin(a,c2,smooth((t-1.82)/.17))
    mx=156;y=108
    text(a,s['line'],mx,y,84,paper,0,1,smooth((t-.15)/.60))
    line(a,mx,y+97,mx+350*smooth((t-.4)/.87),y+97,red,6)
    text(a,'БИБЛИОТЕКА КОНГРЕССА США     /     ЛИТОГРАФИИ',1760,964,17,(198,201,211),2,3,smooth((t-2.1)/.45),'r')
    v=smooth((t-3.61)/.64)
    if v:
        printcard(a,2,965,891,0,1,v)
        tag(a,s['label'],965,825,18,paper,(32,48,171),2,4,smooth((t-4.1)/.34),'c')
    if exit:
        vignette(surface,.56)
        cv.addWeighted(a,1-exit,surface,exit,0,dst=a)
    dust(a,t,.6,flow=.68)
    return a
def route(t,u,s):
    a,mat=atlas(t+7);p=smooth((t-1.11)/2.13)
    p1=mxy(mat,(1810,652));p2=mxy(mat,(690,804))
    vignette(a,.56)
    if p>0:
        q=thread(a,p1,p2,p,-123,9)
        flare(a,*q,.90*smooth(p/.08)*smooth((1-p)/.08),(85,145,255))
    if t>.14:
        k=smooth((t-.14)/.30)
        pushpin(a,p1,1.2*k)
        # Fixed titles and tracking leader lines, no snapping words to map pixels.
        line(a,1440,331,drift(1440,p1[0],k),drift(331,p1[1]-10,k),dark,2)
        tag(a,'ИРЛАНДИЯ',1440,287,26,paper,dark,2,4,k,'c')
    if t>3.1:
        k=smooth((t-3.10)/.29)
        pushpin(a,p2,k*1.2)
        line(a,p2[0],p2[1]+13,p2[0],p2[1]+13+64*k,dark,2)
        tag(a,'НЬЮФАУНДЛЕНД',464,730,26,paper,dark,2,3,k,'c')
    x=136;y=876
    tag(a,s['label'],x,y,21,paper,(32,43,141),2,3,smooth(t/.52))
    text(a,s['line'],x,y+52,46,(26,34,32),0,1,smooth(t/.52))
    dust(a,t+7,.6,flow=.68)
    return a
def silence(t,u,s):
    a=cam(static('key.png'),1180+17*move(u),549-8*move(u),1.53+.057*move(u))
    a=shade(a,.41-.34*smooth((t-1.55)/.49));vignette(a,.92)
    h=smooth((t-1.48)/.54)
    label=smooth(t/.42)*(1-smooth((t-1.49)/.5))
    text(a,s['label'],960,341,23,paper,2,5,label,'c')
    dots=np.arange(-2,1924,2,dtype=float);theta=dots+t*210
    vals=541-(1-h)*(86*np.sin(.028*theta)*np.cos(.025*theta)**4+44*np.cos(.075*theta+.5)*np.sin(.02*theta)**8)
    span=1-smooth((t-1.97)/.53)
    x=960+(dots-960)*(.093+.907*span);y=vals-(1-span)*85
    points=np.rint(np.stack((x,y),axis=1)*256).astype('int32')
    cv.polylines(a,[points],False,(36,41,134),6,AA,8)
    cv.polylines(a,[points],False,(85,102,255),2,AA,8)
    glow(a,(960,y[481]),125,(62,109,255),.56*(1-h),.23)
    text(a,s['line'],960,524,52,paper,1,7,smooth((t-2.10)/.44),'c')
    return shade(a,1-smooth((t-3.44)/.55))
def fiber(t,u,s):
    # One Cycles image on every frame, no time-remap or flow-generated frames.
    n=round(t*fps)
    source=Path(os.environ.get('CODECUT_OPTIC_DIR','clean'))/f'{n:03}.png'
    a=cv.imread(str(source))
    if a is None:raise FileNotFoundError(source)
    push=smooth((u-.74)/.26)
    a=cam(a,960-220*push,540-143*push,1.005+.019*u+.425*push)
    reduced=cv.resize(a,(480,270),interpolation=cv.INTER_AREA)
    val=cv.cvtColor(reduced,cv.COLOR_BGR2GRAY)
    b=cv.merge([np.maximum(val.astype(np.float32)-167,0)]*3)
    b=cv.GaussianBlur(b,(29,29),6)
    b=np.uint8(np.clip(b*np.float32([2.0,1.12,.33])*(1.4+.30*sin(2.32*t)),0,255))
    cv.add(a,cv.resize(b,(W,H)),dst=a)
    vignette(a,.35);dust(a,t,.66,(128,91,65),-.55)
    h=smooth((t-.38)/.62)*(1-smooth((t-6.35)/.78))
    if h>0:
        x=147;y=617
        drums(a,s['line'],x-8,y-7,201,t-1.67,h,'1858')
        line(a,x,y+210,x+419*h,y+210,ice,3)
        text(a,s['label'],x,y+247,25,ice,2,3,smooth((t-2.70)/.46)*h)
    return shade(a,smooth(t/.29))
def glass(t,u,s):
    from light import draw
    a=np.full((H,W,3),(15,6,2),np.uint8)
    a=draw(a,t,u,flare,glow,smooth,ice,warm)
    vignette(a,.67);dust(a,t,.82,(145,108,71),-1.1)
    return a
@functools.lru_cache(maxsize=1)
def sea_path():
    # Optical match: a pulse travels up the ridge of the painted cable. Sample
    # cubic curves by arc length, not by their unequally spaced control points.
    spans=[
        ((-60,940),(260,770),(510,627),(813,535)),
        ((813,535),(1045,461),(1222,465),(1213,413)),
        ((1213,413),(1205,384),(1133,376),(1182,353)),
        ((1182,353),(1235,329),(1418,303),(1394,272)),
        ((1394,272),(1392,265),(1375,266),(1375,259)),
        ((1375,259),(1373,251),(1419,244),(1422,240))]
    p=np.linspace(0,1,160)[:,None]
    pts=np.vstack([np.column_stack(((1-p)**3,3*(1-p)**2*p,3*(1-p)*p*p,p**3)) @ np.float64(k) for k in spans])
    length=np.cumsum(np.hypot(*np.diff(pts,axis=0,prepend=pts[:1]).T))
    return length/length[-1],pts

def moving_light(a,src,t,e):
    gamma,pts=sea_path()
    curve=affine((959-12*e)*src.shape[1]/W,(532+10*e)*src.shape[0]/H,W/2,H/2,(1.09-.057*e)*W/src.shape[1])
    progress=1-(1-clamp(t/3.5))**1.35
    xy=lambda p:mxy(curve,(np.interp(p,gamma,pts[:,0]),np.interp(p,gamma,pts[:,1])))
    x,y=xy(progress);scale=(1-.77*progress)
    gain=(1-smooth((progress-.92)/.08))*smooth(progress/.16)
    if gain>0:
        color=(244,174,48)
        for k in range(10):
            strength=gain*(1-k/10)**1.35
            p=xy(progress-k*.008*scale)
            glow(a,p,64*scale,color,.18*strength,.69)
        for radius,level,r in [(270,.27,.68),(118,.5,.75),(47,.71,.64),(20,1.30,.64),(208,.38,.032)]:
            glow(a,(x,y),radius*scale,color,gain*level,r)
    glow(a,xy(.877),225,(182,103,23),.065+.08*smooth((progress-.36)/.64),.8)
def sea(t,u,s):
    e=move(u)
    a=cam(static('sea.png'),959-12*e,532+10*e,1.09-.057*e)
    moving_light(a,static('sea.png'),t,e)
    vignette(a,.38);dust(a,t,.8,(153,102,62),.56)
    h=smooth((t-.03)/.68)
    x=147;y=252
    line(a,x,y-47,x+236*h,y-47,ice,3)
    text(a,s['label'],x,y-18,23,ice,2,4,h)
    for n,ss in enumerate(s['line'].splitlines()):
        f=smooth((t-.14-.14*n)/.66)
        text(a,ss,x,y+41+n*115,117,paper,0,0,f)
    return shade(a,1-smooth((u-.82)/.18))
SHOTS=dict(key=key,evidence=evidence,route=route,silence=silence,fiber=fiber,glass=glass,sea=sea)
def frame(i,n):
    s=scenes[i];end=scenes[i+1]['in'] if i<len(scenes)-1 else J['duration']
    t=n/fps
    return SHOTS[s['id']](t,t/(end-s['in']),s)
def render(i):
    s=scenes[i];end=scenes[i+1]['in'] if i<len(scenes)-1 else J['duration']
    start=round(s['in']*fps);count=round(end*fps)-start
    dst=O/('%02d-%s.mp4'%(i,s['id']))
    out=subprocess.Popen(['ffmpeg','-hide_banner','-v','error','-y','-threads','1','-f','rawvideo','-pix_fmt','bgr24','-s','1920x1080','-r',str(fps),'-i','-','-an','-c:v','libx264','-threads','2','-preset','faster','-crf','17','-maxrate',('3880k' if i in (4,5) else '3400k'),'-bufsize','2800k','-video_track_timescale','60000','-pix_fmt','yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-vf','scale=out_color_matrix=bt709','-movflags','+faststart',str(dst)],stdin=subprocess.PIPE)
    for k in range(count):
        result=frame(i,k)
        out.stdin.write(memoryview(result))
    out.stdin.close()
    if out.wait():raise RuntimeError('ffmpeg')
    print(s['id'],count,dst.stat().st_size,flush=True)
def preview():
    times=[.9,3.8,6.55,8.65,10.43,13.85,15.1,16.75,18.19,20.23,22.72,24.91,28.27,29.3,30.81,31.9,34.8,36.61]
    rows=[]
    for t in times:
        i=max(idx for idx,s in enumerate(scenes) if s['in']<=t)
        a=frame(i,round((t-scenes[i]['in'])*fps));rows.append(cv.resize(a,(528,297),interpolation=cv.INTER_AREA))
    cv.imwrite('output/sequence.jpg',np.vstack([np.hstack(rows[k:k+3]) for k in range(0,len(rows),3)]),[cv.IMWRITE_JPEG_QUALITY,96])
def concat():
    (O/'cuts.txt').write_text(''.join("file '%02d-%s.mp4'\n"%(i,s['id']) for i,s in enumerate(scenes)))
    subprocess.run(['ffmpeg','-v','error','-y','-f','concat','-safe','1','-i','output/cuts.txt','-c','copy','-movflags','+faststart','output/picture.mp4'],check=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--preview',action='store_true');p.add_argument('--jobs',type=int,default=3);p.add_argument('--only',nargs='*',type=int)
    args=p.parse_args()
    if args.preview:preview()
    else:
        indices=args.only or [4,1,5,0,2,6,3]
        with ProcessPoolExecutor(max_workers=args.jobs) as ex:list(ex.map(render,indices))
        if not args.only:concat()
