#!/usr/bin/env python3
"""LINE 17 / DESK — two realtime 3D sets for CodeCut. Right handed, +Z up.
python desk.py proof ; python desk.py A 720 ; python desk.py C 720
Requirements Python >=3.10, numpy, pillow, moderngl, glcontext, ffmpeg; EGL or desktop GL. No external assets."""
import os,sys,math,time,random,subprocess
os.environ['LP_NUM_THREADS']='4'
os.environ['OPENBLAS_NUM_THREADS']='1'
os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0,'.vendor')
import numpy as np
from PIL import Image,ImageDraw,ImageFont
import moderngl as gl
from math import sin,cos,pi,radians as d
random.seed(17)
rng = np.random.default_rng(17)
R=random.uniform
P=np.array
def unit(x): return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),.0000001)
def eye(): return np.eye(4)
def tr(x=0,y=0,z=0):
 m=eye();m[:3,3]=x,y,z;return m
def rot(x,ang):
 m=eye();m[:3,:3]=np.roll(np.roll(P([[1,0,0],[0,cos(ang),-sin(ang)],[0,sin(ang),cos(ang)]]),x,axis=0),x,axis=1);return m
def X(a):return rot(0,d(a))
def Y(a):return rot(1,d(a))
def Z(a):return rot(2,d(a))
def look(c,t,tilt=0):
 z=unit(P(c)-P(t)); x=unit(np.cross([0,0,1.],z));y=np.cross(z,x)
 m=eye();m[:3,:3]=[x,y,z]; return Z(tilt)@m@tr(*(-P(c)))
def persp(deg,ratio=.5625,n=.03,f=90):
 t=1/math.tan(d(deg)*.5)
 return P([[t/ratio,0,0,0],[0,t,0,0],[0,0,-(f+n)/(f-n),-2*f*n/(f-n)],[0,0,-1.,0]])
def rgb(h):return (P(tuple(bytes.fromhex(h)))/255.)**2.15
def mat(h,shine=.2,r=.3,style=0): return (*rgb(h),shine,r,style)
# material type: 1 desk, 2 bulb, 3 digital, 4 walls, 5 CRT, 6 filament, 7 skin shadow, 8 label
bak=mat('151a1b',.36,.18);rub=mat('111314',.065,.6);chrome=mat('87989b',.92,.17);gun=mat('333c3b',.65,.23)
gold=mat('b79963',.83,.24);bronze=mat('70563c',.68,.22);paper=mat('d6d1b6',.055,.52);file=mat('897654',.1,.55);green=mat('1e3836',.17,.43);black=mat('050506',.009,.8)
red=mat('d2160d',.25,.2,2); amber=mat('f9a044',.1,.2,3);glass=mat('102222',.48,.13);fabric=mat('201f1d',.08,.64,7)
# generated type atlas for physical prop decals
atlas=Image.new('RGBA',(2048,2048));ad=ImageDraw.Draw(atlas)
def font(sz,b=False):
 for f in (['/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf','arialbd.ttf','DejaVuSans-Bold.ttf'] if b else ['/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf','consola.ttf','DejaVuSansMono.ttf']):
  try:return ImageFont.truetype(f,sz)
  except: pass
 return ImageFont.load_default(size=sz)
def text(x,y,s,sz,b=False,col='#131b1c'):ad.text((x,y),s,font=font(sz,b),fill=col,anchor='mm')
ad.rectangle((0,0,510,510),fill='#e8d8ae')
ad.ellipse((25,25,487,487),outline='#382f20',width=4)
text(256,126,'В Н У Т Р .',27,True);text(250,255,'17',221,True)
ad.line((106,368,405,368),fill='#413824',width=4);text(256,401,'01 · 07',26)
for i in range(10):
 x=512+128*(i%5);y=i//5*128
 ad.rectangle((x,y,x+127,y+127),fill='#ebd9b2');text(x+64,y+64,str(i),95,True)
ad.rectangle((0,520,767,1535),fill='#d5ccad')
ad.rectangle((0,520,767,645),fill='#142f37');text(382,595,'УДОСТОВЕРЕНИЕ',61,True,'#f8eaca')
for i in range(26):ad.line((33,660+i*31,729,660+i*31),fill='#beb79f',width=1)
ad.rectangle((47,715,314,1030),fill='#8b978a')
ad.ellipse((107,748,256,945),fill='#283531')
ad.pieslice((58,926,302,1133),180,360,fill='#283531')
text(538,786,'ОТДЕЛ 04',51,True);text(534,886,'АРХИВ',53,True);text(528,983,'№ 00371',38)
ad.line((50,1080,712,1080),fill='#56584b',width=4)
text(380,1160,'СЛЕДОВАТЕЛЬ',77,True);text(380,1254,'ДЕЖУРНАЯ СМЕНА',45)
for i in range(134):
 x=58+i*4.85
 if random.random()>.3:ad.rectangle((x,1350,x+R(1,5),1460),fill='#242929')
ad.rectangle((800,520,1680,1750),fill='#e0dbbf')
text(1240,623,'ПРОТОКОЛ',67,True)
for i in range(27):
 y=714+i*34;ad.line((873,y,1607,y),fill='#8d967d',width=2)
 for j in range(random.randint(4,17)):
  x=884+j*40;ad.line((x,y-10,x+R(11,37),y-10),fill='#484d45',width=random.randint(5,14))
ad.rectangle((852,1289,1624,1615),fill='#e0dbbf')
ad.rectangle((946,1320,1545,1533),outline='#8c201e',width=8);ad.rectangle((963,1336,1528,1517),outline='#8c201e',width=3)
text(1247,1431,'АРХИВ',125,True,'#8c201e')
ad.rectangle((860,763,1620,947),fill='#e0dbbf');text(1241,853,'ДЕЛО № 17',100,True)
for i in range(24):
 x=R(860,1560);y=R(725,1650)
 ad.line((x,y,x+R(3,51),y+R(-2,2)),width=2,fill='#cbbd9e')
ad.rectangle((1664,528,2046,1530),fill='#d1c6a9')
ad.rounded_rectangle((1679,571,2030,1507),11,outline='#3a3423',width=3)
text(1854,741,'СМЕНА 04',45,True)
text(1854,968,'ВЕРА',104,True,'#241f1b'); text(1854,1081,'№ 00371',35)
ad.line((1702,1145,2005,1145),fill='#39322e',width=3)
text(1854,1210,'ДЕЖУРНЫЙ',38,True)
text(1854,1268,'СЛЕДОВАТЕЛЬ',35,True)
for i in range(64):
 x=1702+i*4.74
 if random.random()>.3:ad.rectangle((x,1344,x+R(1,5),1434),fill='#242929')
ad.rectangle((1180,0,2020,156),fill='#291a0d')
for i,num in enumerate([0,3,1,7]):
 x=1262+i*184+(i>=2)*93;y=75
 for j,(px,py,ww,hh) in enumerate([(0,-57,46,5),(48,-28,5,24),(48,28,5,24),(0,57,46,5),(-48,28,5,24),(-48,-28,5,24),(0,0,46,5)]):
  a='012345' if num==0 else '01236' if num==3 else '12' if num==1 else '012'
  ad.rounded_rectangle((x+px-ww,y+py-hh,x+px+ww,y+py+hh),4,fill='#ffb335' if str(j) in a else '#49200a')
for y in [52,93]:ad.ellipse((1576,y-6,1588,y+6),fill='#ffae30')
parts={};group='fixed';M=eye()
def grid(v,n,m,uv=None):
 a,b=v.shape[:2];v=v.reshape(-1,3)@M[:3,:3].T+M[:3,3];n=n.reshape(-1,3)@M[:3,:3].T
 if uv is None:uv=np.zeros((len(v),2))
 A=np.column_stack([v,n,np.broadcast_to(m,(len(v),len(m))),uv])
 I=np.arange(len(v)).reshape(a,b)[:-1,:-1].ravel()
 I=(I[:,None]+P([0,1,b,b,1,b+1])).ravel()
 parts.setdefault(group,[]).append((A.astype('f4'),I))
def loft(x,y,profile,m,side=32,k=1):
 t=np.linspace(0,2*pi,side+1);a,b=np.cos(t),np.sin(t);a=np.sign(a)*abs(a)**k;b=np.sign(b)*abs(b)**k
 def xyz(z,rx,ry=None,dx=0,dy=0):return np.stack([x+dx+a*rx,y+dy+b*(ry if ry is not None else rx),a*0+z],-1)
 v=P([xyz(*it) for it in profile]);tangent=np.gradient(v,axis=1);tangent[:,0]=tangent[:,-1]=.5*(v[:,1]-v[:,-2]);nz=unit(np.gradient(v,axis=0))
 n=unit(np.cross(tangent,nz));grid(v,n,m)
def box(x,y,z,w,h,b,m,r=.015,side=28,k=.18):
 r=min(r,w*.44,h*.44,b*.44);w*=.5;h*=.5;a=z-b*.5;c=z+b*.5;e=max(r*.006,.00001)
 loft(x,y,[(a,.001,.001),(a,w-r,h-r),(a+e,w-r+e,h-r+e),(a+.3*r,w-.3*r,h-.3*r),(a+r-e,w,h),(a+r,w,h),(c-r,w,h),(c-r+e,w,h),(c-.3*r,w-.3*r,h-.3*r),(c-e,w-r+e,h-r+e),(c,w-r,h-r),(c,.001,.001)],m,side,k)
def cyl(x,y,z,r,h,m,e=.008,N=44):box(x,y,z,2*r,2*r,h,m,e,N,1)
def ball(x,y,z,a,b,c,m,N=24):
 t=np.linspace(-pi/2+.001,pi/2-.001,13)
 loft(x,y,[(z+c*sin(i),a*cos(i),b*cos(i)) for i in t],m,N)
def tube(p,r,m,N=9):
 p=P(p);v=unit(np.gradient(p,axis=0));ref=np.eye(3)[np.argmin(np.max(abs(v),axis=0))]
 u=unit(np.cross(v,ref));w=np.cross(v,u);a=np.linspace(0,2*pi,N+1)
 n=u[:,None]*np.cos(a)[None,:,None]+w[:,None]*np.sin(a)[None,:,None]
 grid(p[:,None]+r*n,n,m)
def hoop(x,y,z,r,b,m,N=64,st=0,end=360):tube([(x+r*cos(a),y+r*sin(a),z) for a in np.linspace(d(st),d(end),N+1)],b,m)
def decal(x,y,z,w,h,rect,R=0,style=8):
 a,b,c,e=rect
 v=P([[[-w/2,-h/2,0],[w/2,-h/2,0]],[[-w/2,h/2,0],[w/2,h/2,0]]])@Z(R)[:3,:3].T+[x,y,z]
 grid(v,np.tile([0,0,1],(2,2,1)),mat('ffffff',.035,.6,style),P([[a,e],[c,e],[a,b],[c,b]])/2048)
def local(m):
 global M
 old=M;M=M@m;return old
def pt(m,p):return (m@P([*p,1.]))[:3]
def bez(p,N=45):
 p=P(p);u=np.linspace(0,1,N)[:,None]
 return p[0]*(1-u)**3+3*p[1]*u*(1-u)**2+3*p[2]*u**2*(1-u)+p[3]*u**3
# Bakelite exchange phone. Heel block and beveled plinth.
box(0,0,.10,3.54,3.02,.16,rub,.058,52,.28)
box(0,0,.20,3.67,3.12,.17,bak,.068,60,.28)
box(0,0,.286,3.58,3.07,.025,gun,.008,52,.28)
loft(0,0,[(.29,1.77,1.50),(.35,1.77,1.5),(.41,1.756,1.47),(.47,1.73,1.44),(.49,1.67,1.40),(.50,.005,.005)],bak,60,.28)
# sloped lid
t=np.linspace(0,2*pi,85);xx=np.sign(np.cos(t))*abs(np.cos(t))**.3;yy=np.sign(np.sin(t))*abs(np.sin(t))**.3
lid=[]
for z,rx,ry,s in [(.42,1.68,1.41,0),(.45,1.68,1.41,0),(.48,1.67,1.39,0),(.77,1.56,1.31,.375),(.80,1.555,1.30,.375),(.84,1.54,1.29,.375),(.866,1.50,1.25,.375),(.868,1.49,1.24,.375),(.868,.001,.001,.375)]:
 lid.append(np.stack([xx*rx,yy*ry+.05,z+yy*ry*s],-1))
lid=P(lid);grid(lid,unit(np.cross(np.gradient(lid,axis=1),np.gradient(lid,axis=0))),bak)
# central dial is set into sloped lid, with metallic wire rim and recessed finger holes
dial=tr(0,-.31,.754)@X(20.556);M=dial
cyl(0,0,.018,1.024,.12,rub,.035,106);cyl(0,0,.089,.985,.063,gun,.025,106)
hoop(0,0,.119,.962,.026,chrome,105);hoop(0,0,.112,.873,.008,bronze,90)
cyl(0,0,.126,.902,.045,mat('756653',.71,.19),.012,104)
cyl(0,0,.159,.886,.024,gun,.008,104)
for i in range(10):
 a=d(34+i*29.55);x=.692*cos(a);y=.692*sin(a)
 cyl(x,y,.173,.166,.012,black,.003,33);hoop(x,y,.18,.171,.0105,chrome,33)
 b=(i+1)%10;l=512+b%5*128;o=b//5*128
 cyl(x,y,.18,.131,.009,paper,.003,32);decal(x,y,.186,.181,.181,(l+3,o+3,l+125,o+125),0)
cyl(0,0,.183,.48,.06,bak,.025,100);hoop(0,0,.215,.435,.009,chrome)
cyl(0,0,.212,.404,.024,paper,.01,72);decal(0,0,.226,.582,.582,(10,10,502,502))
hoop(0,0,.231,.394,.021,gold,96);hoop(0,0,.238,.37,.006,bronze)
hoop(0,0,.238,.91,.049,chrome,24,-33,1);box(.768,-.43,.234,.23,.094,.1,chrome)
for x,y in [(-1.22,-.58),(1.22,-.58)]:
 cyl(x,y,.042,.065,.028,gun,.009,24);box(x,y,.057,.086,.012,.008,black,.002,12)
for r,z,h,m in [(.158,.06,.085,rub),(.149,.105,.04,chrome),(.126,.138,.049,bronze),(.105,.157,.056,red)]:
 cyl(1.186,.337,z,r,h,m,.012,42)
ball(1.186,.337,.183,.101,.101,.068,red,33)
jewel=pt(dial,(1.186,.337,.213))
M=eye()
for x in [-1,1]:
 box(x,.859,1.21,.36,.78,.34,bak,.10,36,.48)
 for y in [.595,1.133]:
  box(x,y,1.46,.24,.14,.41,bak,.065,32,.39)
  box(x,y,1.651,.208,.111,.041,gun,.016,24,.4)
 cyl(x,.86,1.458,.098,.199,chrome,.016,22)
# classic handset with swept bridge and articulated speaker grilles
group='receiver'
M=tr(0,.865,1.68)@Y(90)
loft(0,0,[(a,.144+.06*(abs(a)/1.63)**3,.20+.105*(abs(a)/1.63)**2,-.20+.225*(abs(a)/1.63)**2.4) for a in np.linspace(-1.65,1.65,49)],bak,44,.53)
for s in [-1,1]:
 M=tr(s*1.53,.865,1.68)@Y(s*14)
 loft(0,0,[(-.29,.398),(-.28,.431),(-.225,.454),(-.17,.448),(-.08,.403),(.09,.338),(.192,.281),(.248,.20),(.259,.15),(.26,.001)],bak,72)
 for zz,rr,mm in [(-.236,.453,gun),(-.258,.45,bak),(-.299,.447,bak),(-.355,.425,gun),(-.370,.387,bak)]:hoop(0,0,zz,rr,.017,mm,64)
 cyl(0,0,-.318,.452,.093,bak,.025,80)
 cyl(0,0,-.368,.355,.030,gun,.01,66)
 cyl(0,0,-.381,.328,.017,mat('41474a',.57,.29),.006,84)
 for j in range(3):
  rc=.084+j*.093
  for k in range(6+j*5):
   a=2*pi*k/(6+j*5);xx=rc*cos(a);yy=rc*sin(a)
   cyl(xx,yy,-.392,.026,.008,black,.002,12)
   hoop(xx,yy,-.393,.025,.0025,gun,12)
 for rc in [.13,.224,.309]:hoop(0,0,-.394,rc,.0035,gun,51)
M=tr(-1.84,.87,1.644)@Y(-90)
for i in range(7):cyl(0,0,.04*i,.122-i*.009,.036,rub,.006,19)
M=eye();group='fixed'
# cable trailing over desk and coiled toward handset
tube(bez([(-1.64,.15,.23),(-2.41,.4,.06),(-2.8,-1.7,.25),(-2.33,-2.36,.077)]),.059,rub,14)
tube(bez([(-2.33,-2.36,.077),(-1.95,-3.15,.077),(-1.23,-1.55,.09),(-3.1,-1.3,.14)]),.059,rub,14)
# foreground glove, follows receiver after reach
group='glove'
M=tr(.391,.953,2.074)@Z(-18)
ball(.031,.01,.183,.59,.56,.33,fabric,39)
for i in range(4):
 x=(i-1.5)*.212
 for yy,zz,rx,ry,rz in [(.023,.026,.136,.411,.202),(-.28,-.082,.124,.171,.207),(-.229,-.263,.113,.148,.152)]:
  ball(x,yy+.038*i,zz+.006*i,rx,ry,rz,fabric,20)
ball(-.484,.181,-.126,.169,.252,.232,fabric,23)
M=M@tr(.166,.331,.17)@Y(61)@X(-7)
loft(0,0,[(0,.4),(.45,.48),(.47,.52),(.53,.53),(.6,.52),(.61,.55),(.78,.575),(.8,.637),(.99,.647),(1.22,.65),(3,.78)],fabric,35)
group='fixed';M=eye()
# night shift set: stained ash desk, paper forms, pencil, mug, vintage switchboard
box(0,0,-.17,20,11,.34,mat('62503d',.245,.32,1),.065,42)
for idx in range(7):
 M=tr(-3.1+R(-.12,.12),-.02+R(-.1,.1),.015+.025*idx)@Z(23+R(-3,3))
 box(0,0,0,1.98,2.81,.022,file if idx==0 else paper,.008,20)
decal(0,0,.013,1.965,2.799,(802,523,1678,1746))
M=tr(2.94,-1.37,.03)@Z(-24)
for i in range(5):box(0,0,.019*i,2.26,3.01,.018,file if i==0 else paper,.006,19)
decal(0,0,.09,2.24,2.98,(803,523,1660,1748))
M=M@tr(-.852,.0,.165)@Z(96)@Y(90)
cyl(0,0,0,.079,2.27,mat('8f321d'),.011,18);cyl(0,0,.9,.085,.17,chrome)
loft(0,0,[(-1.39,.01),(-1.134,.079)],file,18);cyl(0,0,-1.39,.015,.045,black)
M=tr(3.21,1.16,0)
loft(0,0,[(.02,.413),(.075,.515),(.116,.533),(1.2,.575),(1.24,.553),(1.247,.519),(1.21,.496),(.31,.44)],green)
hoop(0,0,1.233,.541,.026,paper)
cyl(0,0,1.076,.496,.007,mat('20170b',.425,.19))
tube([(.51+.42*cos(a),0,.626+.431*sin(a)) for a in np.linspace(-1.64,1.64,28)],.066,green)
M=eye()
for i in range(3):
 M=tr(-3.57,2.345,.19+.344*i)@Z(3+i*8)
 box(0,0,0,3.33,1.666,.34,green if i==0 else file,.038,24)
 box(.23,-.832,.02,1.67,.022,.18,paper,.003,17)
M=tr(.084,3.32,0)
box(0,0,.672,4.274,1.59,1.34,gun,.088)
box(0,-.818,.659,4.034,.107,1.161,green,.031)
for i in range(12):
 x=-1.85+i*.337
 for j in [0,1]:box(x,-.892,.24+j*.31,.22,.11,.247,gun if (i+j)%3 else file,.032,20)
 box(x,-.89,.94,.181,.045,.089,amber if i in (0,1,3,7,9) else rub,.012,16)
M=tr(.73,3.27,1.832)
box(0,0,0,2.781,1.177,.958,bak,.14)
box(0,-.582,.009,2.569,.064,.715,gun,.027)
box(0,-.61,.009,2.396,.065,.601,rub,.027)
M=M@tr(0,-.657,.016)@X(90)
decal(0,0,0,2.181,.419,(1183,3,2015,151),0,9)
M=tr(-2.87,4.211,2.36)@Z(14)
box(0,0,0,4.335,3.222,4.513,mat('2b3935',.25,.4),.284,42,.265)
for aa in [0,.16]:box(0,-1.586-aa,.347,3.96-2*aa,.322,3.367-2*aa,bak,.111,46,.36)
box(0,-1.82,.347,3.345,.367,2.614,mat('a17836',.2,.22,5),.179,46,.44)
for i in range(2):
 for j in range(5):box(.613+j*.246,-1.622,-1.371-.156*i,.166,.067,.041,amber if (j==1 and i==0) else gun,.011,14)
for i in range(2):
 old=local(tr(-1.361+i*.621,-1.597,-1.544)@X(90))
 cyl(0,0,0,.226,.261,rub);hoop(0,0,.134,.196,.011,chrome)
 M=old
M=eye()
# lit window and venetian blinds reflected in plastic
box(0,7,4.3,25,.15,9,mat('7bcfcc',.1,.32,6),.033)
for i in range(23):box(0,6.6,.18+i*.395,25,.24,.315,green,.033,13)
for x in [-8,-3.3,2.1,7.77]:
 box(x,6.23,4.61,.219,.29,9.3,gun,.039,13)
for x in [3.77,6.11,8.52]:
 for j in range(4):
  zz=.71+j*1.443
  box(x,4.322,zz,2.205,2,1.411,green,.037,17)
  box(x,3.29,zz,.92,.089,.37,gun,.038,17)
  box(x,3.235,zz,.752,.024,.262,file,.007,17)
  box(x,3.143,zz-.398,.75,.173,.108,chrome,.03,17)
# suspended badge
group='badge'
for x in [-.081,.081]:box(x,0,1.54,.102,.056,3.174,mat('3d2520'),.017,15)
hoop(0,0,0,.105,.018,chrome,27)
box(0,0,-.989,1.138,.061,1.452,gun,.024,27)
box(0,-.037,-.989,1.092,.029,1.402,paper,.01,24)
box(0,-.082,-.16,.258,.073,.282,chrome,.027,24)
M=tr(0,-.06,-.996)@X(90)
decal(0,0,0,1.074,1.383,(3,523,763,1531))
M=eye()
M=tr(0,.039,-.996)@Z(180)@X(90)
decal(0,0,0,1.094,1.409,(1669,535,2040,1520))
M=eye()
# pipelined GPU renderer: filmic lighting, material-specific highlights, tracked DOF
ctx=gl.create_standalone_context(backend='egl') if os.name!='nt' else gl.create_standalone_context()
vs="""#version 330
uniform mat4 M,VP;in vec3 p,n,al,prop;in vec2 uv;out vec3 pos,N,col,fx;out vec2 tex;
void main(){pos=(M*vec4(p,1)).xyz;N=mat3(M)*n;tex=uv;fx=prop;col=al; gl_Position=VP*vec4(pos,1);}"""
fs="""#version 330
uniform vec3 cam,redPos;uniform float clockTime,alarm;uniform sampler2D atlas,grain;uniform sampler2DShadow shade;uniform mat4 lightVP;
in vec3 pos,N,col,fx;in vec2 tex;out vec4 frag;
float sat(float x){return clamp(x,0.,1.);}
float sq(float x){return x*x;}
vec3 area(vec3 l,vec3 n,vec3 v,vec3 kd,float k,float rough,vec3 val){
 float dp=max(dot(n,l),0.); float hh=max(dot(n,normalize(v+l)),0.);
 float pp=2./sq(rough+.016);
 return val*dp*(kd+k*(.08+pow(1.-sat(dot(v,n)),4.))*pow(hh,pp)*pp*.042);
}
void main(){
 vec3 n=normalize(N); vec3 v=normalize(cam-pos); if(dot(v,n)<0.)n=-n;
 vec3 q=col; int typ=int(fx.z+.1);float k=fx.x,rough=fx.y;
 vec2 u=(pos.xy+pos.z*vec2(.71,.55)); vec3 gn=texture(grain,u*.6).xyz-.5;
 float sc=texture(grain,u*vec2(.021,1.53)).x;
 if(typ==1){
   float wood=texture(grain,u*vec2(.016,.413)).y;float grainLine=sin(257.*u.y+5.*wood+sc*15.);
   q*=.37*(.37+sc*.89+wood*.17+gn.y*.34+.13*grainLine);
   n=normalize(n+vec3(gn.y*.03,sc*.09-.05,0));
 }
 else if(typ==2)q*=.011+alarm;
 else if(typ==8||typ==9){q=pow(texture(atlas,tex).rgb,vec3(2.15));q*=.86+gn.x*.18+.14*texture(grain,u*.051).b;}
 else if(typ==7){q*=.83+gn.r*.54;}
 else {q*=.98+gn.y*.15;n=normalize(n+gn*(.009+.046*rough));}
 vec3 r=reflect(-v,n);
 vec3 a=normalize(vec3(-4.,2.,5.)-pos),b=normalize(vec3(4.,4.,3.)-pos),c=normalize(vec3(-.2,-4.,4.)-pos);
 vec4 map=lightVP*vec4(pos+n*.009,1.);vec3 p=map.xyz/map.w*.5+.5;
 float sh=.0; vec2 f=vec2(1./1536.,0.);
 if(p.x<.002||p.x>.998||p.y<.002||p.y>.998)sh=.25;
 else{sh=texture(shade,p)+texture(shade,p+f.xyy)+texture(shade,p-f.xyy)+texture(shade,p+f.yxy)+texture(shade,p-f.yxy);sh=.035+.193*sh;}
 float key=1.2+.08*sin(clockTime*5.)+.046*sin(clockTime*18.);
 float blind=.25+smoothstep(-.46,.21,sin((pos.x*.27+pos.y*.8+pos.z*1.1)*5.3+.66+.48*sin(1.7*clockTime)))*.73;
 vec3 amber=vec3(1.,.51,.19)*key;
 vec3 teal=vec3(.17,.61,.695);
 vec3 z=q*(vec3(.047,.079,.081)+(.03+.084*n.z)*teal);
 z+=area(a,n,v,q,k,rough,amber*sh*(2.+.55*blind));
 z+=area(b,n,v,q,k,rough,teal*blind*1.52);
 z+=area(c,n,v,q,k,rough+.19,vec3(1.,.75,.48)*(.233+.165*blind));
 float shadeEdge=smoothstep(-.48,.317,sin(3.67*(pos.x*.6+pos.y-.43*pos.z)+.49*sin(.92*clockTime)));
 z*=.61+.39*shadeEdge;
 float dust=texture(grain,vec2(pos.x*.396+pos.z*.208,pos.y*.52+pos.z*.227)).r;
 z+=smoothstep(.895,.99,dust)*vec3(.11,.087,.045)*(.44+.42*n.z);
 float fres=.15+.85*pow(1.-sat(dot(n,v)),3.);
 float lin=1.-abs(r.z-.47);
 float spec=pow(max(0.,lin),5.+(.71-rough)*29.)*smoothstep(.06,.9,r.y);
 float win=smoothstep(.72,.93,r.x)*pow(max(0.,1.-abs(r.y-.21)),3.+(1.-rough)*12.);
 float rim=pow(sat(dot(r,normalize(vec3(-.75,.21,.53)))),13.);
 float band=exp(-sq((r.z-.71)*6.))*smoothstep(-.2,.7,-r.y);
 z+=k*(.14+2.32*fres)*(teal*(spec*2.7+win*3.)+amber*(3.*rim+.6*band));
 float dis=length(redPos-pos);
 z+=vec3(.97,.032,.002)*alarm*sat(dot(n,normalize(redPos-pos))+.12)*(.53*q+.021)/(.084+9.*dis*dis);
 if(typ==2){z*=.23+.72*alarm;z+=vec3(2.45,.039,.006)*(.001+alarm)*(.67+gn.y*.12+dot(n,v)*.62);}
 if(typ==3)z+=amber*2.42;
 if(typ==5){
  float j=pos.x,t=clockTime*3.1;
  float hw=exp(-4.*sq(mod(j+37.+clockTime,2.43)-1.21))*.37*(.247+alarm);
  float lin=abs(pos.z-2.67-hw*(sin(j*26.+t)+.34*sin(j*11.-t)));
  float gr=step(.957,fract(pos.x*3.))+.84*step(.96,fract((pos.z-.01)*3.));
  z=vec3(1.,.4,.089)*(.08+.059*gr+.023*gn.x+.108*exp(-2.*lin)+1.08*exp(-lin*46.))*(.843+.14*sin(pos.z*411.));
 }
 if(typ==6)z=teal*1.08;
 if(typ==9)z+=q*3.;
 if(typ==1)z*=.29+.68*smoothstep(-.13,.446,max(abs(pos.x)-1.764,abs(pos.y)-1.39));
 float dep=gl_FragCoord.w;
 z=mix(z,vec3(.009,.031,.034),smoothstep(4.5,19.,1./dep)*.7);
 frag=vec4(z,1./dep);
}"""
postv="""#version 330
out vec2 uv;
void main(){uv=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(uv*2.-1.,0.,1.);}"""
postf="""#version 330
uniform sampler2D base,noiseTex;uniform float focus,amount,tm;uniform vec3 glint;in vec2 uv;out vec4 frag;
vec3 curve(vec3 x){return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.);}
void main(){
 vec4 col=texture(base,uv);
 vec2 d=(uv-.5)*vec2(.5625,1.);float blur=clamp(abs(1.-focus/max(col.a,.05))*amount,.0,.014);
 vec3 c=col.rgb;
 if(blur>.00046){
  vec2 stepv=vec2(1.777,1.)*blur;
  vec2 ray=vec2(.815,.58);
  for(int j=0;j<15;j++){
   ray=mat2(-.73737,.67549,-.67549,-.73737)*ray;
   c+=texture(base,uv+stepv*ray*sqrt((float(j)+.85)/15.)).rgb;
  }
  c*=.0625;
 }
 vec2 dt=(uv-glint.xy)*vec2(.5625,1.);
 c+=glint.z*vec3(1.,.042,.002)*(.46*exp(-length(dt)*38.)+.158*exp(-abs(dt.x)*9.-abs(dt.y)*291.));
 c*=clamp(1.122-2.97*dot(d,d),.135,1.)*.708;
 vec3 a=pow(curve(c),vec3(.4545));float noise=texture(noiseTex,gl_FragCoord.xy/512.+tm*vec2(.293,.172)).r-.5;
 a=mix(a,vec3(.018,.022,.031),.041);
 frag=vec4(a+noise*.031,1.);
}"""
prog=ctx.program(vertex_shader=vs,fragment_shader=fs)
shadow=ctx.program(vertex_shader="""#version 330
uniform mat4 M,VP;in vec3 p;void main(){gl_Position=VP*M*vec4(p,1);}""",fragment_shader="""#version 330
void main(){}""")
com=ctx.program(vertex_shader=postv,fragment_shader=postf)
def matrix(pr,key,m):pr[key].write(m.T.astype('f4').tobytes())
def make(lst):
 A,I=[],[];off=0
 for a,i in lst:A.append(a);I.append(i+off);off+=len(a)
 v=ctx.buffer(np.concatenate(A).tobytes());ix=ctx.buffer(np.concatenate(I).astype('u4').tobytes())
 return (ctx.vertex_array(prog,[(v,'3f 3f 3f 3f 2f','p','n','al','prop','uv')],ix),
         ctx.vertex_array(shadow,[(v,'3f 44x','p')],ix),v,ix)
objs={key:make(lst) for key,lst in parts.items()}; screen=ctx.vertex_array(com,[])
atl=ctx.texture(atlas.size,4,atlas.tobytes());atl.build_mipmaps();atl.anisotropy=4.
rn=ctx.texture((512,512),3,rng.integers(0,256,(512,512,3),np.uint8).tobytes());rn.build_mipmaps()
shadowmap=ctx.depth_texture((1536,1536));shadowmap.repeat_x=False;shadowmap.repeat_y=False
sfbo=ctx.framebuffer(depth_attachment=shadowmap)
lightVP=persp(71,1,.48,18.)@look((-4,2,5),(0,0,.7))
phase=sys.argv[1] if len(sys.argv)>1 else 'proof'
W=int(sys.argv[2]) if len(sys.argv)>2 else 360;H=W*16//9
col=ctx.texture((W,H),4,dtype='f2')
df=ctx.depth_renderbuffer((W,H))
fb=ctx.framebuffer([col],df)
out=ctx.simple_framebuffer((W,H),3)
matrix(prog,'lightVP',lightVP)
for idx,(tex,var) in enumerate([(atl,'atlas'),(rn,'grain'),(shadowmap,'shade')]): tex.use(idx);prog[var].value=idx
col.use(3);com['base'].value=3;com['noiseTex'].value=1
def smooth(x):
 x=min(1.,max(0.,x));return x*x*(3-2*x)
def ease(a,b,t):return smooth((t-a)/(b-a))
def lerp(a,b,f):return P(a)+(P(b)-a)*f
def motion(t):
 global group,M
 ring=sum(ease(a,a+.045,t)*(1-ease(a+.44,a+.57,t)) for a in [.60,1.50]);shake=ring*sin(60.9*t)
 lamp=(.153+.82*ring+.15*(.5+.5*cos(t*4.211))+.67*ease(25.44,26.4,t))*(1.-ease(33.588,33.712,t))
 u=ease(26.36,27.977,t)
 lift=ease(26.36,27.184,t);g=ease(25.82,26.385,t)
 flex=.033*sin(t*4.)*lift
 pivot=tr(0,.865,1.824)
 h=tr(.26*u-1.42*ease(31.14,31.81,t),-.122*lift-.433*u,1.375*lift+.192*u+flex+.061*abs(shake)+.32*ease(31.14,31.81,t))@pivot@Z(-14*u+.94*shake)@Y(12*u+2*flex+shake)@X(-74*u+2.6*shake)@np.linalg.inv(pivot)
 glove=h@tr(4.3*(1-g),-1.6*(1-g),2.612*(1-g))
 badge=tr(2.164,.286,3.682)@Y(6.*sin(t*3.)+3.)@X(4.*cos(t*3.1))@Z(-19+12.*sin(t*2.15)+180*ease(30.8,31.58,t))
 end=pt(h,(-2.087,.865,1.644))
 M=eye();group='cord';parts[group]=[]
 spring=bez([(-3.1,-1.3,.14),(-3.831,-1.085,.06),end+(-1.043,.1,-.662),end],401)
 angles=np.linspace(0,2*pi*27,len(spring));amp=.116*np.clip(13*np.sin(angles/54),0,1)
 v=unit(np.gradient(spring,axis=0));a=unit(np.cross(v,[0,1,0]));b=np.cross(a,v)
 p=spring+(amp*np.cos(angles))[:,None]*a+(amp*np.sin(angles))[:,None]*b
 tube(p,.039,rub,9)
 if group in objs:
  for i in objs[group]:i.release()
 objs[group]=make(parts[group])
 transforms=dict(fixed=eye(),receiver=h,glove=glove,cord=eye(),badge=badge)
 return transforms,lamp
def lens(t,T):
 # Full-field FPV dolly, intercut with physical macro inserts, no screen shake.
 def key(a,b,p,q):
  u=(t-a)/(b-a);f=.62*u+.38*smooth(u)
  return lerp(p,q,f)
 fadj=0.
 if t<2.867:
  v=key(0.,2.867,[-1.95,-7.8,5.55,0,.154,1.13,52,-4,.018],[1.38,-5.43,4.32,.031,-.018,1.076,53,2,.021])
 elif t<4.833:
  v=key(2.867,4.833,[-4.7,-2.61,1.65,-2.922,.379,.635,42,10,.041],[-3.97,-1.54,2.4,-2.19,.783,1.51,40,-2,.036])
 elif t<6.3:
  v=key(4.833,6.3,[.728,-3.04,2.39,2.03,.22,2.745,39,-4,.022],[1.83,-2.87,2.895,2.128,.237,2.656,44,5,.026])
 elif t<8.267:
  v=key(6.3,8.267,[-.39,-2.855,4.08,0,-.418,.965,40,-5,.036],[.25,-1.127,3.04,.02,-.407,.971,37,2,.041])
 elif t<9.967:
  v=key(8.267,9.967,[1.722,-3.842,3.742,3.082,-1.127,.124,42,9,.036],[2.028,-3.252,2.977,2.744,-1.886,.127,39,8,.039])
 elif t<11.5:
  v=key(9.967,11.5,[.921,-2.529,3.5,0,-.435,.959,48,1,.035],[.018,-.93,2.128,0,-.405,.981,43,-9,.027])
 elif t<27.9:
  v=key(25.,27.9,[-1.22,-4.99,4.011,-.2,.35,1.352,61,-4,.023],[-2.441,-3.622,2.488,-.778,.21,2.74,46,3,.023])
  v[5]+= (ease(26.15,27.41,t)-((t-25.)/2.9))*.79
 elif t<31.266:
  p=pt(T['receiver'],(-1.448,.864,1.298))
  v=key(27.9,31.266,[-1.74,-2.36,2.22,*p,43,-6,.037],[-.774,-1.08,3.171,*p,39,4,.038])
 elif t<32.8:
  v=key(31.266,32.8,[.94,-2.631,2.73,2.08,.255,2.72,45,-6,.029],[1.396,-1.847,2.42,2.133,.26,2.712,42,1,.032])
 else:
  v=key(32.8,35.,[1.544,-1.222,2.04,*jewel,38,5,.038],[1.045,-.699,1.781,*jewel,39,-4,.041])
 p,q=v[:3],v[3:6]
 return p,persp(v[6])@look(p,q,v[7]),np.linalg.norm(q-p)+fadj,v[8]
def draw(t):
 T,lamp=motion(t);pos,VP,focus,amount=lens(t,T)
 ctx.enable(gl.DEPTH_TEST)
 sfbo.use();sfbo.clear();matrix(shadow,'VP',lightVP)
 for k,o in objs.items():
  if k=='glove' and t<25.82:continue
  matrix(shadow,'M',T[k]);o[1].render()
 fb.use();fb.clear(.002,.003,.004,34.)
 matrix(prog,'VP',VP);prog['cam'].value=tuple(pos);prog['clockTime'].value=t;prog['alarm'].value=lamp;prog['redPos'].value=tuple(jewel)
 for k,o in objs.items():
  if k=='glove' and t<25.82:continue
  matrix(prog,'M',T[k]);o[0].render()
 ctx.disable(gl.DEPTH_TEST);out.use()
 jp=VP@P([*jewel,1.]);j=jp[:2]/max(.001,jp[3])*.5+.5
 com['glint'].value=(*j,lamp if jp[3]>.01 and (t<2.867 or t>=32.8 or (25<=t<=27.9)) else 0)
 for k,x in [('focus',focus),('amount',amount),('tm',t)]:com[k].value=x
 screen.render(vertices=3);raw=out.read(components=3,alignment=1)
 return raw
if __name__=='__main__':
 start=time.monotonic()
 print(ctx.info['GL_RENDERER'],W,H,flush=True)
 if phase in ('A','C'):
  N,base=(345,0) if phase=='A' else (300,25)
  pipe=subprocess.Popen(['ffmpeg','-loglevel','error','-y','-threads','1','-f','rawvideo','-s',f'{W}x{H}','-pix_fmt','rgb24','-r','30','-i','-','-filter_threads','1','-vf','vflip','-pix_fmt','yuv420p','-an','-c:v','libx264','-threads','1','-preset','veryfast','-crf','15','-movflags','+faststart',phase+'.tmp.mp4'],stdin=subprocess.PIPE)
  for i in range(N):
   pipe.stdin.write(draw(i/30+base))
   if i%20==0:print(phase,i,round(time.monotonic()-start,1),flush=True)
  pipe.stdin.close();err=pipe.wait()
  if err:raise RuntimeError('ffmpeg encoding failed')
  os.replace(phase+'.tmp.mp4',phase+'.mp4')
 else:
  seek=list(map(float,sys.argv[3:])) if len(sys.argv)>3 else [0,.82,2.8,2.87,4.8,4.84,6.23,6.3,8.16,8.27,9.91,10,11.45,25,26.4,27.34,27.94,29.9,31.21,31.3,32.75,32.81,33.62,34.8]
  cols=min(len(seek),6); sheet=Image.new('RGB',(cols*225,400*math.ceil(len(seek)/cols)))
  for idx,t in enumerate(seek):
   frame=Image.frombytes('RGB',(W,H),draw(t)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
   frame.save('proof%05d.jpg'%int(t*100),quality=97);frame.thumbnail((225,400))
   ImageDraw.Draw(frame).text((3,7),str(t),font=font(14,True),fill='white')
   sheet.paste(frame,(225*(idx%cols),400*(idx//cols)))
  sheet.save('sheet.jpg',quality=97)
 print('elapsed:',time.monotonic()-start,flush=True)

