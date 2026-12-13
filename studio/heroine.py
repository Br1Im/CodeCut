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
lookdev=bool(c.get('lookdev',False)) or mode=='lookdev'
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
if lookdev:
    body.animation_data_clear()
    head.animation_data_clear()
    body.location=(0,0,0)
    body.rotation_euler=(0,0,0)
    head.rotation_euler=(0,0,0)
# Jaw, cheek, eye socket and brow cross-sections, tapering to a slight chin.

profile=spline([(-1.099,.02,-.663,-.632),(-1.077,.126,-.802,-.445),(-1.019,.244,-.854,-.228),(-.923,.388,-.87,-.015),(-.785,.537,-.907,.211),(-.617,.665,-.92,.516),(-.39,.76,-.913,.843),(-.193,.825,-.926,.982),(.013,.847,-.913,1.052),(.252,.863,-.953,1.088),(.45,.873,-.95,1.096),(.78,.801,-.794,.994),(1.044,.54,-.54,.797),(1.186,.275,-.198,.476),(1.224,.025,.048,.118)],12)
def prof(z):
    lo,hi=0,len(profile)-1
    while hi-lo>1:
        mi=(lo+hi)//2
        if profile[mi][0]<z:lo=mi
        else:hi=mi
    a,b=profile[lo],profile[hi]
    return tuple(lerp(x,y,clip((z-a[0])/(b[0]-a[0]))) for x,y in zip(a[1:],b[1:]))
def gaussian(x,z,cx,cz,rx,rz):
    return exp(-((x-cx)/rx)**2-((z-cz)/rz)**2)
def front(x,z):
    rx,y1,y2=prof(z)
    a=1-sqrt(max(0.,1-(x/rx)**2))
    nose=(.108*gaussian(x,z,0,-.23,.084,.257)+.123*gaussian(x,z,0,-.371,.101,.092)+.043*gaussian(abs(x),z,.094,-.417,.043,.046))
    cheeks=.036*gaussian(abs(x),z,.517,-.233,.212,.193)
    socket=.049*gaussian(abs(x),z,.362,.048,.247,.134)
    lip=.035*gaussian(x,z,0,-.67,.222,.103)
    return y1+(y2-y1)*(.359*a+.141*a*a)-nose-cheeks-lip+socket
def facepoint(u,v):
    z=-1.099+v*2.323
    rx,y1,y2=prof(z)
    a=(u-.5)*2*pi
    x=rx*sin(a)
    y=front(x,z) if cos(a)>0 else ((y1+y2)*.5-(y2-y1)*.5*cos(a))
    f=x-.046*sin(8*z)-.08*z+.238*exp(-((z-.512)/.277)**2)
    f+=.263*gaussian(x,z,.212,-.113,.16,.108)+.09*gaussian(x,z,.28,.128,.131,.078)
    h=grad([(-.86,'fff4ac'),(-.717,'ffbd66'),(-.688,'ffda93'),(-.59,'ffe0a6'),(-.293,'ffedc8'),(.16,'ffc291'),(.204,'fda57a'),(.229,'dd7261'),(.245,'bc6269'),(.397,'a35766'),(.659,'784566'),(.731,'5c3c63'),(.804,'754566'),(.843,'92607b')],f)
    h=mix(h,'ef6854',.43*gaussian(abs(x),z,.487,-.254,.202,.122)+.41*gaussian(x,z,0,-.372,.123,.064))
    h=mix(h,'a74553',.51*gaussian(abs(x),z,.38,.119,.242,.11)+.24*gaussian(abs(x),z,.433,-.131,.217,.045))
    shadow=clip((x+.005)/.057)*clip((.178-x-.19*(z+.391))/.054)*clip((z+.471)/.022)*clip((.06-z)/.105)
    h=mix(h,'ab5050',shadow*.39)
    h=mix(h,'fff9da',gaussian(x,z,-.022,-.329,.029,.08)*.71)
    h=mix(h,'ba6654',.42*gaussian(x,z,.006,-.756,.134,.037))
    if cos(a)<.41:h=mix(h,'623950',clip((.44-cos(a))*2.35))
    if z<-.97:h=mix(h,'a4514e',clip((-z-.976)*6))
    return ((x,y,z),h)
b=Batch()
b.grid(228,144,facepoint)
def brush(b,path,col,offset=.011):
    # Project both edges, not just the centreline: an actual contour at profile.
    pts=spline(path,5)
    for i,(x,z,r) in enumerate(pts):
        nxt=pts[min(i+1,len(pts)-1)];last=pts[max(i-1,0)]
        dx=nxt[0]-last[0];dz=nxt[1]-last[1]
        k=r/max(.00001,sqrt(dx*dx+dz*dz))
        for sign in (-1,1):
            X=x-sign*dz*k;Z=z+sign*dx*k
            a=b.pt((X,front(X,Z)-offset,Z),col)
        if i:b.f.append((a-3,a-2,a,a-1))
def mark(b,x,z,rx,rz,col,off=.012):
    b.oval((x,front(x,z)-off,z),(rx,.003,rz),col,16)
for side in [-1,1]:
    def cartilage(u,v):
        a=u*2*pi
        x=side*(.834+.138*v*cos(a)+.045*v*sin(a))
        z=-.204+.241*v*sin(a)
        y=-.052+.245*(side*x-.846)-.097*exp(-((v-.813)/.19)**2)-.024*sin(a)
        col=grad([(0,'a64e4a'),(.49,'a74750'),(.554,'e48661'),(.69,'b85b52'),(.811,'ffbb7a'),(.914,'f69970'),(1,'934551')],v)
        return (x,y,z),col
    b.grid(40,19,cartilage)
    b.oval((.849*side,-.013,-.203),(.119,.027,.207),'bc6558')
    b.oval((.845*side,-.061,-.377),(.072,.055,.062),'dd7f56')
    b.pen([(.833*side,-.116,-.266,.013),(.876*side,-.121,-.188,.013),(.874*side,-.136,-.134,.015),(.836*side,-.131,-.085,.002)],'f8a871')
    brow=[(.121,.209,.003),(.196,.242,.018),(.332,.287,.024),(.457,.312,.019),(.534,.307,.014),(.671,.251,.001)]
    brush(b,[(side*x,z,r) for x,z,r in brow],'29213a')
    brush(b,[(side*x,z-.018,r*.36) for x,z,r in brow[:4]],'844350')
    brush(b,[(side*x,z,r) for x,z,r in [(.156,.063,.001),(.248,.128,.005),(.394,.166,.008),(.503,.164,.004),(.578,.142,.001)]],'77354b')
    for j in range(5):
        x=side*(.398+.036*j); z=-.226+.029*j/5
        brush(b,[(x-.012,z-.029,.0027),(x+.012,z+.013,.001)],'d27767' if side<0 else '844155')
for x,z,r in [(.516,-.21,.012),(.483,-.22,.006),(-.31,-.224,.006),(-.43,-.241,.009),(-.51,-.196,.006),(.387,-.182,.006),(-.371,-.226,.006),(.594,-.174,.013)]:
    mark(b,x,z,r,r,'71363e')
brush(b,[(.043,-.232,.001),(.078,-.339,.005),(.093,-.388,.007),(.072,-.421,.005)],'a34d4b',.009)
brush(b,[(-.095,-.414,.001),(-.068,-.419,.006),(-.044,-.427,.001)],'9c4a43')
brush(b,[(.028,-.438,.002),(.065,-.427,.009),(.112,-.421,.003)],'8e4143')
mark(b,-.014,-.363,.017,.008,'fff8dc')
def lips(u,v):
    x=.411*(u-.5);k=sin(pi*u)**.81
    z0=-.663+.021*(2*u-1)**2+.006*sin(6.283*u)
    z=z0+k*((v-.5)*(.121 if v<.5 else .069+.026*exp(-((abs(x)-.048)/.031)**2)))
    h=grad([(0,'e47560'),(.34,'fa9c77'),(.429,'c7665c'),(.51,'612437'),(.588,'8d323c'),(1,'d75a4c')],v)
    return (x,front(x,z)-.009-.016*k*sin(pi*v),z),h
b.grid(48,12,lips)
brush(b,[(-.207,-.639,.004),(-.116,-.649,.009),(-.031,-.658,.006),(.049,-.661,.005),(.122,-.659,.009),(.208,-.636,.004)],'541e31',.032)
brush(b,[(-.086,-.694,.001),(-.052,-.699,.008),(.011,-.698,.001)],'fff1cb',.034)
face=b.finish('Porcelain • cheek planes, pinnae and lacquer lips',head)
def expression(x,y,z):
    k=clip((abs(x)-.034)/.155)*clip((.282-abs(x))/.06)*clip((.144-abs(z+.66))/.05)*clip((-y-.71)/.072)
    return (.085*x*k,-.004*k,.029*k)
wave(face,'Smile',expression,lambda t:-.72+1.62*clip((t-.49)/.38) if mode=='reaction' else -.64)
eyes=Batch()
for side in [-1,1]:
    center=side*.351-(.000 if lookdev else .017)
    def eyeuv(u,v):
        x=side*(.134+.478*u)
        mid=-.038+.091*u
        a=max(0,sin(pi*u))
        upper=mid+.099*a**.74+.006*sin(2*pi*u)
        lower=mid-.117*a**.851-.006*sin(2*pi*u)
        z=lerp(lower,upper,v)
        return x,front(x,z)-.012-.056*a*4*v*(1-v),z
    def gaze(u,v):
        x,y,z=eyeuv(u,v)
        px=(x-center)/.111
        pz=(z-.018)/.142
        d=sqrt(px*px+pz*pz)
        angle=atan2(pz,px)
        if d>1:
            h=grad([(0,'e5b699'),(.105,'fff9e2'),(.596,'fff9e9'),(.719,'e4c1b4'),(.85,'ceb0b6'),(1,'866076')],v)
            if side>0:h=mix(h,'b4a9be',.25)
        elif d>.873:h='131a34'
        elif d<.411:h='070f2c'
        else:
            h=grad([(-1,'ffd38b'),(-.78,'ffbd54'),(-.706,'a6efc8'),(-.49,'3bc5ba'),(-.22,'147a86'),(.063,'143a54'),(.489,'101633')],pz)
            h=mix(h,'ffe483',(.048+.044*sin(32*angle+sin(angle*13)))*clip(-pz*4))
            if .47<d<.54 and pz<-.29:h=mix(h,pearl,.47)
        if ((px+.344)/.244)**2+((pz-.221)/.172)**2<1:h=white
        if ((px-.437)/.105)**2+((pz+.337)/.081)**2<1:h=white
        if ((px+.393)/.074)**2+((pz+.51)/.041)**2<1:h=pearl
        return (x,y,z),h
    eyes.grid(104,56,gaze)
    eyes.pen([(x,y-.007,z,.004+.015*u+.012*sin(u*pi)) for u in [j/46 for j in range(47)] for x,y,z in [eyeuv(u,1)]],ink,1)
    eyes.pen([(x,y-.006,z,.0079*u+.002) for u in [j/46 for j in range(47)] for x,y,z in [eyeuv(u,0)]],'59273d',1)
    brush(eyes,[(side*.467,.095,.006),(side*.592,.072,.022),(side*.642,.076,.018),(side*.722,.134,.001)],ink,.022)
    for i in range(4):
        brush(eyes,[(side*(.501+i*.038),.092-i*.007,.012),(side*(.541+i*.045),.145-i*.009,.001)],ink,.027)
    for i in range(3):
        brush(eyes,[(side*(.49+i*.035),-.047+i*.023,.005),(side*(.523+i*.039),-.065+i*.023,.001)],'76334d',.014)
e=eyes.finish('Eyes • enamel, limbal ring, lashes, twin glints',head)
if True:
    def glance(x,y,z):
        k=clip((.23-abs(abs(x)-.365))/.086)*clip((.158-abs(z))/.066)
        return (-.035*k,-.006*k,.024*k)
    wave(e,'Follow the ray',glance,lambda t:.65-1.42*clip((t-.21)/.35) if mode=='wide' else -.75+1.47*clip((t-.092)/.111)-.88*clip((t-.63)/.2),27)
def blink_delta(x,y,z):
    z1=-.128+.13*abs(x)
    return (0,min(0.,front(x,z1)-front(x,z)),.93*(z1-z))
blink=wave(e,'Slow blink',blink_delta,lambda t:0,1)
for t,v in ([(.26,0),(.291,.99),(.354,.99),(.401,0)] if mode=='reaction' else [(.264,0),(.28,.99),(.3,.99),(.331,0)]):
    key(blink,'value',t,v)


# Graded, tapered elliptical locks: each follows a 3D spline, with a second
# strand of pigment curving over the lit surface instead of flat guide lines.
hair=Batch()
def cap(u,v):
    a=pi*(2*u-1)
    phi=v*(1.266+.179*clip((abs(a)-.4)/.59)+.41*clip((abs(a)-1)/.36)+1.2*clip((abs(a)-1.5)/.496))
    x=.979*sin(a)*sin(phi)
    y=.084-1.11*cos(a)*sin(phi)
    z=.161+1.231*cos(phi)
    base=grad([(-.992,'ffc485'),(-.907,'5e96aa'),(-.82,'285378'),(-.72,'16335b'),(.459,'101936'),(.82,'14294e'),(.98,'203f68')],x)
    return (x,y,z),mix(base,'416785',.096+.095*sin(a*22+v*1.6))
hair.grid(111,47,cap)
hair.oval((0,.48,-.41),(.842,.491,1.34),'101938',38)
def lock(path,style=0,depth=.575):
    pts=spline(path,10)
    arcs=[]
    for i,pt in enumerate(pts):
        point=Vector(pt[:3])
        tangent=(Vector(pts[min(i+1,len(pts)-1)][:3])-Vector(pts[max(0,i-1)][:3])).normalized()
        datum=Vector((.025,-1,.008)) if style!=2 else Vector((.013,-1,.19))
        axis=datum.cross(tangent).normalized()
        if arcs and axis.dot(arcs[-1][1])<0:axis=-axis
        bulge=tangent.cross(axis).normalized()
        arcs.append((point,axis,bulge,pt[3]))
    def strand(u,v):
        j=round(v*(len(pts)-1))
        p,axis,normal,r=arcs[j]
        a=(u-.5)*2*pi
        X,Y,Z=p+r*(axis*sin(a)+normal*cos(a)*depth)
        q=sin(a)
        h=grad([(-1,'071129'),(-.981,'0c1a32'),(-.883,'426c8c'),(-.738,'214361'),(-.42,'20375f'),(.162,'13284e'),(.43,'0b1838'),(.691,'20325a'),(.79,'182848'),(.867,'0d1e40'),(.999,'070f28')],q)
        if style:h=mix(h,'080e26',.215 if style==2 else .32)
        band=Z+.164*X+.080*sin(X*5.2)+.028*sin(q*9+v*4)
        luma=(.283+.173*sin(5*q+3*v)+.14*sin(24*q))
        if .657<band<.82:
            h=mix(h,'72bdc9',luma*clip((.853-band)*19)*clip((band-.638)*14))
        if abs(q+.258*sin(3*v))<.037:h=mix(h,'80bacf',.22)
        rim=clip((-q-.882)*10)*clip((-.056-X)*3.2+(Z-1.1)*2.1)
        if Z>1.125:rim=max(rim,clip((Z-1.127)*3.2)*clip((-.77-q)*6.2))
        h=mix(h,'ffcb74',rim)
        if q>.921:h=mix(h,'4987a8',.39)
        return (X,Y,Z),h
    hair.grid(38,len(pts)-1,strand)

# Tapered streamers behind the nape, fanning into a single silhouette.
for i in range(13):
    p=i/12
    x=-.879+1.751*p
    reach=U(1.7,3.8)*(.44+.6*p)
    h2=-3.27+1.73*p+U(-.45,.48)
    base=(1-x*x)**.5
    bow=.156*sin(i*1.519)
    lock([(-.229+x*.063,.154,1.369,.028),(x*.617+bow*.34,.43+base*.349,1.055+.73*bow,.174),(x+bow*.216,.482+base*.657,.511+bow,.185+bow*.42),(x+.037-bow*.283,.441+base*.756+bow*.361,-.207+.65*bow,.206),(x+.123-bow*.46,.49+base*.746+bow*.35,-.82+.45*p+bow,.215+bow*.3),(x+.46,.683+base*.57,-1.69+.87*p,.265),(x+reach*.67,.796+base*.416,h2+.26*sin(9*p),.163),(x+reach,.985+bow,h2+U(-.32,.49),.002)],2,.46)
for j in range(8):
    u=j/7
    side=-1 if j<4 else 1
    phase=(j%4)/3
    k=.787+.169*phase
    lock([(-.184,-.136+.164*(j%4),1.346,.026),(side*.481,.048+.66*phase,1.083-.102*phase,.163),(side*k,.031+.395*phase,.621,.177),(side*k*1.031,.137+.384*phase,.021,.132),(side*.88,.271+.521*phase,-.542,.174),(.38+side*.746,.79,-1.339,.124),(1.2+side*.913,1.06,-2.116-.36*sin(j),.002)],1)
for pts in [
    [(-.174,-.21,1.342,.091),(-.711,-.414,1.051,.218),(-.937,-.404,.477,.144),(-.966,-.293,-.128,.128),(-.878,-.278,-.675,.146),(-.714,-.451,-1.31,.064),(-.823,-.417,-1.886,.001)],
    [(-.215,-.397,1.302,.144),(-.623,-.781,.854,.221),(-.792,-.721,.344,.134),(-.828,-.615,-.243,.091),(-.723,-.636,-.676,.052),(-.806,-.697,-1.236,.001)],
    [(-.214,-.541,1.217,.107),(-.342,-.984,.839,.205),(-.506,-1.014,.547,.164),(-.625,-.882,.258,.081),(-.693,-.899,-.061,.001)],
    [(-.171,-.398,1.342,.066),(-.169,-.929,1.009,.143),(-.235,-1.086,.718,.173),(-.284,-1.12,.456,.087),(-.414,-1.033,.221,.001)],
    [(-.225,-.248,1.324,.08),(.377,-.421,1.231,.266),(.752,-.521,.858,.216),(.976,-.09,.523,.149),(1.075,.28,.479,.062),(1.274,.41,.534,.001)],
    [(-.199,-.475,1.302,.082),(.246,-.839,1.032,.255),(.552,-.932,.646,.182),(.868,-.636,.429,.113),(1.025,-.091,.329,.021),(1.244,.416,.31,.001)],
    [(-.192,-.52,1.308,.028),(.023,-.919,.968,.163),(.16,-1.034,.594,.188),(.331,-.998,.397,.106),(.528,-.917,.315,.026),(.641,-.804,.234,.001)],
    [(-.198,-.589,1.264,.078),(-.112,-1.021,.858,.114),(-.039,-1.098,.55,.084),(.118,-1.069,.317,.043),(.172,-1.029,.11,.001)],
    [(.287,-.446,1.212,.052),(.657,-.639,.881,.168),(.812,-.518,.501,.152),(.818,-.486,.094,.092),(.763,-.517,-.279,.074),(.748,-.473,-.581,.051),(.868,-.347,-.936,.001)],
    [(.603,-.343,.953,.074),(.833,-.352,.532,.114),(1.048,.101,.104,.118),(1.352,.362,-.189,.109),(1.757,.435,-.443,.061),(2.21,.477,-.393,.002)],
    [(.69,-.216,.628,.06),(1.044,.092,.427,.088),(1.398,.362,.12,.059),(1.969,.529,.099,.001)],
]:
    lock(pts)
for i in range(5):
    p=U(-1.13,-.054)
    hair.pen([(.946,.421,.24,.003),(1.118,.467,p+.28,.006),(1.75,.569,p,.006),(2.311,.796,p+U(-.297,.347),.005),(2.981,.854,p+U(-.586,.1),.001)],rng.choice([night,'285b77','081734']),8)
for path in [
    [(-.73,-.719,.694,.004),(-.638,-.976,.438,.011),(-.734,-.872,-.021,.007),(-.641,-.809,-.639,.001)],
    [(-.28,-1.04,.987,.007),(-.441,-1.158,.514,.006),(-.629,-.984,.229,.001)],
    [(-.203,-1.101,.822,.005),(-.274,-1.187,.422,.012),(-.329,-1.096,.125,.001)],
    [(-.113,-1.139,.794,.005),(.019,-1.179,.483,.008),(.173,-1.11,.16,.001)],
    [(.434,-.85,.878,.007),(.713,-.89,.433,.009),(.742,-.813,.052,.001)],
    [(.606,-.73,.543,.009),(.83,-.75,-.027,.007),(.976,-.42,-.83,.001)],
    [(-.191,-.151,1.343,.004),(.014,-.138,1.499,.009),(.399,-.164,1.465,.004),(.568,-.129,1.358,.001)],
    [(-.171,-.066,1.379,.003),(-.42,-.041,1.409,.007),(-.736,.158,1.186,.001)]
]:hair.pen(path,ink)
h=hair.finish('Indigo • forty sweeping locks and flyaways',head)
def blow(x,y,z):
    k=clip((.15-z)/2)**1.55
    return (.24*k,-.045*k,k*.21*sin(1.4*x))
wave(h,'Long breeze',blow,lambda t:.67*sin(12*t-1)+.26*sin(19*t))
wave(h,'Lift',lambda x,y,z:(0,.029*max(0,x-1),.16*max(0,x-1)*cos(x)),lambda t:sin(t*16-.25))

# Hammered gold pins and pendants, modeled from both sides.
a=Batch()
def tube(b,points,color,r=.01,n=9):
    pts=spline(points,4)
    for j,p in enumerate(pts):
        tangent=(Vector(pts[min(j+1,len(pts)-1)])-Vector(pts[max(0,j-1)])).normalized()
        right=tangent.cross(Vector((.321,1,.024))).normalized()
        up=right.cross(tangent)
        for i in range(n+1):
            t=2*pi*i/n
            a=b.pt(Vector(p)+r*(right*cos(t)+up*sin(t)),mix(color,pearl,.42+.38*sin(t)))
            if i*j:b.f.append((a-n-2,a-n-1,a,a-1))
for j in range(2):
    tube(a,[(.653,-1.024,.505+j*.102),(.79,-.926,.58+j*.085),(.914,-.758,.664+j*.087)],'dc9445',.012)
for i in range(7):
    t=2*pi*i/7
    a.oval((.694+.088*sin(t),-1.024+.069*sin(t),.586+.088*cos(t)),(.038,.032,.048),'ffd689',12)
a.oval((.698,-1.052,.587),(.061,.039,.065),'ffa13b')
a.oval((.684,-1.082,.606),(.023,.016,.024),'fff4c4')
a.finish('Aster • seven petals, gold hairpins',head)
for side in [-1,1]:
    pivot=link('Ear / hinge',None,head,(side*.871,-.126,-.348))
    animate(pivot,'rotation_euler',lambda t:(0,.132*sin(16*t-.6),.077*side*cos(t*6)))
    a=Batch()
    a.oval((0,0,0),(.049,.039,.049),gold)
    a.oval((-.015,-.036,.013),(.018,.012,.018),white)
    tube(a,[(.091*sin(i*pi/16),-.004,-.163+.144*cos(i*pi/16)) for i in range(33)],'dc9549',.011)
    tube(a,[(0,0,-.303),(0,0,-.376)],gold,.009)
    a.lathe([(-.539,.004,.004,0,0),(-.526,.028,.027,0,0),(-.478,.057,.046,0,0),(-.414,.031,.029,0,0),(-.36,.008,.008,0,0)],lambda a,z,r:grad([(-2,'2d5a78'),(-1.5,'ffea8b'),(-.526,'60dfd5'),(.03,'217f96'),(.694,'173458'),(1.51,'6dc6c7')],a),18)
    a.oval((-.024,-.042,-.438),(.011,.009,.023),pearl)
    a.finish('Celadon • polished drop and hoop',pivot)

# Clothing is built as contiguous, wrapped panels with common cross-sections.
# Small offset copies form the binding, inlaid thread and placket details.
def muslin(a,z,r):
    k=sin(a-.13)+.245*(1-cos(a))+.085*sin(z*2.7+a*2.9)
    k+=3.8*r+.077*sin(16*a+z*.55)
    return grad([(-1.13,'f2af61'),(-.82,'fff3be'),(-.59,'ffecc4'),(-.36,'ffe1ad'),(-.177,'eead80'),(-.127,'b7908a'),(.049,'a99eaa'),(.264,'8f929e'),(.751,'7887a1'),(1.038,'526784'),(1.15,'3a4f74'),(1.231,'30456c'),(1.479,'5c7192')],k)
neck=Batch()
neck.lathe([(-1.982,.891,.593,.082,0),(-1.731,.525,.481,.106,0),(-1.422,.394,.387,.096,0),(-1.106,.379,.372,.099,0),(-.762,.422,.406,.054,0),(-.421,.479,.434,.113,0)],lambda a,z,r:grad([(-1.4,'ffe994'),(-1.17,'ffcd88'),(-.84,'c06753'),(-.17,'8a3c4d'),(.841,'5b2f52'),(1.21,'a16c6c')],a+.16*sin(z*7.2)))
neck.finish('Porcelain • throat and collarbone',body)
bodice=spline([(-5.029,1.191,.854,.106),(-4.689,1.208,.841,.123),(-4.267,1.313,.906,.103),(-3.854,1.422,1.018,.027),(-3.538,1.501,1.066,-.01),(-3.087,1.52,1.013,.071),(-2.622,1.572,.87,.107),(-2.243,1.653,.738,.117),(-2.038,1.597,.682,.118),(-1.949,1.397,.64,.103),(-1.802,.813,.561,.103),(-1.637,.522,.458,.106)],8)
def core(z):
    for (a,*A),(b,*B) in zip(bodice,bodice[1:]):
        if z<=b:return tuple(lerp(x,y,clip((z-a)/(b-a))) for x,y in zip(A,B))
    return bodice[-1][1:]
def fabric(a,z,more=0):
    rx,ry,cy=core(z)
    pleat=.023*sin(23*a+z*.21)*clip((z+3.99)/1.21)
    # A shallow sculpted lapel panel, positioned on the *actual* bust.
    dart=.076*exp(-((abs(a)-.46)/.34)**2-((z+3.513)/.5)**2)
    return (rx+pleat+more)*sin(a),cy-(ry+pleat+dart+more)*cos(a),z
shirt=Batch()
def satin(u,v):
    a=2*pi*(u-.5);z=-5.026+v*3.389
    return fabric(a,z),muslin(a,z,.026*sin(23*a+z*.21))
shirt.grid(116,76,satin)
shirt.finish('Savannah • ivory pintucked blouse',body)
vest=Batch()
def line(a):
    t=abs(a)
    return -3.711+1.732*clip(t/1.001)**.885-.69*clip((t-1.03)/.624)+.64*clip((t-1.654)/.95)
def twill(a,z,q):
    f=sin(a+.061)+.171*cos(6*a)*sin(z*.636)+.058*cos(a*14)+.058*sin(z*7+a*2)
    shade=grad([(-1.201,'5c6681'),(-.93,'26496a'),(-.73,'2d4669'),(-.46,'1a3454'),(-.09,'263c58'),(.164,'203353'),(.373,'112243'),(.689,'0b1835'),(.877,'142844'),(1.527,'303f60')],f)
    if .45<abs(a)<.46:shade=mix(shade,'aa8455',.71)
    if q<.031:shade=mix(shade,'121c31',.5)
    return shade
def vestpanel(u,v):
    a=2*pi*(u-.5)
    z=lerp(-5.012,line(a),v)
    return fabric(a,z,.054),twill(a,z,v)
vest.grid(218,52,vestpanel)
def piping(u,v):
    a=2*pi*(u-.5)
    z=line(a)-.145*v
    return fabric(a,z,.064+.021*sin(pi*v)),grad([(0,'b79055'),(.13,'d3af66'),(.239,'142445'),(.69,'223856'),(.82,'9d7449'),(.92,'785741'),(1,'131f3a')],v)
vest.grid(219,14,piping)
for side in [-1,1]:
    def seam(u,v):
        a=side*(.583+.077*sin(v*2.6))+.013*(u-.5)
        z=-4.895+v*2.119
        return fabric(a,z,.063),mix('8c6b4c','d7b279',u)
    vest.grid(3,43,seam)
for j in range(3):
    z=-3.891-.344*j
    p=fabric(0,z,.092)
    vest.oval(p,(.078,.044,.078),'a36a39')
    vest.oval((p[0],p[1]-.018,z+.009),(.061,.036,.061),'e6b45e')
    vest.oval((p[0]-.021,p[1]-.053,z+.03),(.017,.01,.017),pearl)
vest.finish('Atelier • curved dark wool waistcoat and brass studs',body)
placket=Batch()
for side in [-1,1]:
    def collar(u,v):
        a=side*lerp(.115+.258*v,.348+.69*(1-v)+.061*v,u)
        z=lerp(-1.765-.189*u,-2.698+.073*u,v)
        bump=.108+.064*sin(pi*u)+.079*sin(pi*v)
        col=grad([(0,'c28a48'),(.025,'fff3c5'),(.162,'ffe2a9'),(.779,'fff5ca'),(.934,'f6d5aa'),(.979,'b7835d'),(1,'f8dfaf')],u)
        return fabric(a,z,bump),mix(col,'795368',(.47 if side>0 else .03)+.24*(1-v))
    placket.grid(29,31,collar)
placket.finish('Ivory • foldover collar with gilt binding',body)
belt=Batch()
belt.lathe([(-5.197,1.348,.986,.103,0),(-5.141,1.376,.993,.1,0),(-4.827,1.346,.954,.1,0),(-4.771,1.294,.945,.1,0)],lambda a,z,r:grad([(-5.197,'171729'),(-5.141,'91613c'),(-5.078,'392432'),(-4.931,'512e31'),(-4.825,'8d5836'),(-4.771,'241f30')],z),106)
tube(belt,[(-.23,-.909,-4.834),(-.23,-.918,-5.124),(.204,-.918,-5.124),(.204,-.909,-4.834),(-.23,-.909,-4.834)],'b8864e',.034)
tube(belt,[(-.227,-.919,-4.977),(.122,-.932,-4.977)],gold,.023)
belt.finish('Chestnut • belt and engraved gold frame',body)
def lower_body(body, Batch, wave, grad, mix):
    """Tailored walking skirt and sculpted leather boots; axis matches the Solstice mannequin."""
    from math import pi, sin, cos, exp, atan2, sqrt
    def saturate(x): return max(0.,min(1.,x))
    def smooth(x):x=saturate(x);return x*x*(3-2*x)
    h0,h1=-5.00,-14.53
    panels=[(0,1.231,.866),(.07,1.29,.934),(.19,1.531,1.156),
            (.35,1.78,1.31),(.56,2.01,1.47),(.78,2.253,1.52),(1,2.426,1.66)]
    def radius(u):
        for (t,a,b),(q,c,d) in zip(panels,panels[1:]):
            if u<=q:
                g=(u-t)/(q-t)
                return a+g*(c-a),b+g*(d-b)
        return panels[-1][1:]
    def geom(a,u,off=0,under=False):
        rx,ry=radius(u)
        waves=(.042+.123*u**1.3)*(cos(12*a+.44*sin(u*5))+.29*cos(24*a+u*1.6))
        drift=(.049+.155*smooth((u-.35)/.65))*cos(a-1.6+u*1.35)**3
        tucked=(.07*u*u)*sin(3*a+.9*u)
        r=waves+drift+off-(.074 if under else 0)
        x=(rx+r)*sin(a)+.21*u**2
        y=.10-(ry+r*.86)*cos(a)+.12*u**2+tucked
        z=h0+(h1-h0)*u+u**5*(.22*cos(2*a+.77)+.12*cos(12*a-.50)+.13*sin(3*a))
        if under:z-=.10*u**10
        return x,y,z
    val=[(-1.35,'0a122a'),(-.93,'142541'),(-.55,'223855'),(-.19,'24425e'),
         (.19,'374e68'),(.56,'283d59'),(.96,'12223c'),(1.37,'101b34')]
    def pigment(a,u,under=False):
        q=sin(a-.38)+(.18+.21*u)*sin(12*a+.8*u)+.08*cos(24*a-.7*u)
        col=grad(val,q)
        edge=exp(-((a+1.02)/.32)**2)*(.30+.24*u)
        fold=exp(-((a-.25)/.37)**2)*exp(-((u-.51)/.36)**2)
        col=mix(col,'4e6178',edge*.71)
        col=mix(col,'17273d',fold*.18)
        if under:col=mix(col,'0d132a',.42)
        return col
    skirt=Batch()
    skirt.grid(176,82,lambda a,u:(geom(2*pi*(a-.5),u),pigment(2*pi*(a-.5),u)))
    # Slightly shorter lining and a true rolled hem visually seal the front and rear.
    skirt.grid(176,10,lambda a,v:(geom(2*pi*(a-.5),.88+.12*v,under=True),pigment(2*pi*(a-.5),.88+.12*v,True)))
    def hem(a,v):
        x,y,z=geom(2*pi*(a-.5),1,-.078+.144*v)
        co=grad([(0,'0b1229'),(.30,'17243f'),(.64,'3b4c65'),(1,'131f38')],v)
        return (x,y,z-.058*sin(pi*v)),co
    skirt.grid(176,6,hem)
    # Piping follows the actual contoured dress so it stays readable on profile/rear.
    for u0,band,width,c0,c1 in [(.943,120,.35,'27364d','8b704b'),
                                (.978,145,.32,'6d533e','bd9a61'),(.992,143,.22,'12223a','47536a')]:
        def edge(a,b):
            ang=2*pi*(a-.5); v=min(1.,u0+(b-.5)*width/(h0-h1)*.26)
            rim=exp(-((ang+1.11)/.66)**2)
            co=mix(c0,c1,.2+.65*max(0,cos(ang-.19))+.13*rim)
            return geom(ang,v,.010+sin(pi*b)*.013),co
        skirt.grid(band,5,edge)
    # Two bespoke stitched panel seams, subtle and sympathetic to the gown, not a row of toy stripes.
    for side in (-1,1):
        a0=side*.516
        def seam(a,b):
            u=.09+.82*b
            theta=a0+side*.112*u+.025*sin(b*6.4)+(a-.5)*.009
            return geom(theta,u,.011),mix('27394e','6b6560',.32*sin(pi*b)+.16)
        skirt.grid(4,51,seam)
    def thread(path,col,width=.008):
        for k in range(len(path)-1):
            u,a=path[k];v,b=path[k+1]
            d=width*(.63+.37*sin(pi*k/max(1,len(path)-2))) / max(1.38,radius(u)[0])
            dv=width/(h0-h1)
            skirt.face([geom(a-d,u-dv,.023),geom(a+d,u+dv,.023),
                        geom(b+d,v+dv,.023),geom(b-d,v-dv,.023)],col)
    # A quiet herbarium motif embroidered across the left skirt panel.
    for j in range(3):
        basea=-.87+j*.127
        u0=.895-.017*j
        topu=.691+.036*j
        line=[(u0+(topu-u0)*t/22,basea+(.07-.021*j)*(t/22)**1.39) for t in range(23)]
        thread(line,'9c8053',.014)
        for k in range(1,7):
            ul,al=line[k*3]
            sa=(-1 if k%2==0 else 1)
            ll=.043*(1-.09*k)
            stem=[(ul-.019*m/7,al+sa*ll*sin(pi*.54*m/7)) for m in range(8)]
            thread(stem,'b79863' if k%2 else '806e58',.011)
            u,a=stem[-1];delta=sa*.018
            skirt.face([geom(a,u,.025),geom(a+delta,u-.010,.024),
                        geom(a+delta*.73,u-.021,.026),geom(a+delta*.15,u-.010,.024)],
                        'bea16e' if (j+k)%3 else '74777a')
    o=skirt.finish('Atelier • indigo skirt / hand-painted seams and gilt wheat embroidery',body)
    def sway(x,y,z):
        b=smooth((-z-5.01)/(h0-h1))
        a=atan2(x,.10-y)
        return (.115*b*b*(.64+.36*sin(a*2.35)), .075*b*b*cos(a*3.1), .072*b*b*sin(a*6))
    wave(o,'Silk hem • breeze east',sway,lambda t:.49*sin(2*pi*t*1.22-.48)+.18*sin(2*pi*.61*t),16)
    wave(o,'Silk hem • delayed fold',lambda x,y,z:tuple(.61*m for m in sway(-x,y,z)),lambda t:.33*cos(2*pi*t*1.13),16)
    # Independent fitted leather boots, shaft transitions into a modelled vamp and heel.
    leather=[(-1.4,'080b19'),(-.85,'182641'),(-.25,'283a52'),(.16,'455064'),(.51,'273447'),(.97,'151e32'),(1.4,'0a0e20')]
    for side in (-1,1):
        shoe=Batch(); sx=.557*side; sy=.13+(side*.102)
        def shade(a,z,r):
            co=grad(leather,sin(a-.46)+r*2)
            return mix(co,'57535a',.19*exp(-((z+14.28)/.44)**2))
        rows=[(-15.345,.366,.369,sy,sx),(-15.02,.332,.338,sy,sx),
              (-14.67,.323,.334,sy+.004,sx),(-14.21,.362,.364,sy+.029,sx),
              (-13.65,.386,.421,sy+.029,sx),(-12.98,.439,.445,sy+.053,sx),
              (-12.51,.448,.462,sy+.061,sx),(-12.45,.429,.435,sy+.061,sx)]
        shoe.lathe(rows,shade,56,.015)
        # Foot sewn to shaft by matching upper instep; simplified pointed toe with a real heel.
        lengths=[(.514,.001,.456,.082),(.491,.126,.461,.113),(.34,.327,.486,.282),
                 (.10,.365,.494,.389),(-.20,.368,.489,.381),
                 (-.58,.377,.398,.303),(-.91,.318,.366,.206),(-1.17,.213,.408,.146),(-1.24,.027,.441,.067),(-1.245,.001,.441,.039)]
        def foot(a,b):
            q=b*(len(lengths)-1);i=min(len(lengths)-2,int(q));k=q-i
            y,w,bot,bow=[x+(v-x)*k for x,v in zip(lengths[i],lengths[i+1])]
            th=2*pi*(a-.5)
            x=sx+w*sin(th)+side*(.014+.077*b)
            z=-15.98+bot+bow*max(0,cos(th))**.81+.036*min(0,cos(th))
            co=mix(shade(th,z,0),'65545a',.09*sin(pi*b)**2)
            return (x,sy+y,z),co
        shoe.grid(57,48,foot)
        def welt(a,b):
            q=b*(len(lengths)-1);i=min(len(lengths)-2,int(q));t=q-i
            y,w,z,l=[x+(g-x)*t for x,g in zip(lengths[i],lengths[i+1])]
            floor=z-.061
            x=sx+(w+.024*min(1,w/.08))*sin(2*pi*a)+side*(.014+.077*b)
            k=cos(2*pi*a)
            col=grad([(-.94,'0a0c1a'),(-.242,'151321'),(.185,'3b2530'),(.435,'916445'),(.539,'523940'),(1,'302933')],k)
            return (x,sy+y,-15.98+floor+.059*k),col
        shoe.grid(56,45,welt)

        # A continuous heel reaches the lower seam of the vamp.
        shoe.lathe([(-15.741,.247,.233,sy+.194,sx),(-15.722,.269,.251,sy+.194,sx),
                    (-15.62,.276,.261,sy+.194,sx),(-15.497,.297,.291,sy+.195,sx)],
                   lambda a,z,r:mix('080c1a','342331',.51+.45*sin(a)),48)
        shoe.oval((sx,sy+.194,-15.722),(.253,.228,.022),'080b15',26)
        for i in range(2):
            z=-13.92+i*.47
            shoe.lathe([(z-.056,.395 if i==0 else .355,.41 if i==0 else .39,sy+.025,sx),
                        (z+.043,.398 if i==0 else .358,.412 if i==0 else .395,sy+.025,sx)],
                       lambda a,z,r:mix('161524','505267',.52+.42*sin(a)),52)
        shoe.pen([(sx+.19*side,sy-.34,-13.82,.017),(sx+.186*side,sy-.38,-13.67,.026),(sx+.29*side,sy-.363,-13.67,.025),(sx+.29*side,sy-.33,-13.82,.018),(sx+.19*side,sy-.34,-13.82,.017)],'b29366',4)
        shoe.finish('Atelier • '+('left' if side<0 else 'right')+' riding boot / welt, vamp and gilt buckle',body)
    return o

lower_body(body,Batch,wave,grad,mix)

# Silk scarf, fully wrapped knot and ribbons. Gold medallion is seated
# in the knot, not projected onto the front of the blouse.
r=Batch()
rust='d44027' if palette=='amber' else '95254d' if palette=='ice' else '20736d'
def silk(a,z,dr):
    f=sin(a-.25)+.243*cos(z*29.6+2.9*a)+dr*2.61
    return grad([(-1.47,'ffbc68'),(-1.12,'fd7c2d'),(-.84,'ee4927'),(-.513,rust),(-.202,'af2330'),(.045,'8b2033'),(.561,'6b1836'),(.803,'481334'),(1.023,'9d2538')],f)
def scarf(u,v):
    a=2*pi*(u-.5)
    z=-1.873+.487*v-.117*cos(a+.241)+.092*sin(a-.114)+.029*cos(4*a+v*1.1)
    w=.047*sin(v*13-.31+1.4*sin(2*a))+.028*sin(3*a+v*15.3)
    radius=.644+.081*sin(v*pi)-.154*v+.089*v*v+w
    return (radius*sin(a),.046-radius*cos(a),z),silk(a,z,w)
r.grid(121,42,scarf)
for j in range(2):
    def ribbon(u,v):
        x=.214+u*(4.152-j*.589)
        z=-1.811-.586*j*u+.328*sin(8*u-j*.9)*u+.29*u+(v-.5)*(.476-.106*j+.09*sin(u*9+j))
        return (x+.153*v,.508+.164*sin(6*u)+.117*cos(pi*v),z),grad([(0,'651935'),(.085,gold),(.132,rust),(.41,'b82631'),(.78,'f4482d'),(.972,'ffae48')],v+.074*sin(u*7))
    r.grid(64,20,ribbon)
for side in [-1,1]:
    def fall(u,v):
        z=-1.827-v*(.981 if side<0 else 1.126)-.109*v*v*u
        a=-.091+side*.226*v+.071*sin(v*4.92)+(u-.5)*(.343-.18*v)
        return fabric(a,z,.086+.073*sin(u*pi)+.091*(1-v)),grad([(0,'761f2a'),(.049,'ffd278'),(.106,'d63625'),(.414,rust),(.675,'b4272d'),(1,'761531')],u)
    r.grid(17,29,fall)
r.oval((-.109,-.684,-1.926),(.253,.225,.224),'b72f25')
r.oval((-.123,-.859,-1.926),(.179,.067,.185),'c88948')
r.oval((-.123,-.899,-1.926),(.139,.052,.149),'743344')
r.oval((-.123,-.931,-1.926),(.107,.048,.118),'186673')
r.oval((-.151,-.971,-1.881),(.038,.024,.036),'b9e8d0')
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
for side in [-1,1]:
    sweep=link('07 • Reach / shoulder',None,body,(side*1.602,.14,-2.341))
    reaching=side<0 and mode in ('wide','touch') and not lookdev
    span=1.0 if reaching else 1.643
    grip=link('08 • Rolling wrist',None,sweep,(0,0,-3.067*span))
    angles=[(0,8,-12),(.42,21,-4),(.78,32,1),(1,42,6)] if mode=='wide' else [(0,42,6),(.27,49,11),(.63,61,1),(1,69,-12)]
    if not reaching:
        angles=[(0,-side*10,side*3),(1,-side*11,side*3)]
    for t,arm,hand in angles:
        key(sweep,'rotation_euler',t,(radians(-17 if reaching else -3),radians(arm),radians(-13 if reaching else -4*side)))
        key(grip,'rotation_euler',t,(radians(6),radians(hand),radians(-5+13*t if reaching else side*44)))
    sleeve=Batch()
    sleeve.lathe([(-3.121,.265,.279,0,0),(-2.87,.286,.274,.007,0),(-2.79,.357,.367,0,0),(-2.57,.498,.436,.017,0),(-1.84,.439,.432,.085,0),(-1.32,.462,.442,.152,0),(-.57,.586,.531,.088,0),(-.221,.536,.573,.072,0),(.17,.448,.45,.048,0),(.38,.224,.258,.019,0),(.408,.033,.031,0,0)],muslin,66,.039)
    sleeve.lathe([(-3.163,.298,.314,0,0),(-3.122,.317,.321,0,0),(-2.91,.336,.333,0,0),(-2.839,.365,.36,0,0)],muslin,48)
    sleeve.lathe([(-2.934,.35,.357,0,0),(-2.898,.36,.359,0,0)],lambda a,z,r:night,42)
    sleeve.oval((.06,-.324,-3.023),(.068,.035,.068),gold)
    sleeve.oval((.037,-.36,-3.031),(.027,.011,.036),white)
    if not reaching:
        def remap(p):
            x,y,z=p
            z1=z-(span-1)*3.067*clip((-z-.58)/2.21)
            return x+side*.158*sin(pi*clip(-z/3.067)),y+.146*sin(pi*clip(-z/3.067)),z1
        sleeve.v=[remap(p) for p in sleeve.v]
    sleeve.finish('Pleated silk / brass clasp',sweep)
    palm=Batch()
    def peach(a,z,r):
        return grad([(-1.5,'fffac0'),(-1.12,'ffce79'),(-.61,'fff0bf'),(-.08,'ffdb9c'),(.17,'ffa17e'),(.39,'d76858'),(.92,'983e55'),(1.33,'663653')],sin(a-.13)+.123*sin(z*18))
    palm.lathe([(-.918,.25,.083,.013,.024),(-.831,.328,.127,0,.005),(-.605,.35,.156,0,0),(-.342,.282,.187,0,0),(-.067,.226,.183,.015,0),(.173,.218,.221,.016,0)],peach,48)
    for i,(cx,L,side) in enumerate([(-.242,.654,-.169),(-.088,.846,-.061),(.084,.93,.051),(.242,.811,.181)]):
        R=.071 if i==0 else .084
        palm.lathe([(-.76-L,.005,.006,.153,cx+side),(-.732-L,.043,.039,.127,cx+side),(-.684-L,.059,.055,.089,cx+side*.995),(-.76-L*.681,.067,.067,.017,cx+side*.813),(-.76-L*.442,R*.97,R,-.033,cx+side*.559),(-.815,R*1.03,R*1.24,-.042,cx),(-.646,R*.87,R,.003,cx*.911)],peach,18)
        palm.oval((cx+side*.96,.011,-.642-L),(.044,.018,.078),'f7a68b',14)
    palm.lathe([(-1.051,.012,.014,.261,.459),(-1.022,.052,.059,.24,.461),(-.887,.08,.08,.138,.471),(-.706,.097,.095,.081,.423),(-.565,.117,.119,.03,.337),(-.369,.093,.122,.018,.211),(-.312,.047,.046,.023,.174)],peach,24)
    hand=palm.finish('Resting fingers',grip)
    if side==1:hand.scale.x=-1
if mode in ('wide','touch'):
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
# Annotate the hierarchy after construction so that even split rigs,
# detached parts and future accessories stay editable in their own collection.
actors=bpy.data.collections.new('HEROINE')
s.collection.children.link(actors)
for obj in list(s.objects):
    top=obj
    while top.parent: top=top.parent
    if top==body:
        obj['midas_character']=True
        for prev in list(obj.users_collection):prev.objects.unlink(obj)
        actors.objects.link(obj)
    elif lookdev and obj!=cam:
        bpy.data.objects.remove(obj,do_unlink=True)
if lookdev:
    cam.animation_data_clear()
    cam.data.type='ORTHO'
    cam.data.ortho_scale=float(c.get('viewHeight',5.05))
    az=radians(float(c.get('viewAngle',0)))
    target=Vector((0,0,float(c.get('viewCenter',-.59))))
    cam.location=target+Vector((21*sin(az),-21*cos(az),.4))
    cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
    s.world.color=(.60,.55,.49)
    s.render.film_transparent=bool(c.get('transparent',False))
    for obj in actors.objects:
        obj.animation_data_clear()
        if obj.data and getattr(obj.data,'shape_keys',None):
            obj.data.shape_keys.animation_data_clear()
            for block in obj.data.shape_keys.key_blocks:block.value=0.
    bpy.data.orphans_purge(do_recursive=True)
s.frame_set(1)
s.render.filepath='//frames/shot_'
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(root,'scene.blend'))
if c.get('saveOnly'): pass
elif c.get('still'):
    s.frame_set(max(1,min(F,int(c.get('stillFrame',F//2)))))
    s.render.filepath=os.path.join(root,'preview.png')
    bpy.ops.render.render(write_still=True)
else:
    os.makedirs(os.path.join(root,'frames'),exist_ok=True)
    s.render.filepath=os.path.join(root,'frames','shot_')
    bpy.ops.render.render(animation=True)

