"""Line 17 | ACT B. Render native 9:16 with Skia, NumPy, OpenCV & FFmpeg.
From this directory: python act_b.py --board / python act_b.py --render
All coordinates and cue points are in native pixels / seconds, t=0 means film 11.5.
No external image assets, no interpolated frames, no network or voice API use.
"""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[k]='1'
import math,sys,subprocess,random,time,functools
from math import sin,cos,pi,sqrt,exp,radians
from pathlib import Path
import cv2 as cv
import skia as sk
import numpy as np
cv.setNumThreads(1)
ROOT=Path(__file__).resolve().parent
W,H,FPS,COUNT=1080,1920,30,405
DEG=pi/180
MONO='mono'; COND='cond'; HAND='hand'; BODY='body'; THIN='thin'
FILES={
    MONO:'dejavu/DejaVuSansMono.ttf', COND:'artifacts/oswald/Oswald_700Bold.ttf',
    THIN:'artifacts/oswald/Oswald_400Regular.ttf', HAND:'artifacts/caveat/Caveat_700Bold.ttf',
    BODY:'artifacts/ibm-plex-sans/IBMPlexSans_700Bold.ttf'
}
def fontpath(s):
    file=Path(FILES[s])
    for candidate in [ROOT/'fonts'/file.name,Path('/usr/share/fonts/truetype')/file]:
        if candidate.exists():return str(candidate)
    raise RuntimeError(f'Missing fonts/{file.name}')
fonts={k:sk.Typeface.MakeFromFile(fontpath(k)) for k in FILES}
@functools.lru_cache(maxsize=256)
def type_size(f,size):
    ft=sk.Font(fonts[f],size)
    ft.setHinting(sk.FontHinting.kNone);ft.setSubpixel(True); ft.setLinearMetrics(True)
    return ft
def clamp(x): return min(1.,max(0.,x))
def sm(a,b,t):
    x=clamp((t-a)/(b-a));return x*x*(3-2*x)
def ease(a,b,t):
    x=clamp((t-a)/(b-a));return x*x*x*(x*(x*6-15)+10)
def out(a,b,t):return 1.-(1.-clamp((t-a)/(b-a)))**4
def lerp(a,b,u):return a+(b-a)*u
def R(x,y,w,h):return sk.Rect.MakeXYWH(x,y,w,h)
def circ(x,y,r):return sk.Rect.MakeXYWH(x-r,y-r,2*r,2*r)
def c(x,alpha=1.):
    return int(255*clamp(alpha)+.5)<<24 | x
def gradcols(xs):return [c(*v) if isinstance(v,tuple) else c(v) for v in xs]
def grad(x,y,x2,y2,cols,pos=None): return sk.GradientShader.MakeLinear([(x,y),(x2,y2)],gradcols(cols),pos)
def radial(x,y,r,cols,pos=None): return sk.GradientShader.MakeRadial((x,y),r,gradcols(cols),pos)
def sweep(x,y,cols,pos=None):return sk.GradientShader.MakeSweep(x,y,gradcols(cols),pos)
def paint(col,a=1,w=0,blur=0,add=False):
    p=sk.Paint(AntiAlias=True)
    if isinstance(col,int):
        p.setColor(c(col,a))
    else:p.setShader(col);p.setAlphaf(clamp(a))
    if w:
        p.setStyle(sk.Paint.kStroke_Style);p.setStrokeWidth(w)
        p.setStrokeCap(sk.Paint.kRound_Cap);p.setStrokeJoin(sk.Paint.kRound_Join)
    if blur>0:p.setMaskFilter(sk.MaskFilter.MakeBlur(sk.BlurStyle.kNormal_BlurStyle,blur))
    if add:p.setBlendMode(sk.BlendMode.kPlus)
    return p
def rect(x,y,w,h,col,a=1,b=0,s=0,blur=0,add=False):
    if b:d.drawRoundRect(R(x,y,w,h),b,b,paint(col,a,s,blur,add))
    else:d.drawRect(R(x,y,w,h),paint(col,a,s,blur,add))
def dot(x,y,r,col,a=1,s=0,blur=0,add=False):
    d.drawCircle(x,y,r,paint(col,a,s,blur,add))
def glow(x,y,r,col,a):
    dot(x,y,r,radial(x,y,r,[(col,a),(col,a*.27),(col,0.)],[0,.4,1]),1,add=True)
def ln(x,y,u,v,col,w=1,a=1,blur=0,add=False):
    d.drawLine(x,y,u,v,paint(col,a,w,blur,add))
def path(p,col,a=1,s=0,blur=0,add=False):
    d.drawPath(p,paint(col,a,s,blur,add))
def poly(pts,col,a=1,s=0,close=True,blur=0,add=False):
    p=sk.Path();p.addPoly(pts,close);path(p,col,a,s,blur,add)
def arc(x,y,r,st,n,col,w=1,a=1):
    d.drawArc(circ(x,y,r),st,n,False,paint(col,a,w))
def txt(text,x,y,size,col,f=MONO,a=1,anchor=0):
    ft=type_size(f,size)
    d.drawString(text,x-anchor*ft.measureText(text),y,ft,paint(col,a))
def save(x=0,y=0,angle=0,z=1,zy=None):
    d.save()
    if x or y:d.translate(x,y)
    if angle:d.rotate(angle)
    if z!=1 or zy is not None:d.scale(z,z if zy is None else zy)
def back():d.restore()
def tilt(px,py):d.concat(sk.Matrix.MakeAll(1,0,0,0,1,0,px,py,1))
def clip(x,y,w,h,b=0):
    if b:d.clipRRect(sk.RRect.MakeRectXY(R(x,y,w,h),b,b),doAntiAlias=True)
    else:d.clipRect(R(x,y,w,h),doAntiAlias=True)
def tex(w,h,kind):
    rng=np.random.default_rng(kind+174)
    def noise(s):return cv.resize(rng.standard_normal((h//s,w//s),dtype=np.float32),(w,h),interpolation=cv.INTER_CUBIC)
    if kind==0:
        l=127+noise(1)*23+noise(2)*9+noise(15)*10+noise(115)*14
        l+=rng.normal(0,10,(h,1))
    if kind==1:
        l=127+noise(1)*30+noise(3)*10+noise(8)*8+noise(35)*14+noise(124)*16
        for _ in range(1200):
            x=int(rng.uniform(0,w));y=int(rng.uniform(0,h))
            cv.line(l,(x,y),(x+int(rng.normal(0,4)),y+int(rng.normal(0,4))),float(rng.uniform(20,234)),1)
    if kind==2:
        yy,xx=np.mgrid[0:h,0:w].astype(np.float32)
        rr=np.hypot(xx-w/2,yy-h/2)
        l=127+noise(1)*12+noise(2)*10+noise(15)*6+np.sin(rr*2.85)*19+np.sin(rr*1.42)*15
    a=cv.cvtColor(l.clip(0,255).astype('uint8'),cv.COLOR_GRAY2BGRA)
    return sk.Image.fromarray(a)
MET=tex(1536,1536,0)
PAPER=tex(1400,600,1)
LATHE=tex(1200,1200,2)
SAMPLING=sk.SamplingOptions(sk.FilterMode.kLinear)
def texture(im,x,y,w,h,a=.25):
    p=sk.Paint(AntiAlias=True);p.setBlendMode(sk.BlendMode.kOverlay);p.setAlphaf(a)
    d.drawImageRect(im,R(x,y,w,h),SAMPLING,p)
steel=[0x213335,0x697f7d,0xc0cbb4,0x3e5855,0x0d1d23,0x1e3336,0xb7b8a0,0x506969,0xb88459,0x253438,0x213335]
amber=0xff7c30
bone=0xffebc3
ice=0x9fc8be
def screw(x,y,r,rot=10):
    dot(x,y+1.6,r+2,0xaab8a6,.35);dot(x,y,r+2,0x060c0e)
    dot(x,y,r,sweep(x,y,steel));dot(x,y,r*.84,grad(x-r,y-r,x+r,y+r,[0x9bada3,0x1c2a2a]))
    save(x,y,rot);ln(-r*.64,1,r*.64,1,0xc1cfbf,r*.3,.4);ln(-r*.68,0,r*.68,0,0x0a0e10,r*.29);back()
def bevel(x,y,w,h,r,front):
    rect(x+8,y+13,w,h,0x000202,.8,r,blur=12)
    rect(x,y+9,w,h,grad(x,y,x+w,y,[0x010b0e,0x243639,0x142a2a,0x0a1719]),b=r)
    rect(x,y,w,h,grad(x,y,x+w,y+h,[0x91b2ac,0x172327,0x5b746b,0x162626]),b=r)
    rect(x+2,y+2,w-4,h-4,front,b=max(0,r-1))
def recess(x,y,w,h,r=10):
    rect(x,y+3,w,h,0x8cad9e,.4,r)
    rect(x,y,w,h,0x020709,b=r)
    rect(x+8,y+8,w-16,h-16,grad(x,y,x,y+h,[0x041012,0x102124,0x081214]),b=r-3)
def plate():
    rect(-1480,-2500,2960,5000,grad(-860,-720,620,730,[0x13181a,0x13292d,0x050e12]))
    bevel(-826,-998,1652,2150,34,grad(-560,-596,677,890,[0x2a3c3a,0x1b2d2e,0x203235,0x071215]))
    rect(-798,-948,1596,1944,0x060d0e,.9,28,2)
    for i in [-1,1]:
        for y in [-868,-580,174,700,932]:screw(i*759,y,13,(i*45+y)%180)
        for k in range(11):
            rect(i*742-41,273+19*k,82,9,0x658583,.4,4)
            rect(i*742-41,271+19*k,82,9,0x071114,1,4)
    for i in range(-19,20):
        x=i*33
        rect(x-9,-916,18,119,0x68837a,.5,8);rect(x-9,-918,18,119,0x081214,1,8)
    ln(-722,-616,722,-616,0x132325,3);ln(-720,-611,720,-611,0x779891,1,.65)
    ln(-721,-605,710,-605,0x92a69a,1,.46)
    for i in [-1,1]:
        x=i*347; y=-206
        dot(x,y,332,0x0e1e21);dot(x,y+2,331,0x96a799,.37,2)
        dot(x,y,328,radial(x,y,330,[0x152628,0x0d1a1c,0x030a0c]))
        for j in range(24):
            u=(j*15+7.5)*DEG
            if math.sin(u)>.9:continue
            ln(x+334*cos(u),y+334*sin(u),x+(346 if j%3==0 else 341)*cos(u),y+(346 if j%3==0 else 341)*sin(u),0x6a8984,1.3,.68)
    # enamel letterpress, torn gaffer tape and a grease-pencil index
    txt('МЛ •  17',-680,-661,70,0xb9c7b5,COND,.9)
    txt('АРХИВ',432,-669,36,0xa1b7ab,BODY)
    for j in range(5):rect(585+16*j,-700,10,31,0xc46a3a if j<3 else 0x7d8470)
    save(-14,-682,-4)
    poly([(-181,-39),(185,-34),(181,-22),(185,-10),(179,3),(184,17),(178,38),(-187,36),(-181,25),(-185,8),(-178,-12)],0xb1a280)
    txt('Катушка 03',-2,19,65,0x172122,HAND,1,.5);back()
    # machine-brushed chassis
    texture(MET,-827,-1000,1654,2148,.35)
    recess(-619,157,1238,192,24)
    recess(-417,464,834,264,16)
    for j in range(-3,4):
        x=j*139
        bevel(x-59,774,118,186,8,grad(x-40,774,x+54,966,[0xbfc6b2,0x415558,0x233d40,0x101c1e]))
        if j==0:poly([(x-15,800),(x-15,842),(x+18,821)],0xfca35b)
        elif j==1:dot(x,822,15,0x9e3529)
        elif j==-1:rect(x-15,805,30,30,0x122629)
        elif abs(j)==2:
            sg=1 if j>0 else -1
            for k in (-1,1):
                u=x+k*13;poly([(u-10*sg,804),(u-10*sg,838),(u+11*sg,821)],0x102124)
        else:
            for k in [-1,1]:rect(x+k*10-5,802,10,38,0x0d181b)
def vu(x,y,t,k):
    save(x,y)
    rect(-184,-102,368,204,0x03080a,1,7)
    rect(-176,-95,352,190,radial(-90,88,340,[0xffd18c,0xbb945e,0x785637,0x523328]),1,5)
    arc(0,174,204,-133,86,0x352826,2)
    arc(0,174,195,-133,62,0x47372c,5);arc(0,174,195,-71,24,0x982e1c,7)
    for j in range(41):
        u=(-133+86*j/40)*DEG;rr=222 if j%5==0 else 212
        ink=0x331e19 if j<29 else 0x9b2b20
        ln(203*cos(u),174+203*sin(u),rr*cos(u),174+rr*sin(u),ink,1.8)
        if j%5==0 and 1<j<39:txt(str(j//5-6),236*cos(u),180+236*sin(u),17,ink,MONO,1,.5)
    txt('дБ',0,35,28,0x33231b,COND,1,.5)
    u=DEG*(-130+sm(.1,.52,t)*(55+12*sin(10*t+k)+8*sin(16*t-.5*k)))
    save();clip(-176,-95,352,190,4)
    ln(5,174,5+232*cos(u),174+232*sin(u),0x130c06,4,.45,2)
    ln(0,174,232*cos(u),174+232*sin(u),0x1d1b19,3)
    dot(0,124,62,0x3c3931);dot(0,124,59,0x181b19)
    rect(-176,-94,352,190,grad(-115,-95,-12,91,[(0xb7e6da,.16),(0xfff0cc,0),(0xd9e7d0,.19),(0xffefce,0)]))
    back();back()
def aperture(a):
    p=sk.Path()
    p.moveTo(119,-47)
    p.cubicTo(107,-65,113,-79,128,-87)
    p.lineTo(219,-143)
    p.cubicTo(233,-151,247,-147,255,-131)
    p.cubicTo(297,-50,294,55,254,133)
    p.cubicTo(247,147,233,150,219,141)
    p.lineTo(129,88)
    p.cubicTo(113,81,109,67,118,48)
    p.cubicTo(132,17,132,-16,119,-47)
    p.close()
    p.transform(sk.Matrix.RotateDeg(a))
    return p
def reel(x,y,a,t,id,drift=0):
    rad=(242 if id==0 else 204)+drift*(1 if id==0 else -1)
    save(x,y)
    dot(0,0,320,0x0b191b);dot(0,0,319,sweep(0,0,steel),.75,3)
    dot(0,0,306,grad(-281,-292,277,309,[0x192f32,0x193335,0x080e11]))
    dot(0,0,rad+1,0x061013)
    dot(0,0,rad,sweep(0,0,[0x211c1a,0x41302a,0x261d1b,0x191415,0x543728,0x372521,0x171314,0x211c1a]))
    for k in range(117,int(rad),3):
        dot(0,0,k,0xce8551 if k%4 else 0x020303,.17 if k%4 else .6,.85)
    dot(0,0,rad-2,0xd78b50,.5,1.3)
    dot(0,0,rad+5,0x040808,.75,4)
    back()
    # Rim and stamped-metal cutouts slightly above the backing flange.
    save(x+2*sin(t*1.1),y-6+3*cos(t*1.1))
    aps=[aperture(a+120*i) for i in range(3)]
    for p in aps:
        path(p,0x040607,.7,24,7)
        path(p,0x141d1d,.98,19)
        path(p,grad(-184,-260,233,204,[0x081010,0xb7bcab,0x1b2b2b,0x0a0c0d]),.81,10)
    save()
    for p in aps:d.clipPath(p,sk.ClipOp.kDifference,True)
    dot(0,0,321,0x111a1b)
    dot(0,0,318,sweep(0,0,[0x233d40,0x8dada5,0x516a6b,0xe3dcc0,0x779493,0x294447,0x668686,0xd7e2cf,0x4b6463,0x876b53,0x233d40]))
    dot(0,0,312,sweep(0,0,[0x142629,0x537172,0xa3b7aa,0x5c7e7d,0x3f5657,0x21393d,0x8ca19b,0xc0d4c6,0x5e7675,0x344c50,0x876d57,0x283b3c,0x142629]))
    save();cp=sk.Path();cp.addCircle(0,0,312);d.clipPath(cp,doAntiAlias=True)
    texture(LATHE,-320,-320,640,640,.7)
    spec=105*sin(t*.71)-180
    rect(-320,-324,640,652,grad(spec,-97,spec+220,81,[(0xA2DFD9,0),(0xd3dfbe,.27),(0xffedb5,0)]))
    back()
    for r,col,aa,w in [(302,0x0a1515,.65,2.1),(300,0xd6e0d1,.5,1.5),(295,0x182424,.61,.8),(117,0x071010,.56,2.5),(115,0xd8ceaf,.5,1.6)]:
        dot(0,0,r,col,aa,w)
    back()
    for p in aps:
        path(p,grad(-305,0,195,166,[0x758e8d,0x293838,0xcfdccb,0x273b3c]),1,3)
        path(p,0x030f12,.27,1)
    save(0,0,a+60)
    for k in range(3):
        save(0,0,120*k)
        for j in range(5):dot(155+24*j,0,6.1,0x0e1719,.88)
        for j in range(7):
            xx=143+19*j
            if j<6:ln(xx+11,-16,xx+11,16,0x112125,1.1,.64)
        if k==0:
            rect(172,-90,84,38,0xce5e24,.92,3)
            txt('03',214,-61,32,0x231e1a,COND,.9,.5)
            txt('17 / А',214,58,18,0x162023,BODY,.78,.5)
        if k==1:txt('180',205,-42,33,0x0f2427,COND,.79,.5)
        back()
    rnd=random.Random(231+id)
    for _ in range(88):
        ang=rnd.random()*2*pi;rr=rnd.uniform(91,311)
        if rr>127 and rr<294 and abs(cos(ang*1.5))<.55:continue
        xx=rr*cos(ang);yy=rr*sin(ang)
        ln(xx,yy,xx+rnd.uniform(-9,9),yy+rnd.uniform(-4,4),0xffedc4,rnd.uniform(.35,1.1),rnd.uniform(.07,.38))
    for j in range(3):
        rr=96;u=2*pi*j/3
        screw(rr*cos(u),rr*sin(u),10,j*47+5)
    arc(0,0,306,-10,64,0xd85e20,8)
    arc(0,0,307,-16,3,0xbb5621,8)
    back()
    dot(0,6,82,0x050a0d,.86,blur=4)
    dot(0,0,81,sweep(0,0,steel))
    dot(0,0,73,0x111a1b)
    dot(0,0,71,grad(-57,-56,46,56,[0x081619,0x293e41,0x0c181d]))
    dot(0,0,65,0x071013,1,2)
    save(0,0,a+12)
    for k in range(22):
        u=2*pi*k/22
        ln(56*cos(u),56*sin(u),67*cos(u),67*sin(u),0x071114,3,.8)
    rect(-61,-15,122,30,0x080e0f,1,12)
    rect(-60,-17,120,28,grad(0,-17,0,11,[0x718984,0x1f3638,0x172b2e,0x0d1b1f]),1,10)
    rect(32,-7,15,7,0xfa7f2c,.8,1)
    back()
    dot(0,0,28,0x0b1313);dot(0,-2,25,sweep(0,0,steel))
    dot(0,-2,21,grad(-19,-20,17,14,[0x9eb7af,0x172d31]))
    screw(0,-4,13,a+7)
    back()
def roller(x,y,r,a):
    dot(x+5,y+7,r+1,0x020609,.89,blur=5)
    dot(x,y,r+2,0x070b0c)
    dot(x,y,r,sweep(x,y,steel))
    dot(x,y,r*.92,grad(x-r,y-r,x+r,y+r,[0x0a1317,0x1d3437,0x172528,0x061115]))
    dot(x,y,r*.83,0x071216,1,2)
    for j in range(5):
        u=DEG*(a+j*72)
        dot(x+.64*r*cos(u),y+.64*r*sin(u),r*.12,0x071011)
    dot(x,y,r*.42,sweep(x,y,steel))
    screw(x,y,r*.3,a+14)
def head(t,reverse):
    engage=sm(1.48,1.95,t) if not reverse else 1.
    pressure=12*exp(-16*max(0,t-1.95))*sin(max(0,t-1.95)*38) if not reverse else 0.
    du=35*(1-engage)-pressure
    y=257+du
    for s in (-1,1):
        save(s*515,205)
        bevel(-96,-69,192,209,13,grad(-94,-77,28,152,[0x4e605d,0x182b2d,0x071719]))
        screw(-70,-42,9,47);screw(70,111,9,86)
        back()
    # Head guide travels up to meet the tape.
    bevel(-307,284+du,614,141,16,grad(-290,289,267,395,[0x647671,0x233a3c,0x223739,0x101c1f]))
    rect(-253,y-17,506,64,grad(-248,y,246,y+39,[0x293f3f,0x99a79b,0x091b1e,0x72827a,0x26373a]),1,7)
    for i in [-1,1]:
        screw(i*273,331+du,12,40+i*18)
        rect(i*195-13,y-17,26,54,0x102326,.91,4)
    rect(-133,y-31,266,72,grad(-135,y-27,128,y+39,[0x081619,0x65746c,0x344747,0x0c1e22]),1,12)
    rect(-96,y-33,192,37,grad(-96,y,96,y,[0x2a3739,0x87938b,0x1e3337,0x758884,0x1a292a]),1,5)
    for i in range(-4,5):rect(i*20-2,y-31,4,25,0x050e10,.85)
    rect(-180,y+64,360,35,0x081719,1,7)
    for j in range(35):
        lev=.18 if j>16+sin(t*12)*9+cos(t*6)*4 else .95
        rect(j*10-173,y+70,7,23,0xee6e25 if j>22 else 0xf3b068,lev*engage,2)
    txt('ВОСПР.',-252,y+92,17,0xb0c3b4,MONO,.7)
    dot(232,y+83,14,0x07171a);dot(232,y+83,10,0x803c1d)
    dot(232,y+83,9,0xff8840,engage);glow(232,y+83,78,amber,.55*engage)
def deck_scene(t,rev=False):
    # A true perspective projection with continuously animated perspective, yaw and roll.
    a=sm(.18,1.67,t);b=ease(1.54,3.54,t)
    if not rev:
        cx=-347+341*a+28*b;cy=-206+170*a+288*b
        zoom=1.77-1.05*a+1.41*b-.06*sin(2*t)
        rot=-15+12*a+9*b
        qx=-.00015+.00026*a-.00015*b;qy=.00023-.0001*a-.00028*b
        play=(t-.128+.128*max(0,1-t/.32)**2) if t>0 else 0
        amount=144*play+35*ease(.08,.76,t); drift=4*t
    else:
        z=clamp((t-11.98)/1.52)
        cx=347-32*sin(z*pi);cy=-206+25*sin(z*pi)
        zoom=2.63-1.3*out(0,.64,z)+.48*sm(.56,1,z)
        rot=12-20*sm(0,1,z)
        qx=.00012-z*.0002;qy=-.00017+.00015*z
        amount=112-790*z+43*sin(z*2.9);drift=16*(1-z)
    save(540,756+(154*(1-a) if not rev else 131*sm(12.4,13.4,t)),rot,zoom,zoom*(.86+.07*a-.10*b if not rev else .87))
    tilt(qx,qy);d.translate(-cx,-cy)
    plate()
    vu(-194,592,t,0);vu(194,592,t,1.6)
    head(t,rev)
    # Live tape from both spools, tangent guides and oxide stripe.
    tr=sk.Path();tr.moveTo(-585,-251)
    tr.cubicTo(-621,-74,-546,59,-539,199);tr.quadTo(-539,245,-500,245)
    tr.lineTo(500,245);tr.quadTo(541,245,539,200)
    tr.cubicTo(531,67,562,-80,548,-209)
    path(tr,0x03080a,1,33)
    path(tr,grad(-520,0,500,0,[0x39211a,0x75412b,0x713823,0xaf5830,0x442218]),1,25)
    path(tr,0xff8837,.37,2)
    ln(-504,234,505,234,0xda7944,2,.75)
    for k in range(31):
        u=(k*43-2.95*amount)%995-500
        ln(u,237,u,253,0x090d11,2,.5)
        ln(u+4,237,u+4,253,0xf39251,1.2,.35)
    for i in [-1,1]:
        roller(500*i,206,39,-amount*4)
        roller(377*i,289,39,amount*4)
        roller(294*i,207,24,-amount*4)
    # Slim amber index moves over the live tape.
    fr=sm(1.88,3.28,t)
    sx=(-141+288*fr) if not rev else (141-288*sm(12.1,13.4,t))
    rect(sx-8,207,16,72,0x091814,1,4)
    rect(sx-3,211,6,64,0xff9951,.7,2)
    glow(sx,247,146,amber,.34+.12*sin(t*4))
    ln(sx,218,sx,267,0xffdf8f,3.3,1,add=True)
    reel(-347,-206,-amount,t,0,-drift)
    reel(347,-206,-1.16*amount+26,t,1,-drift)
    # Glancing reflection moving across deck glass.
    x=700*sin(.76*t-.76)
    rect(-950,-1600,1900,3000,grad(x-405,-330,x+267,-157,[(0xb9e8d9,0),(0xb6e5d7,.08),(0xc3ebd8,.015),(0xc3ebd8,0)]))
    back()
    glow(71,350,770,0x367677,.15);glow(1070,920,718,0xd66f38,.12)

# Optical comp: an unobtrusive departure from flat vector, not an artificial shake.
rng=random.Random(1376)
motes=[(rng.random()*W,rng.random()*H,rng.uniform(1,4.4),rng.uniform(-21,31),rng.uniform(.02,.25)) for _ in range(84)]
def air(t):
    for i,(x,y,r,v,a) in enumerate(motes):
        xx=(x+v*t+sin(t*.72+i)*20)%(W+32)-16; yy=(y-r*t*10+cos(t*.87+i*.4)*11)%(H+36)-18
        a*=.68+.32*cos(t*1.1+i*.7)
        if i%7==0:
            dot(xx,yy,r*2.6,0xffac62,a*.60,1.9,1.6)
            dot(xx,yy,r*2.3,0xffac62,a*.17)
        else:
            dot(xx,yy,r*.73,0xacc6b7 if i%3 else 0xffc387,a)
def finish_optics(t,pix):
    # Pre-focus layer: softened edges, varying upper and lower focus plane.
    smol=cv.resize(pix,(W//4,H//4),interpolation=cv.INTER_AREA)
    glow=cv.GaussianBlur(cv.subtract(smol,(81,92,91)),(0,0),5.5)
    glow=cv.resize(glow,(W,H),interpolation=cv.INTER_LINEAR)
    cv.addWeighted(pix,1.026,glow,.42,-3.0,dst=pix)
    # A quiet lower third behind the separately composited subtitles.
    return pix
def lens(t):
    air(t)
    rect(0,0,W,H,radial(535,772,1110,[(0x010509,0),(0x010509,.04),(0x010509,.55),(0x010509,.84)],[0,.36,.83,1]))
    rect(0,0,W,H,grad(0,1140,0,1800,[(0x030a0c,0),(0x030a0c,.51),(0x030a0c,.66)]))
    rect(0,0,W,480,grad(0,0,0,480,[(0x030a0d,.57),(0x030a0d,0)]))
    # Narrow glass flare crosses on engagement, scan and rewind.
    for at,h in [(1.98,941),(3.85,757),(5.15,681),(5.90,871),(9.05,941),(12.48,759)]:
        u=(t-at)/.4
        if abs(u)>1:continue
        a=(1-u*u)**3
        save(540+420*u,h-39*u,-4)
        rect(-873,-2,1746,4,grad(-873,0,873,0,[(0xff732c,0),(0xffbf72,.42*a),(0xff732c,0)]),add=True)
        save(0,0,0,1,.043);glow(0,0,861,0xd9752e,.34*a);back()
        back()
FRAME=np.empty((H,W,4),np.uint8)
CANVAS=sk.Canvas.MakeRasterDirect(sk.ImageInfo.MakeN32Premul(W,H),FRAME)
def draw(i):
    global d
    t=i/FPS;d=CANVAS
    d.clear(c(0x051013))
    if t<3.96:deck_scene(t)
    if 3.06<t<12.36:scope(t)
    if t>=11.98:rewind(t)
    lens(t)
    if d.getSaveCount()!=1:raise RuntimeError('Unbalanced restore')
    return finish_optics(t,cv.cvtColor(FRAME,cv.COLOR_BGRA2BGR))
def encode(out,start=0,end=COUNT,n=1):
    out=Path(out)
    mid=out.with_suffix('.partial.mp4')
    cmd=['ffmpeg','-nostdin','-v','error','-y','-threads','1','-filter_threads','1',
         '-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r',str(FPS),'-i','-',
         '-c:v','libx264','-preset','veryfast','-crf','13','-pix_fmt','yuv420p',
         '-threads','1','-an','-movflags','+faststart',str(mid)]
    enc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    st=time.perf_counter()
    if n==1:frames=map(draw,range(start,end))
    else:
        import multiprocessing as mp
        pool=mp.get_context('spawn').Pool(n)
        frames=pool.imap(draw,range(start,end),chunksize=1)
    try:
        for i,pix in enumerate(frames,start):
            enc.stdin.write(pix.tobytes())
            if i%20==0:print(f'B {i:03d} / {end}  {time.perf_counter()-st:.1f} s',flush=True)
    finally:
        enc.stdin.close()
        if n>1:pool.close();pool.join()
    assert enc.wait()==0
    assert int(subprocess.check_output(['ffprobe','-v','error','-select_streams','v','-of','csv=p=0','-show_entries','stream=nb_frames',str(mid)]))==end-start
    mid.replace(out)

# Op-art signal trace, punched evidence slips, wax pencil and eyelet match cut.
def trace(x0,y,span,amp,t,alpha,col,seed=0,steps=380,progress=1):
    if alpha<.01 or progress<=0:return
    pts=[]
    for i in range(1+int(steps*min(1,progress))):
        q=i/steps;u=q+.065*t+seed
        env=.015
        for cent,sig,height in ((.1,.035,.28),(.21,.02,.43),(.385,.017,1.),(.43,.025,.69),(.49,.026,.29),(.64,.052,.19),(.73,.014,.96),(.79,.023,.47),(.89,.018,.25)):
            env+=exp(-.5*((u%1-cent)/sig)**2)*height
        value=env*(sin(u*157+sin(u*88)*1.7)+sin(251*u+.34)*.36+sin(506*u+.7)*.15)
        pts.append((x0+span*q,y+amp*value))
    if len(pts)<2:return
    if amp>50:
        poly(pts,col,alpha*.3,13,False,4,True)
        poly(pts,col,alpha*.12,24,False,14,True)
    poly(pts,col,alpha,3.8 if amp>50 else 2,False)
    if amp>50:poly(pts,bone,.85*alpha,1.3,False,0,True)
    if progress<1:
        x0,y0=pts[-1];glow(x0,y0,91,amber,.72*alpha)
        dot(x0,y0,6,bone,alpha)
def scope_glass(t):
    # Coarsely etched division lines, offset hairlines and travelling glass reflection.
    rect(0,0,W,H,radial(548,672,1096,[0x183638,0x0c2226,0x071215,0x04090b]))
    amp=sm(3.12,3.91,t)*(1-sm(4.29,5.27,t))
    save(540,748,-9+10*sm(3.17,4.14,t)-3*sm(4.52,6,t),1+.2*sm(3.32,4.93,t))
    for j in range(-10,11):
        x=j*102+16*sin(t*.71)
        ln(x,-1260,x,1440,0x558083,.94,.18+amp*.19)
        if j%5==0:ln(x,-1260,x,1440,0x77938b,1.62,.14+amp*.14)
    for j in range(-13,15):
        y=j*102+13*sin(t*.43)
        ln(-1020,y,1020,y,0x558083,.88,.18+amp*.2)
        if j%5==0:ln(-1020,y,1020,y,0x77938b,1.52,.17+amp*.2)
    if amp>.01:
        for j in range(-60,61):
            h=10 if j%5==0 else 4
            ln(j*10.2,-h,j*10.2,h,ice,1.5,.57*amp)
            ln(-h,j*10.2,h,j*10.2,ice,1.5,.56*amp)
        for q in (-1,1):
            arc(0,0,356,80+q*90,23,0xff9834,2,.61*amp)
            arc(0,0,356,-10+q*90,20,ice,1.6,.6*amp)
        dot(0,0,356,ice,.24*amp,1.8);dot(0,0,350,ice,.14*amp,1.2)
        for j in range(54):
            u=(j*360/54+t*5)*DEG
            ln(340*cos(u),340*sin(u),348*cos(u),348*sin(u),ice,.96,.58*amp)
        for j in range(3):
            arc(0,0,356+7*j,42+t*21+120*j,12+6*j,ice,3,.43*amp)
        txt('03   /   МОНО',-379,-257,19,ice,MONO,.65*amp)
        txt('2,5 мс',340,265,19,ice,MONO,.63*amp,1)
    back()
    # Coiled surplus cable under the evidence.
    cards=sm(4.31,5.94,t)
    if cards>.01:
        for j in range(5):
            x=1068+8*j-39*sin(t*.67);y=634+52*j
            dot(x+10,y+6,334,0x010509,.73*cards,23,8)
            dot(x,y,331,0x040d10,.95*cards,24)
            arc(x,y,339,110,183,0x325253,3,.75*cards)
            arc(x,y,336,149,74,0xb89c62,1.9,.45*cards)
        save(-10,1614+19*cos(t*.62),-26)
        for r in (325,311,300,154):
            dot(0,0,r,0x597b76,.37*cards,3)
        dot(0,0,276,0x040a0d,.82*cards)
        for j in range(3):
            arc(0,0,256,j*120+18,86,0x213a3b,31,.67*cards)
        back()
    # Vintage amber CRT beneath the evidence.
    clip_in=sm(4.35,5.13,t)
    y=746-424*clip_in+27*sin(t*1.8)*clip_in
    save(540,y,-3+2.6*clip_in)
    amp=lerp(195,63,clip_in)
    flow=sm(3.22,4.46,t)
    gain=(.96-.45*clip_in)*(1-sm(8.67,9.3,t)*.87)
    ln(-690,0,690,0,0xbc6c2d,1.6,.48)
    if flow>0:
        q=clamp((t-3.18)/1.31)
        gain*=sm(3.21,3.84,t)
        trace(-588,0,1176,amp,t*1.4,gain,0xff973d,seed=.66,steps=490,progress=q)
        if q<1:
            sx=1176*q-588
            rect(sx-20,-235,34,470,grad(sx-20,0,sx+14,0,[(amber,0),(amber,.19),(amber,0)]))
            ln(sx,-230,sx,230,0xffbd71,2.1,.6)
            glow(sx,0,220,amber,.42)
    back()
    x=960*sin(t*1.26+2)+524
    rect(0,0,W,H,grad(x-405,268,x+276,584,[(0xb9e8d9,0),(0xb6e5d7,.04),(0xc3ebd8,.008),(0xc3ebd8,0)]))
    glow(143,418,617,0x3e8385,.26)
    glow(964,1285,755,0xb06539,.17)
def pencil_ring(x,y,w,h,t,u0=0):
    q=sm(0,.71,t)
    if q<=0:return
    pts=[]
    for j in range(1,1+int(194*q)):
        u=DEG*(j*2.2-52+u0)
        pts.append((x+(w+4*sin(3*u)+.045*j)*cos(u)+4*sin(4*u),
                    y+(h+3*cos(4*u)+.034*j)*sin(u)-9*cos(u)+.63*sin(19*u)))
    if len(pts)>1:
        poly(pts,0x6e1d10,.78,5,False)
        poly([(x+2.4+sin(y*.8),y+.5) for x,y in pts],0xc03612,.72,2.8,False)
        if q<.999:
            u,v=pts[-1];dot(u,v,4.7,0x6a201a,.8)
def counterfoil(n):
    rr=random.Random(301+n)
    for j in range(5):
        ln(562+j*13,-68,567+j*13,-68,0x25342c,1.5,.84)
    x=538
    while x<682:
        w=rr.uniform(.8,5.0)
        rect(x,60,w,21,0x141b18,.83)
        x+=w+rr.choice([1,1.4,2.7,2.,4.])
    txt('17  /  0'+str(n+1),686,-58,17,0x29302a,MONO,.94,1)
def slip_shape(n):
    rr=random.Random(203+n)
    arr=[(1,-59),(57,-105)]
    for k in range(1,57):arr.append((58+k*12,-105+rr.uniform(-1.6,1.6)))
    arr.append((733,-100))
    for k in range(1,29):arr.append((732+rr.uniform(-1.2,1.2),-100+7.26*k))
    for k in range(1,57):arr.append((731-k*12,105+rr.uniform(-1.2,1.5)))
    arr.extend([(56,105),(1,60)])
    shp=sk.Path();shp.addPoly(arr,True)
    return shp
def tag(n,t,arrive,left,y,ang,dt):
    # Physical strip forks in from over camera, rotates and settles around one eyelet.
    u=1-sm(arrive-.43,arrive,t)
    if u>.999:return
    lag=max(0,t-arrive)
    damp=exp(-10*lag)*sin(20*lag)
    dx=[1.,-.74,1.][n]
    x=left+dx*(1107*u-13*damp);y=y+327*u-9*damp
    rot=ang+39*dx*u-dx*damp*2.2+(.18-.035*n)*sin(2.4*t+n)
    save(x,y,rot,1+.26*u,1-.21*u)
    tilt(.00014*u*dx,-.00051*u)
    shape=slip_shape(n)
    save(7+u*52,11+u*115);path(shape,0x010304,.73,0,12+u*16);back()
    save(2,7);path(shape,0x553f2a);back()
    save(1,4);path(shape,0x8c704a);back()
    p=grad(24,104,688,-105,
           [0x9b8060,0xbeaa80,0xe1ce9f,0xcdab78] if n<2 else [0xb69b77,0xe0c699,0xf4deae,0xc3a574])
    path(shape,p)
    save();d.clipPath(shape,doAntiAlias=True)
    # Tilted desk-light shadows, pencil folds, fibres.
    fold=368+42*n
    rect(0,-110,738,220,grad(fold-55,0,fold+15,4,[(0x402a17,0),(0x50371d,.081),(0xfff0cc,.29),(0xffe6a8,0)],[0,.64,.69,1]))
    for j in range(10):ln(714,-101+21*j,714,-91+21*j,0x3d3f32,1.6,.5)
    ln(113,-105,113,105,0x3d432f,1.3,.51)
    txt('0'+str(n+1),160,29,71,0x8d361f if n==2 else 0x383c32,COND,.96,.5)
    ln(211,-72,211,72,0x34372c,1.6,.78)
    txt('Ф А М И Л И Я',238,-58,18,0x242c24,BODY,.78)
    ln(236,44,682,44,0x2d3529,2.3,.89)
    if n<2:
        txt(['М. АСТАХОВА','Д. ЗОРИН'][n],236,26,63,0x131f1d,COND,.99)
        save(453,1,-1.3+n*2.6)
        # Registration slash, a check drawn on arrival.
        b=lag
        j=sm(.045,.15,b);k=sm(.15,.32,b)
        if j>0:ln(173,-7,173+14*j,-7+26*j,0x992d16,7.6,.91)
        if k>0:ln(187,19,187+41*k,19-58*k,0x992d16,7.3,.93)
        back()
    else:pencil_ring(441,3,200,58,t-arrive-.39)
    counterfoil(n)
    if n==2:
        ln(239,71,497,71,0x273b32,1.3,.75)
    else:
        trace(239,70,260,11,(-n+.65)*t,.66,0x293b2f,seed=.1*n,steps=168,progress=sm(-.06,.27,lag))
    texture(PAPER,-2,-113,742,234,.59)
    back()
    # Dull bronze grommet, punched through the paper; this is also our return portal.
    dot(62,3,35,0x3a2417,.49,blur=4)
    dot(62,0,34,0x3b3426)
    dot(62,0,32,sweep(62,0,[0x826339,0xf2dda0,0x5f442d,0xc29d5e,0x453531,0xb8874b,0xf8dfa0,0x4f4130,0x826339]))
    dot(62,0,26,0x2f2c20)
    dot(62,0,24,0x0a1919);dot(62,0,20,0x081214)
    arc(62,0,22,32,115,0x967445,2)
    arc(62,0,30,242,80,0xffebad,1.6)
    if n==2 and t>10.9:
        z=sm(10.9,11.67,t)
        dot(62,0,32,0xc5682a,.68*z,2.2)
        arc(62,0,37,-35,352*z,0x9c351e,2.9,.88)
    back()
def stitch(x0,y0,x1,y1,t,begin,end,alpha,side):
    if t<begin or alpha<=.001:return
    u=sm(begin,end,t)
    pts=[]
    for j in range(int(80*u)+1):
        q=j/80
        pts.append((x0+q*(x1-x0)+side*(56+13*sin(t*1.61))*sin(q*pi)+11*cos(t*3)*sin(q*pi*2),y0+q*(y1-y0)))
    if len(pts)<2:return
    poly([(x+3,y+3) for x,y in pts],0x070b0c,.78*alpha,6,False,2)
    poly(pts,0x5a2318,.96*alpha,7,False)
    poly(pts,0xc44e23,.96*alpha,4.5,False)
    poly([(x-1.6,y-1.) for x,y in pts],0xffb451,.85*alpha,1.35,False)
    if u<1:
        x,y=pts[-1];glow(x,y,126,amber,.69)
        dot(x,y,5.6,bone)
def slips(t):
    if t<4.37:return
    focus=sm(4.9,6.43,t);k=sm(6.65,7.66,t)-sm(7.85,8.85,t)
    third=sm(8.05,9.42,t);closer=ease(9.46,11.48,t)
    spin=ease(11.14,12.06,t);punch=ease(11.67,12.44,t)
    x=546-44*k+58*closer
    y=636+92*focus+53*k+126*third+248*closer
    z=.97+.034*focus+.21*k-.103*third+.36*closer
    rot=-2+3.06*focus-4.1*k-1.3*third+3.8*closer
    tags=[(153,568,-4.1),(162,835,3.9),(140,1103,-2.14)]
    theta=(tags[2][2]+(.18-.035*2)*sin(2.4*t+2))*DEG
    hole=(tags[2][0]+62*cos(theta),tags[2][1]+62*sin(theta))
    x=lerp(x,hole[0],spin);y=lerp(y,hole[1],spin)
    z*=1+4.4*punch
    rot-=16*punch
    save(540,748,rot,z)
    d.translate(-x,-y)
    for n,(xx,yy,r) in enumerate(tags):
        arrive=[5.20,5.95,9.1][n]
        tag(n,t,arrive,xx,yy,r,t-arrive)
    a=1-sm(10.86,11.54,t)
    stitch(352,-181,214,566,t,4.19,5.21,1,-1)
    stitch(214,566,224,838,t,5.24,5.96,1,-1)
    if t>=7.7:
        stitch(224,838,202,1101,t,7.70,9.11,a,-1)
    for n,(xx,yy,r) in enumerate(tags):
        k=t-[5.20,5.95,9.1][n]
        if 0<k<.42:
            u=k/.42;dot(xx+62,yy,37+95*u,0xffa456,.83*(1-u)**2,2.3)
            glow(xx+62,yy,167,amber,.61*(1-u)**2)
    back()
def scope(t):
    # Slit matte opens directly from the recording strip between the two heads.
    up=sm(3.06,3.96,t)
    if up<.99999:
        d.save()
        # head position approximately y=795 with board roll +6 deg at transition
        cy=787-37*up;tan0=.103*(1-up);size=20+1380*up
        p=sk.Path();p.addPoly([(0,cy-size-540*tan0),(W,cy-size+540*tan0),(W,cy+size+540*tan0),(0,cy+size-540*tan0)],True)
        d.clipPath(p,doAntiAlias=True)
    scope_glass(t)
    slips(t)
    if up<.99999:
        for sg in (-1,1):
            yy=cy+sg*size
            ln(0,yy-540*tan0,W,yy+540*tan0,0xec6b27,6,.83*(1-up))
            ln(0,yy-540*tan0,W,yy+540*tan0,0xffdea1,1.6,.85*(1-up),add=True)
        back()
def rewind(t):
    m=sm(11.98,12.36,t)
    if m<1:
        d.save()
        rr=54+1260*(m**1.55)
        p=sk.Path();p.addCircle(540,748+8*m,rr);d.clipPath(p,doAntiAlias=True)
    deck_scene(t,True)
    if m<1:
        dot(540,748+8*m,rr-3,0xffb053,.71*(1-m),6)
        back()
def board(times):
    shots=[]
    for t in times:
        p=draw(round(t*FPS));q=cv.resize(p,(270,480),interpolation=cv.INTER_AREA);shots.append(q)
    cv.imwrite(str(ROOT/'B-board.jpg'),np.vstack([np.hstack(shots[i:i+4]) for i in range(0,len(shots),4)]),[cv.IMWRITE_JPEG_QUALITY,94])
if __name__=='__main__':
    if '--board' in sys.argv:board([0,1.65,2.83,3.53,4.06,4.72,5.25,5.98,7.41,8.89,9.46,10.1,11.16,11.93,12.23,13.3])
    if '--render' in sys.argv:encode(ROOT/'B.mp4',n=2)
