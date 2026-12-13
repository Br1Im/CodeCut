"""Solstice / an original cel-illustrated 3D short for MIDAS.

Coordinates are decimetres, relative to the performer's eye line. The washes,
terminators and rim colours are hand-authored on vertices in the style of a
painted animation cel. No image planes, downloads, drivers or texture files.
"""
import bpy
import sys, json, os, random
from math import sin, cos, pi, sqrt, exp, atan2, radians
from functools import lru_cache
from mathutils import Vector

with open(sys.argv[sys.argv.index('--')+1],encoding='utf-8-sig') as spec:
    c=json.load(spec)
mode=c.get('camera','orbit')
root=os.path.abspath(c['dir'])
os.makedirs(root,exist_ok=True)
rng=random.Random(8191)
U=rng.uniform
palette=c.get('palette','amber')
density=min(1.6,max(.5,float(c.get('density',1))))
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.render.resolution_x=c['width']
s.render.resolution_y=c['height']
s.render.resolution_percentage=100
s.render.fps=c['fps']
s.frame_start=1
F=s.frame_end=c['frames']
s.render.image_settings.file_format='PNG'
s.render.image_settings.color_mode='RGB'
s.render.image_settings.compression=11
s.view_settings.view_transform='Standard'
s.render.threads_mode='FIXED'
s.render.threads=4
samples=max(1,int(c.get('samples',8)))
# Flat vertex washes need no noisy path-traced lighting. On software-only
# hosts Cycles also avoids the overhead of a full Eevee shader compilation.
s.render.engine='CYCLES'
s.cycles.samples=samples
s.cycles.max_bounces=0
s.cycles.use_light_tree=False
s.cycles.use_denoising=False
s.cycles.use_adaptive_sampling=False
s.cycles.pixel_filter_type='BLACKMAN_HARRIS'
s.cycles.filter_width=1.22
s.render.use_persistent_data=True
if c.get('fastEngine',sys.platform=='win32'):
    s.render.engine=next(x.identifier for x in s.render.bl_rna.properties['engine'].enum_items if x.identifier.startswith('BLENDER_EEVEE'))
    ee=getattr(s,'eevee',None)
    if hasattr(ee,'taa_render_samples'):ee.taa_render_samples=samples
    if hasattr(ee,'use_raytracing'):ee.use_raytracing=False

s.world=bpy.data.worlds.new('Afterglow')
s.world.color=(.02,.08,.2)
mat=bpy.data.materials.new('Gouache / baked vertex washes')
mat.use_nodes=True
if hasattr(getattr(mat,'cycles',None),'emission_sampling'):
    mat.cycles.emission_sampling='NONE'
nodes,links=mat.node_tree.nodes,mat.node_tree.links
nodes.clear()
out=nodes.new('ShaderNodeOutputMaterial')
emi=nodes.new('ShaderNodeEmission')
attr=nodes.new('ShaderNodeVertexColor')
attr.layer_name='Pigment'
links.new(attr.outputs[0],emi.inputs[0])
links.new(emi.outputs[0],out.inputs[0])
attr.location=(-400,0)
emi.location=(-180,0)

def clip(a): return max(0.,min(1.,a))
def lerp(a,b,u): return a+(b-a)*u
def mix(a,b,u): return tuple(lerp(x,y,clip(u)) for x,y in zip(C(a),C(b)))
@lru_cache(None)
def C(h):
    if not isinstance(h,str): return h
    return tuple(int(h[i:i+2],16)/255 for i in (0,2,4))
def grad(stops,t):
    if t<stops[0][0]:return C(stops[0][1])
    for (a,A),(b,B) in zip(stops,stops[1:]):
        if t<=b:return mix(A,B,(t-a)/(b-a))
    return C(stops[-1][1])
def link(name,data=None,parent=None,loc=(0,0,0)):
    o=bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(o)
    o.parent=parent
    o.location=loc
    return o
def key(obj,prop,t,v):
    setattr(obj,prop,v)
    obj.keyframe_insert(data_path=prop,frame=1+t*(F-1))
def animate(obj,prop,fn,n=12):
    for k in range(n+1):key(obj,prop,k/n,fn(k/n))

class Batch:
    def __init__(self):
        self.v=[];self.f=[];self.c=[]
    def pt(self,p,col):
        self.v.append(tuple(p))
        self.c.extend((*C(col),1))
        return len(self.v)-1
    def face(self,ps,col):
        self.f.append(tuple(self.pt(p,col) for p in ps))
    def grid(self,m,n,func):
        base=len(self.v)
        for j in range(n+1):
            for i in range(m+1):
                k=self.pt(*func(i/m,j/n))
                if i*j:self.f.append((k-m-2,k-m-1,k,k-1))
    def finish(self,name,parent=None):
        data=bpy.data.meshes.new(name)
        data.from_pydata(self.v,[],self.f)
        data.update()
        a=data.color_attributes.new(name='Pigment',type='BYTE_COLOR',domain='POINT')
        a.data.foreach_set('color_srgb',self.c)
        data.color_attributes.active_color=a
        data.materials.append(mat)
        return link(name,data,parent)
    def oval(self,p,r,col,n=20):
        x,y,z=p;rx,ry,rz=r
        def fn(u,v):
            az=2*pi*u; el=pi*(v-.5)
            return ((x+rx*sin(az)*cos(el),y-ry*cos(az)*cos(el),z+rz*sin(el)),col)
        self.grid(n,max(5,n//2),fn)
    def pen(self,path,col,steps=6):
        # Tapered sumi stroke in the camera-facing xz plane.
        pts=spline(path,steps)
        for i,(x,y,z,r) in enumerate(pts):
            dx=pts[min(len(pts)-1,i+1)][0]-pts[max(0,i-1)][0]
            dz=pts[min(len(pts)-1,i+1)][2]-pts[max(0,i-1)][2]
            k=r/max(.00001,sqrt(dx*dx+dz*dz))
            a=self.pt((x-dz*k,y,z+dx*k),col)
            self.pt((x+dz*k,y,z-dx*k),col)
            if i:self.f.append((a-2,a-1,a+1,a))
    def lathe(self,rows,painter,n=72,fabric=0):
        points=spline(rows,4)
        def fn(u,v):
            z,rx,ry,cy,cx=points[round(v*(len(points)-1))]
            a=(u-.5)*2*pi
            dr=fabric*(.7*sin(a*13+z*.55)+.35*cos(9*a-z*.81)+.2*sin(22*a))
            return ((cx+(rx+dr)*sin(a),cy-(ry+dr)*cos(a),z),painter(a,z,dr))
        self.grid(n,len(points)-1,fn)

def spline(path,steps):
    res=[]
    for i in range(len(path)-1):
        for j in range(steps):
            t=j/steps
            res.append(tuple(b+t*.5*((d-a)+t*((2*a-5*b+4*d-e)+t*(-a+3*b-3*d+e))) for a,b,d,e in zip(path[max(0,i-1)],path[i],path[i+1],path[min(len(path)-1,i+2)])))
    return res+[tuple(path[-1])]
def wave(o,label,fn,amp,n=18):
    if not o.data.shape_keys:o.shape_key_add(name='Rest')
    sk=o.shape_key_add(name=label)
    sk.slider_min=-1
    coords=[]
    for p in o.data.vertices:
        x,y,z=p.co
        dx,dy,dz=fn(x,y,z)
        coords.extend((x+dx,y+dy,z+dz))
    sk.data.foreach_set('co',coords)
    animate(sk,'value',amp,n)
    return sk

ink='11122e'
night='0e193a'
cyan='70c4d2'
pearl='fff8d8'
white='fffff6'
gold='ffca61'
body=link('01 • Sol / breath')
body.rotation_euler.z=radians(48)
animate(body,'location',lambda t:(.24+.03*sin(5*t),.05,.04*sin(t*8-.7)))
head=link('02 • Turn to the light',None,body)
for t,rx,ry,rz in [(0,2,-4,-27),(.22,-1,-3,-23),(.52,-4,1,-7),(.81,-5,4,4),(1,-3,3,2)]:
    key(head,'rotation_euler',t,tuple(map(radians,(rx,ry,rz-62))))
if mode in ('wide','touch','reaction'):
    body.animation_data_clear()
    head.animation_data_clear()
    arc={
        'wide':[(0,.67,-.013,40,-3,-5,1,-57),(.35,.47,.105,37,2,2,-3,-58),(.71,.133,.01,30,4,9,-3,-46),(1,.05,-.16,22,6,13,-5,-34)],
        'touch':[(0,.05,-.16,22,6,13,-5,-34),(1,.17,-.05,29,2,9,-3,-33)],
        'reaction':[(0,.17,-.05,29,2,9,-3,-33),(.18,.1,-.12,26,4,8,-2,-37),(.43,.17,.055,33,1,-2,2,-30),(.71,.26,.139,39,-2,-9,4,-21),(1,.34,.07,44,-2,-6,3,-10)]
    }[mode]
    for t,x,z,yaw,lean,pitch,roll,look in arc:
        key(body,'location',t,(x,.04,z))
        key(body,'rotation_euler',t,(radians(-lean*.4),radians(lean),radians(yaw)))
        key(head,'rotation_euler',t,tuple(map(radians,(pitch,roll-lean,look-yaw))))
# Jaw, cheek, eye socket and brow cross-sections, tapering to a slight chin.
profile=spline([(-1.04,.028,-.814,-.76),(-.987,.162,-.88,-.43),(-.9,.314,-.891,-.035),(-.77,.5,-.898,.28),(-.55,.717,-.912,.644),(-.29,.825,-.953,.913),(-.12,.86,-.949,1.04),(.11,.877,-.934,1.12),(.39,.888,-.926,1.106),(.74,.823,-.803,1.005),(1.05,.56,-.52,.802),(1.204,.221,-.165,.42),(1.23,.019,.082,.106)],10)
def prof(z):
    lo,hi=0,len(profile)-1
    while hi-lo>1:
        mi=(lo+hi)//2
        if profile[mi][0]<z:lo=mi
        else:hi=mi
    a,b=profile[lo],profile[hi]
    return tuple(lerp(x,y,clip((z-a[0])/(b[0]-a[0]))) for x,y in zip(a[1:],b[1:]))
def front(x,z):
    rx,y1,y2=prof(z)
    a=1-sqrt(max(0.,1-(x/rx)**2))
    nose=(.145*exp(-((z+.318)/.109)**2)+.052*exp(-((z+.17)/.228)**2))*exp(-(x/.091)**2)
    return y1+(y2-y1)*(.33*a+.17*a*a)-nose-.025*exp(-((z+.627)/.128)**2-(x/.25)**2)
def facepoint(u,v):
    z=-1.04+v*2.27
    rx,y1,y2=prof(z)
    a=(u-.5)*2*pi
    x=rx*sin(a)
    y=front(x,z) if cos(a)>0 else ((y1+y2)*.5-(y2-y1)*.5*cos(a))
    f=x+.085*sin(6*z)-.08*z+.28*exp(-((z-.482)/.365)**2)
    h=grad([(-.96,'fffec0'),(-.81,'ffe9a7'),(-.56,'fff3cc'),(-.18,'ffe3be'),(.245,'ffd7b1'),(.27,'e9927a'),(.40,'c47076'),(.78,'995775'),(.97,'69aabe')],f)
    h=mix(h,'ec7874',.43*exp(-((abs(x)-.46)/.215)**2-((z+.25)/.135)**2)+.36*exp(-(x/.16)**2-((z+.358)/.064)**2))
    h=mix(h,'e7806b',.52*exp(-((abs(x)-.338)/.257)**2-((z-.11)/.099)**2))
    return ((x,y,z),h)
b=Batch()
b.grid(168,105,facepoint)
def brush(b,path,col,offset=.025):
    b.pen([(x,front(x,z)-offset,z,r) for x,z,r in spline(path,5)],col,1)
def mark(b,x,z,rx,rz,col,off=.025):
    b.oval((x,front(x,z)-off,z),(rx,.006,rz),col,16)
for side in [-1,1]:
    b.oval((.85*side,-.04,-.202),(.136,.129,.232),'d28070',24)
    b.oval((.884*side,-.142,-.211),(.081,.036,.143),'994866')
    brush(b,[(side*x,z,r) for x,z,r in [(.111,.212,.004),(.293,.273,.026),(.486,.291,.018),(.673,.246,.001)]],night)
    brush(b,[(side*x,z,r) for x,z,r in [(.182,.111,.001),(.375,.164,.009),(.56,.143,.003)]],'8a485a')
    for j in range(5):
        x=side*(.35+.042*j); z=-.242+.031*j/5
        brush(b,[(x-.012,z-.032,.003),(x+.012,z+.013,.002)],'cd6262')
for x,z,r in [(.521,-.195,.012),(.483,-.22,.006),(-.329,-.216,.006),(-.431,-.234,.008),(-.512,-.184,.007),(.381,-.195,.006)]:
    mark(b,x,z,r,r,'824656')
brush(b,[(.012,-.149,.001),(.048,-.312,.013),(.093,-.378,.015),(.012,-.4,.001)],'ac5355',.014)
mark(b,-.022,-.311,.018,.012,'fffce6')
brush(b,[(-.172,-.617,.002),(-.048,-.625,.022),(.006,-.634,.021),(.059,-.625,.023),(.179,-.597,.002)],'c85c57')
brush(b,[(-.164,-.62,.001),(-.06,-.655,.028),(.033,-.655,.032),(.176,-.598,.001)],'ee8775')
brush(b,[(-.184,-.61,.003),(-.115,-.63,.011),(.005,-.639,.007),(.116,-.625,.009),(.189,-.587,.003)],'642437',.042)
brush(b,[(-.077,-.667,.001),(-.028,-.67,.008),(.023,-.664,.001)],pearl,.044)
face=b.finish('Porcelain • blushing cheeks, sculpted nose and lips',head)
if mode in ('wide','reaction'):
    def expression(x,y,z):
        k=clip((abs(x)-.038)/.13)*clip((.27-abs(x))/.06)*clip((.12-abs(z+.62))/.054)*clip((-y-.79)/.069)
        return (.115*x*k,-.007*k,.045*k)
    wave(face,'Smile',expression,lambda t:-.79+1.65*clip((t-.49)/.38) if mode=='reaction' else -.79)
eyes=Batch()
for side in [-1,1]:
    def eyeuv(u,v):
        x=side*(.133+.49*u)
        mid=-.046+.086*u
        a=max(0,sin(pi*u))
        upper=mid+.120*a**.72
        lower=mid-.122*a**.83
        z=lerp(lower,upper,v)
        return x,front(x,z)-.028-.034*a*4*v*(1-v),z
    def gaze(u,v):
        x,y,z=eyeuv(u,v)
        d=((x-(side*.364-.024))/.113)**2+((z-.011)/.147)**2
        if d>1:h='fff6e4' if v<.78 else 'd4afaf'
        elif d>.81:h=ink
        elif d<.24:h='061534'
        else:h=grad([(-.11,'ffdf7b'),(-.087,'70ffdd'),(-.044,'129baa'),(.006,'126686'),(.075,'101836')],z)
        return (x,y,z),h
    eyes.grid(80,48,gaze)
    eyes.pen([(x,y-.025,z,.009+.019*(u**.6)+.019*sin(u*pi)) for u in [j/46 for j in range(47)] for x,y,z in [eyeuv(u,1)]],ink,1)
    eyes.pen([(x,y-.021,z,.0095*u+.002) for u in [j/46 for j in range(47)] for x,y,z in [eyeuv(u,0)]],'59273d',1)
    brush(eyes,[(side*.504,.103,.015),(side*.603,.068,.035),(side*.718,.119,.001)],ink,.046)
    for i in range(3):
        brush(eyes,[(side*(.50+i*.047),.093-i*.018,.013),(side*(.55+i*.052),.156-i*.019,.001)],ink,.056)
    for xx,z,r,h in [(-.045,.055,.029,white),(.048,-.053,.014,white),(-.033,-.073,.008,gold)]:
        mark(eyes,side*.364-.024+xx,z,r,r,h,.089)
e=eyes.finish('Eyes • enamel, limbal ring, lashes, twin glints',head)
if mode in ('wide','reaction'):
    def glance(x,y,z):
        k=clip((.23-abs(abs(x)-.365))/.086)*clip((.158-abs(z))/.066)
        return (-.046*k,-.009*k,.033*k)
    wave(e,'Follow the ray',glance,lambda t:.65-1.42*clip((t-.21)/.35) if mode=='wide' else -.75+1.47*clip((t-.092)/.111)-.88*clip((t-.63)/.2),27)
def blink_delta(x,y,z):
    z1=-.128+.13*abs(x)
    return (0,min(0.,front(x,z1)-front(x,z)),.93*(z1-z))
blink=wave(e,'Slow blink',blink_delta,lambda t:0,1)
for t,v in ([(.26,0),(.291,.99),(.354,.99),(.401,0)] if mode=='reaction' else [(.264,0),(.28,.99),(.3,.99),(.331,0)]):
    key(blink,'value',t,v)

hair=Batch()
def cap(u,v):
    a=pi*(2*u-1)
    phi=v*(1.304+.6*clip((abs(a)-.55)/.79)+1.2*clip((abs(a)-1.4)/.59))
    x=1.04*sin(a)*sin(phi)
    y=.074-1.157*cos(a)*sin(phi)
    z=.204+1.252*cos(phi)
    return ((x,y,z),grad([(-1,pearl),(-.926,'be975a'),(-.87,'477593'),(-.68,'163464'),(.5,'0b1838'),(.83,'193569'),(.975,'66a7be')],x))
hair.grid(84,46,cap)
hair.oval((0,.48,-.5),(.945,.61,1.66),'101938',38)
def lock(path,style=0):
    pts=spline(path,9)
    def f(u,v):
        j=round(v*(len(pts)-1))
        x,y,z,r=pts[j]
        dx=pts[min(len(pts)-1,j+1)][0]-pts[max(0,j-1)][0]
        dz=pts[min(len(pts)-1,j+1)][2]-pts[max(0,j-1)][2]
        a=(u-.5)*2*pi
        k=sin(a)*r/max(.0001,sqrt(dx*dx+dz*dz))
        X=x-dz*k;Y=y-.53*r*cos(a);Z=z+dx*k
        q=sin(a)
        h=grad([(-1,'090e2c'),(-.9,'356481'),(-.79,'1c4469'),(-.28,'172c59'),(.36,'0b1c42'),(.68,'091635'),(.98,'203759')],q)
        if style==1:h=mix(h,'080e26',.43)
        g=Z+.17*X+.048*sin(X*12)
        if .68<g<.86 and -.8<q<.48:
            h=mix(h,'6cbdcb',(.65 if g<.8 else .25)*(.6+.4*sin(8*q)))
        if q<-.89 and (X<-.23 or Z>1.17):h=mix(h,'ffcb6a',.91)
        if q>.93:h=mix(h,'3d87a8',.52)
        return (X,Y,Z),h
    hair.grid(26,len(pts)-1,f)
for i in range(13):
    p=i/12
    x=-.877+1.79*p
    reach=U(1.7,3.8)*(.44+.6*p)
    h2=-3.27+1.88*p+U(-.45,.48)
    lock([(x*.45,.314,1.22,.06),(x,.48,.21,.23),(x*1.03,.39,-.64+.47*p,.33),(x+.46,.58,-1.69+.87*p,.33),(x+reach*.67,.62,h2+.26*sin(9*p),.19),(x+reach,.985,h2+U(-.32,.49),.002)],1)
for pts in [
    [(-.14,-.138,1.392,.083),(-.66,-.469,1.169,.245),(-.98,-.31,.497,.189),(-.97,-.39,-.36,.137),(-.816,-.36,-1.17,.102),(-.845,-.198,-1.83,.001)],
    [(-.12,-.22,1.388,.102),(-.548,-.81,.94,.278),(-.692,-.823,.427,.167),(-.765,-.78,-.169,.076),(-.673,-.797,-.806,.041),(-.754,-.717,-1.19,.001)],
    [(-.166,-.53,1.303,.079),(-.18,-.999,.947,.19),(-.322,-1.048,.548,.161),(-.503,-.976,.219,.004)],
    [(-.133,-.55,1.336,.125),(-.052,-.986,.992,.227),(-.113,-1.12,.529,.099),(-.245,-1.06,.104,.001)],
    [(-.185,-.415,1.352,.068),(.391,-.571,1.244,.241),(.813,-.518,.848,.218),(1.016,-.218,.326,.124),(1.54,.246,.13,.001)],
    [(-.191,-.505,1.318,.078),(.228,-.934,.995,.256),(.538,-.9,.594,.179),(.902,-.627,.253,.066),(1.15,-.307,.223,.001)],
    [(-.188,-.484,1.334,.06),(.048,-1.007,.922,.143),(.172,-1.076,.55,.131),(.398,-1.005,.183,.002)],
    [(-.144,-.253,1.38,.048),(.559,-.426,1.164,.141),(.82,-.609,.462,.137),(.767,-.661,-.146,.089),(.69,-.594,-.549,.06),(.881,-.409,-1.17,.001)],
    [(.582,-.265,.911,.05),(.955,-.159,.495,.149),(1.09,.139,-.086,.108),(1.902,.29,-.561,.079),(2.62,.31,-.479,.002)],
    [(.85,-.187,.619,.048),(1.05,.023,.335,.059),(1.315,.096,-.091,.033),(1.95,.063,-.107,.001)],
]:
    lock(pts)
for i in range(15):
    p=U(-1.6,.47)
    hair.pen([(.882,.26,.6,.011),(1.15,.388,p+.24,.014),(1.78,.372,p,.012),(2.47,.669,p+U(-.87,.31),.009),(3.42,.51,p+U(-1.1,.2),.001)],rng.choice([night,'245879','081734']),8)
for path in [
    [(-.73,-.7,.66,.005),(-.636,-.93,.36,.013),(-.69,-.917,-.19,.01),(-.782,-.85,-.736,.001)],
    [(-.27,-1.01,1.02,.009),(-.451,-1.095,.498,.009),(-.641,-1.018,.205,.001)],
    [(-.107,-.94,1.08,.007),(.023,-1.171,.513,.013),(.22,-1.06,.13,.001)],
    [(.426,-.84,.889,.009),(.677,-.962,.306,.011),(.727,-.837,.052,.001)],
    [(.606,-.73,.543,.009),(.83,-.75,-.027,.011),(.976,-.42,-.83,.001)],
    [(-.19,-.121,1.383,.005),(.017,-.243,1.55,.014),(.395,-.176,1.54,.007),(.585,-.127,1.492,.001)]
]:hair.pen(path,ink)
h=hair.finish('Indigo • forty sweeping locks and flyaways',head)
def blow(x,y,z):
    k=clip((.15-z)/2)**1.55
    return (.24*k,-.045*k,k*.21*sin(1.4*x))
wave(h,'Long breeze',blow,lambda t:.67*sin(12*t-1)+.26*sin(19*t))
wave(h,'Lift',lambda x,y,z:(0,.029*max(0,x-1),.16*max(0,x-1)*cos(x)),lambda t:sin(t*16-.25))
# Hammered gold pins and ear jewellery.
a=Batch()
for j in range(2):
    a.pen([(.625,-.976,.455+j*.094,.005),(.766,-.875,.594+j*.088,.018),(.913,-.677,.71+j*.094,.012)],gold)
a.oval((.919,-.219,-.337),(.049,.039,.049),gold)
a.oval((.905,-.252,-.316),(.018,.012,.018),white)
for i in range(24):
    t=2*pi*i/24
    a.oval((.919+.084*sin(t),-.218,-.491+.154*cos(t)),(.013,.014,.025),gold if i<14 else pearl,8)
a.pen([(.919,-.222,-.626,.012),(.938,-.232,-.769,.015),(.919,-.222,-.924,.001)],gold)
a.oval((.929,-.234,-.837),(.041,.032,.091),'6ee3d6')
a.oval((.918,-.269,-.796),(.011,.009,.023),pearl)
a.finish('Celadon and gold • drop earring',head)
# Bodice and scarf.
d=Batch()
d.lathe([(-1.995,.959,.671,.09,0),(-1.62,.496,.416,.10,0),(-1.279,.416,.387,.12,0),(-.39,.494,.428,.12,0)],lambda a,z,r:grad([(-1.35,'fff4bf'),(-1,'ffbf7e'),(-.68,'db7160'),(.1,'a94c56'),(.81,'703866')],a))
def muslin(a,z,r):
    return grad([(-1.4,'ffdd84'),(-1.15,'fffed6'),(-.05,'fff2c7'),(.05,'fdce9d'),(.12,'b5c5ce'),(.54,'98b4ce'),(1.1,'5679a0'),(1.36,'263e6b'),(1.55,'5090b4')],a+r*5+.104*sin(z*2))
d.lathe([(-10.6,2.088,1.128,.116,0),(-6.3,1.688,1.028,.116,0),(-5.4,1.364,.93,.113,0),(-4.787,1.227,.873,.123,0),(-3.62,1.542,1.1,-.037,0),(-2.828,1.634,.947,.117,0),(-2.212,1.798,.742,.138,0),(-1.924,1.448,.659,.132,0),(-1.633,.648,.562,.076,0),(-1.436,.484,.489,.071,0)],muslin,120,.067)
for side in [-1,1]:
    if side==-1 and mode in ('wide','touch'):continue
    d.lathe([(-10.1,.283,.381,.111,2.221*side),(-6.14,.383,.481,.141,2.127*side),(-5.68,.481,.565,.201,2.087*side),(-4.603,.47,.619,.133,1.97*side),(-3.409,.52,.65,.182,1.806*side),(-2.612,.526,.646,.184,1.711*side),(-2.165,.343,.468,.214,1.714*side),(-2.031,.127,.234,.281,1.569*side)],lambda a,z,r:muslin(a+side*.66,z,r),64,.066)
    d.pen([(side*1.208,.327,-2.047,.083),(side*1.19,.027,-1.858,.11),(side*1.186,-.38,-1.854,.119),(side*1.197,-.723,-2.698,.114),(side*1.101,-.875,-3.591,.131),(side*1.082,-.722,-4.371,.112),(side*.97,-.726,-5.631,.114)],night)
    d.pen([(side*1.178,.283,-2.053,.009),(side*1.16,-.007,-1.874,.013),(side*1.157,-.418,-1.862,.012),(side*1.169,-.747,-2.711,.016),(side*1.071,-.899,-3.61,.011)],gold)
    for j in range(3):
        d.pen([(side*(1.535+.165*j),-.536,-2.191-.129*j,.002),(side*(1.554+.15*j),-.594,-2.678-.128*j,.021),(side*(1.781+.08*j),-.609,-3.285-.196*j,.003)],'8ba4ba')
for j in range(4):d.oval((0,-1.22,-3.338-j*.394),(.044,.018,.048),gold,12)
d.finish('Linen • pleats and suspender piping',body)
r=Batch()
rust='cb392d' if palette=='amber' else '95254d' if palette=='ice' else '20736d'
def silk(a,z,dr):
    return grad([(-1.45,'ffb740'),(-.82,'fa6527'),(-.6,rust),(-.2,'a41b34'),(.48,'822235'),(1.24,'521d3c'),(1.54,'2a2440')],a+dr*4+sin(z*15+a*1.19)*.36)
r.lathe([(-1.967,.64,.681,.03,0),(-1.792,.819,.736,.06,0),(-1.622,.678,.737,.055,0),(-1.425,.698,.647,.061,0),(-1.253,.491,.502,.135,0)],silk,88,.045)
for j in range(2):
    def ribbon(u,v):
        x=.426+u*(4.4-j*.57)
        z=-1.636-.52*j*u+.26*sin(8*u-j*.9)*u+.24*u+(v-.5)*(.476-.106*j+.09*sin(u*9+j))
        return (x+.153*v,.188+.11*sin(6*u)+.13*cos(pi*v),z),grad([(0,'651935'),(.085,gold),(.132,rust),(.41,'b82631'),(.78,'f4482d'),(.972,'ffae48')],v+.074*sin(u*7))
    r.grid(64,20,ribbon)
r.pen([(-.349,-.606,-1.713,.069),(-.225,-.836,-1.926,.198),(-.174,-1.008,-2.688,.136),(-.319,-1.214,-3.164,.028)],rust)
r.pen([(-.309,-.864,-1.853,.098),(-.148,-.941,-2.132,.15),(.316,-1.104,-2.582,.128),(.341,-1.171,-2.942,.009)],'a62335')
r.oval((-.299,-.824,-1.847),(.187,.154,.193),rust)
r=r.finish('Vermilion • silk on the wind',body)
wave(r,'East',lambda x,y,z:(0,.05*x,.38*clip((x-1)*.52)*sin(x*1.8)),lambda t:sin(10*t))
wave(r,'West',lambda x,y,z:(0,.01*x,.38*clip((x-1)*.52)*cos(x*1.8)),lambda t:cos(10*t))


# Gradient sky and sun, on a separate far plane. Height is in scene units.
sky=Batch()
sx,sy,sz=-3.358,26,2.38
def firmament(u,v):
    x=80*(u-.5);z=32*(v-.5)
    d=sqrt((x-sx)**2+(z-sz)**2)
    h=grad([(-6,'bc8185'),(-3,'ffc85b'),(-1,'ffe398'),(.3,'ffd68c'),(2,'f99b65'),(3.9,'c6807e'),(6,'696698'),(9,'2c5289'),(14,'0b2552')],z)
    h=mix(h,'fff9ae',.74*exp(-(d/2.08)**2)+.32*exp(-(d/5)**2))
    return (x,sy+.14,z),h
sky.grid(260,131,firmament)
sky.oval((sx,sy,sz),(.816,.024,.816),white,80)
sky.finish('04 • Saffron sun')



# Breaks of high cloud, multiple parallax ridges and sunlit treeline.
far=Batch()
for j in range(24):
    z=U(-1.11,9.3)
    x=U(-14,15)
    size=U(.15,1.34)
    for i in range(7):
        tx=x+U(-1.66,1.66)*size
        tz=z+.17*(tx-x)+U(-.15,.095)
        r=U(.249,.94)*size
        h=grad([(-.4,'fff1ae'),(2,'ffe89e'),(4,'e0a587'),(6,'a4879a'),(9.1,'56739b')],tz)
        far.pen([(tx-r,24,tz-.104*r,0),(tx,24,tz,.077*r),(tx+r,24,tz+.09*r,0)],h,4)
        far.pen([(tx-r,23.98,tz-.1*r,0),(tx,23.98,tz-.059*r,.016*r),(tx+r,23.98,tz+.09*r,0)],mix(h,'ffe8ae',.51),4)
for layer,(y,z,top,bot) in enumerate([(22,-1.47,'e7987b','db8e74'),(18,-2.092,'797199','936484'),(14,-2.772,'4e6185','294563'),(11,-3.117,'315171','213b5b'),(10,-3.54,'ffd870','964729')]):
    for i in range(231):
        x=i*.14-16
        Z=z+.24*cos(x*.61+layer*2)+.11*sin(x*1.14-layer)+.3*sin(x*.32-layer*.87)+U(-.06,.06)
        a=far.pt((x,y,Z),mix(top,'ffc676',.35*exp(-((x+3)/2.45)**2)))
        far.pt((x,y,-16),bot)
        if i:far.f.append((a-2,a-1,a+1,a))
        if layer==3:
            r=U(.047,.3)
            far.oval((x,y-.08,Z+.071),(r,.155,r*U(.98,1.73)),rng.choice(['2e486b','325579','41637c','2f476b']),8)
far.finish('Distant ranges / canals of light')

def ear(g,x,y,z,L,theta,detail):
    # Axes follow the bending rachis. Chaff on opposite sides alternates in
    # height; an individual sunward facet and a tapering awn catch the light.
    q=U(-.3,.25)
    base=rng.choice(['744735','8c4d29','ae5e2a','94501d','984e24'])
    light=rng.choice(['ffc955','ffdc70','ffb436','ffe08c','ffb849'])
    if y<-7:
        base=mix(base,'25203c',.48)
        light=mix(light,'faa431',.2)
    if y>4:
        base=mix(base,'d87636',.35);light=mix(light,'ffeaa0',.18)
    hl=mix(light,'ffffca',U(.49,.94))
    def p(u,v,w=0):
        a=theta+.3*v
        return (x+L*(u*cos(a)+v*sin(a)),y+L*(w+q*v*.28),z+L*(v*cos(a)-u*sin(a)))
    t=sin(theta)
    def stem(u,v):
        return x-L*t*(v-.28*v*v)+u*L,y+q*v*.3,z-3.63*L*v
    for j in range(6):
        w=j/5
        a=g.pt(stem(-.012,w),mix(hl,base,.63*w))
        g.pt(stem(.012,w),mix(base,'342342',w))
        if j:g.f.append((a-2,a-1,a+1,a))
    for j in range(2):
        a=U(.114,.571)
        k=U(.48,.98)*(-1 if j else 1)
        X,Y,Z=stem(0,a)
        g.pen([(X,Y,Z,.0001),(X+L*.29*k,Y+.049,Z+L*.35,.044*L),(X+L*.71*k,Y+.1,Z+L*.59,.001)],mix(light,base,U(.05,.87)),3)
    n=14 if detail else 9
    for j in range(n):
        side=1 if j%2 else -1
        v=j*.79/n
        h=(.275 if detail else .361)*(1-.24*v)
        w=(.126 if detail else .136)*(1-.36*v)
        fleck=U(.01,.34)
        A=g.pt(p(0,v,-.009),base)
        B=g.pt(p(side*w*.97,v+.49*h,-.021),mix(light,base,fleck))
        D=g.pt(p(side*w,v+h),hl)
        E=g.pt(p(side*.023,v+.7*h,-.031),mix(light,base,.36))
        K=g.pt(p(side*w*.52,v+.49*h,-.059),mix(light,base,.27 if side==1 else .01))
        g.f.extend([(A,B,K),(B,D,K),(D,E,K),(E,A,K)])
        if detail or j%3:
            g.face([p(side*w-.008,v+.88*h),p(side*w+.008,v+.88*h),p(side*(w+U(.034,.12)),v+h+U(.099,.255))],hl if side<0 else light)
    g.face([p(-.036,.753),p(.037,.753),p(0,1.024)],hl)
field=Batch()
field.face([(-22,-12,-8.56),(22,-12,-8.56),(22,12,-8.56),(-22,12,-8.56)],'79482b')
for j in range(round(720*density)):
    x=U(-6,6);y=U(.52,9.65)
    z=-4.85+.11*y+U(-.45,.31)+.26*sin(x*.91+y*.67)
    ear(field,x,y,z,U(.69,1.19),U(-.28,.27),False)
for j in range(round(125*density)):
    x=U(-4,4);y=U(-6.5,.4)
    if y>-2.25 and abs(x)<2.13:continue
    z=-5.85+U(-1.44,.85)+clip(abs(x)*.39)*U(.15,1.23)
    if mode=='touch' and x<-2.35:continue
    ear(field,x,y,z,U(.71,1.26),U(-.42,.34),True)
for j in range(round(31*density)):
    x=U(-3.1,3.1);y=U(-9.5,-6.55)
    z=U(-6.41,-5.24)+.62*abs(x)
    if mode=='touch' and x<-1.85:continue
    ear(field,x,y,z,U(.75,1.22),U(-.42,.19),True)
for x,y,z,L,tilt in [(-1.48,-4.223,-3.762,1.128,-.203),(1.593,-4.14,-3.952,1.04,-.114),(-2.01,-8.7,-3.42,1.28,-.04),(-1.43,-7.2,-4.56,1.39,.14),(-.84,-6.24,-4.88,1.2,-.12),(.39,-8,-4.76,1.3,-.03),(1.2,-6.31,-4.32,1.17,.094),(1.826,-7.48,-3.691,1.219,-.477),(-1.12,-10.3,-5.09,1.23,.27),(-1.56,-8.17,-3.816,1.21,-.23)]:
    if mode=='touch' and x<0:continue
    ear(field,x,y,z,L,tilt,True)
if mode in ('wide','touch'):
    sweep=link('07 • Reach / shoulder',None,body,(-1.61,.14,-2.33))
    grip=link('08 • Rolling wrist',None,sweep,(0,0,-3.067))
    angles=[(0,8,-12),(.42,21,-4),(.78,32,1),(1,42,6)] if mode=='wide' else [(0,42,6),(.27,49,11),(.63,61,1),(1,69,-12)]
    for t,arm,hand in angles:
        key(sweep,'rotation_euler',t,(radians(-17),radians(arm),radians(-13)))
        key(grip,'rotation_euler',t,(radians(6),radians(hand),radians(-5+13*t)))
    sleeve=Batch()
    sleeve.lathe([(-3.121,.265,.279,0,0),(-2.87,.286,.274,.007,0),(-2.79,.357,.367,0,0),(-2.57,.498,.436,.017,0),(-1.84,.439,.432,.085,0),(-1.32,.462,.442,.152,0),(-.57,.586,.531,.088,0),(-.221,.536,.573,.072,0),(.17,.448,.45,.048,0),(.38,.224,.258,.019,0),(.408,.033,.031,0,0)],muslin,66,.039)
    sleeve.lathe([(-3.163,.298,.314,0,0),(-3.122,.317,.321,0,0),(-2.91,.336,.333,0,0),(-2.839,.365,.36,0,0)],muslin,48)
    sleeve.lathe([(-2.934,.35,.357,0,0),(-2.898,.36,.359,0,0)],lambda a,z,r:night,42)
    sleeve.oval((.06,-.324,-3.023),(.068,.035,.068),gold)
    sleeve.oval((.037,-.36,-3.031),(.027,.011,.036),white)
    sleeve.finish('Pleated silk / brass clasp',sweep)
    palm=Batch()
    def peach(a,z,r):
        return grad([(-1.5,'fffac0'),(-1.12,'ffce79'),(-.61,'fff0bf'),(-.08,'ffdb9c'),(.17,'ffa17e'),(.39,'d76858'),(.92,'983e55'),(1.33,'663653')],a+.123*sin(z*18))
    palm.lathe([(-.918,.25,.083,.013,.024),(-.831,.328,.127,0,.005),(-.605,.35,.156,0,0),(-.342,.282,.187,0,0),(-.067,.226,.183,.015,0),(.173,.218,.221,.016,0)],peach,48)
    for i,(cx,L,side) in enumerate([(-.242,.654,-.169),(-.088,.846,-.061),(.084,.93,.051),(.242,.811,.181)]):
        R=.071 if i==0 else .084
        palm.lathe([(-.76-L,.005,.006,.153,cx+side),(-.732-L,.043,.039,.127,cx+side),(-.684-L,.059,.055,.089,cx+side*.995),(-.76-L*.681,.067,.067,.017,cx+side*.813),(-.76-L*.442,R*.97,R,-.033,cx+side*.559),(-.815,R*1.03,R*1.24,-.042,cx),(-.646,R*.87,R,.003,cx*.911)],peach,18)
        palm.oval((cx+side*.96,.011,-.642-L),(.044,.018,.078),'f7a68b',14)
    palm.lathe([(-1.051,.012,.014,.261,.459),(-1.022,.052,.059,.24,.461),(-.887,.08,.08,.138,.471),(-.706,.097,.095,.081,.423),(-.565,.117,.119,.03,.337),(-.369,.093,.122,.018,.211),(-.312,.047,.046,.023,.174)],peach,24)
    palm.finish('Resting fingers',grip)
    for i in range(8):
        x=-3.34-.277*i
        stems=Batch()
        ear(stems,x,-2.97+U(-.19,.13),-5.72+.115*i,U(.82,1.18),U(-.27,.18),True)
        reed=stems.finish('Responding ear %02d'%i)
        if mode=='touch':
            def tip(x,y,z):
                q=clip((z+7.86)/2.92)**2
                return (-.52*q,.116*q,-.157*q)
            wave(reed,'Contact and release',tip,lambda t:exp(-((t-.05-i*.09)/.14)**2)-.34*exp(-((t-.29-i*.09)/.12)**2),24)
    if mode=='wide':
        for j in range(82):
            ear(field,U(-3.9,3.9),U(-14.18,-9.6),U(-7.317,-6.539),U(.884,1.31),U(-.46,.17),True)
    if mode=='touch':
        for j in range(136):
            ear(field,U(-8.27,-5.9),U(.34,7.53),U(-5.154,-4.48),U(.747,1.13),U(-.28,.27),False)
        for j in range(47):
            ear(field,U(-6.9,-2.4),U(-1.33,.4),U(-6.96,-5.51),U(.78,1.28),U(-.4,.28),True)
        for j in range(16):
            ear(field,U(-5.84,-3.21),U(-4.42,-2.7),U(-7,-6.38),U(.91,1.33),U(-.27,.18),True)
g=field.finish('05 • Wheat gold / bending awns',None)
def gust(x,y,z,phi):
    k=.215*clip((z+8.5)*.24)
    a=x*.42+y*.9+phi
    return (k*sin(a),.19*k*cos(a),-.17*k*sin(a))
wave(g,'South wind',lambda x,y,z:gust(x,y,z,0),lambda t:sin(t*12-.7))
wave(g,'Wave train',lambda x,y,z:gust(x,y,z,pi/2),lambda t:cos(t*12-.7))
dust=Batch()
for i in range(119):
    x=U(-7,6);y=U(-1.2,9);z=U(-4.05,3.113)
    r=U(.006,.026)
    dust.pen([(x-r,y,z-.55*r,.001),(x,y,z,r*.57),(x+1.6*r,y,z+r,.001)],rng.choice([pearl,white,gold]),2)
mot=dust.finish('Floating husks')
animate(mot,'location',lambda t:(3.27*t-.8,0,.32*sin(4*t)))
wave(mot,'Air',lambda x,y,z:(.2*sin(x),0,.41*cos(x+3*y)),lambda t:cos(t*6))

cam=link('06 • Dawn dolly',bpy.data.cameras.new('Portrait'))
s.camera=cam
cam.data.sensor_fit='VERTICAL'
cam.data.sensor_height=24
cam.data.lens=60.
cam.data.clip_start=.1;cam.data.clip_end=160
def camera(t,x,y,z,tx,tz):
    cam.location=(x,y,z)
    cam.rotation_euler=(Vector((tx,0,tz))-cam.location).to_track_quat('-Z','Y').to_euler()
    for path in ('location','rotation_euler'):key(cam,path,t,getattr(cam,path))
mode=c.get('camera','orbit')
if mode=='wide':
    camera(0,2.994,-32.8,-2.83,-.177,-2.132)
    camera(.53,1.56,-30,-2.37,-.114,-2.154)
    camera(1,-.519,-27.9,-1.89,-.59,-2.15)
elif mode=='touch':
    camera(0,-3.54,-13.6,-4.49,-4.04,-4.926)
    camera(.5,-4.2,-12.1,-4.419,-4.56,-4.201)
    camera(1,-4.909,-12.58,-3.867,-4.64,-3.625)
elif mode=='reaction':
    camera(0,-.52,-21.38,-1.56,-.39,-1.18)
    camera(.52,.56,-16.29,-.837,-.217,-.659)
    camera(1,1.145,-13.05,-.438,.025,-.452)
elif mode=='locked':
    camera(0,.15,-24,-1.45,-.08,-1.076)
elif mode=='push':
    camera(0,-.01,-32,-1.89,-.133,-1.791)
    camera(1,.01,-18.95,-.849,-.134,-.553)
else:
    camera(0,-.82,-32,-1.932,-.186,-1.892)
    camera(.53,.04,-24.78,-1.4,-.131,-1.074)
    camera(1,.673,-16.956,-.84,-.09,-.478)
s.frame_set(1)
s.render.filepath='//frames/shot_'
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(root,'scene.blend'))
if c.get('still'):
    s.frame_set(max(1,min(F,int(c.get('stillFrame',F//2)))))
    s.render.filepath=os.path.join(root,'preview.png')
    bpy.ops.render.render(write_still=True)
else:
    os.makedirs(os.path.join(root,'frames'),exist_ok=True)
    s.render.filepath=os.path.join(root,'frames','shot_')
    bpy.ops.render.render(animation=True)

