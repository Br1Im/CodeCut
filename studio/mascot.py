"""MIDAS · Vesper — original geometry and printable-free, fictional prop art.
No external assets, no scripts in the delivered file. Coordinates in metres.
"""
import bpy
import math
from math import sin, cos, tan, atan2, exp, pi, sqrt, radians
from mathutils import Vector, Matrix
import numpy as np

def color(h):
    if isinstance(h,str):
        return tuple(((int(h[k:k+2],16)/255+.055)/1.055)**2.4 for k in (0,2,4))+(1.,)
    return tuple(h)+(1.,)*(4-len(h))

def sock(bs,n,v):
    if n in bs.inputs:bs.inputs[n].default_value=v

def matter(name,h,r=.45,m=0.,coat=0.,sheen=0.,noise=0.,height=.00012,sss=0.):
    mat=bpy.data.materials.new(name)
    mat.diffuse_color=color(h)
    mat.use_nodes=True
    nd=mat.node_tree.nodes
    wire=mat.node_tree.links.new
    bs=next(n for n in nd if n.type=='BSDF_PRINCIPLED')
    sock(bs,'Base Color',color(h));sock(bs,'Roughness',r)
    sock(bs,'Metallic',m);sock(bs,'Coat Weight',coat)
    sock(bs,'Coat Roughness',min(.23,r))
    sock(bs,'Sheen Weight',sheen*.44)
    if sheen:sock(bs,'Specular IOR Level',.229)
    sock(bs,'Sheen Roughness',.56)
    sock(bs,'Sheen Tint',color('b7bcc7'))
    sock(bs,'Subsurface Weight',sss);sock(bs,'Subsurface Scale',.0053)
    if noise:
        coord=nd.new('ShaderNodeTexCoord');coord.location=(-920,-130)
        n=nd.new('ShaderNodeTexNoise');n.location=(-710,-100)
        n.inputs['Scale'].default_value=noise;n.inputs['Detail'].default_value=2.
        if 'Roughness' in n.inputs:n.inputs['Roughness'].default_value=.59
        wire(coord.outputs['Object'],n.inputs['Vector'])
        b=nd.new('ShaderNodeBump');b.location=(-250,-150);b.inputs['Strength'].default_value=.32 if not sss else .17;b.inputs['Distance'].default_value=height
        wire(n.outputs['Fac'],b.inputs['Height']);wire(b.outputs['Normal'],bs.inputs['Normal'])
        if sheen:
            a=nd.new('ShaderNodeValToRGB');a.location=(-350,220)
            a.color_ramp.elements[0].color=tuple(x*.61 for x in color(h)[:3])+(1.,)
            a.color_ramp.elements[1].color=tuple(x*1.6 for x in color(h)[:3])+(1.,)
            wire(n.outputs['Fac'],a.inputs[0]);wire(a.outputs[0],bs.inputs['Base Color'])
    return mat

def make_banknote():
    """UV x runs along the long edge. Completely fictional engraved Midas scrip."""
    name='MIDAS • Gazette | numbered film prop'
    if bpy.data.materials.get(name):return bpy.data.materials[name]
    W,H=1280,552
    px=np.empty((H,W,4),dtype='float32')
    y,x=np.mgrid[0:H,0:W].astype('float32');rng=np.random.default_rng(8149)
    ink='173f3b'; moss='315b47'; olive='6b8060'; gold='9c6a22';ivory='ebead2'; mist='b8c5a5'
    px[:]=color(ivory)
    def paint(mask,c,alpha=1.):
        if alpha==1:px[mask]=color(c)
        else:px[mask]=px[mask]*(1-alpha)+np.array(color(c))*alpha
    def box(a,b,c,d,co):
        px[max(0,int(b)):min(H,int(d)),max(0,int(a)):min(W,int(c))]=color(co)
    def line(a,b,c,d,w,col):
        n=1+int(max(abs(c-a),abs(d-b))*1.65)
        u=np.linspace(a,c,n);v=np.linspace(b,d,n)
        for k in range(-int(w),1+int(w)):
            for j in range(-int(w),1+int(w)):
                if j*j+k*k <= w*w:
                    px[(v+k).astype('int32').clip(0,H-1),(u+j).astype('int32').clip(0,W-1)]=color(col)
    def path(seq,w,col):
        for (a,b),(c,d) in zip(seq,seq[1:]):line(a,b,c,d,w,col)
    def poly(pts,c):
        lo=max(0,min(i for i,j in pts));hi=min(W,max(i for i,j in pts)+1)
        bot=max(0,min(j for i,j in pts));top=min(H,max(j for i,j in pts)+1)
        xx=x[bot:top,lo:hi];yy=y[bot:top,lo:hi];buf=np.zeros_like(xx,bool)
        for (a,b),(e,f) in zip(pts,pts[1:]+pts[:1]):
            if b!=f:buf^=((b>yy)!=(f>yy))&(xx<(e-a)*(yy-b)/(f-b)+a)
        px[bot:top,lo:hi][buf]=color(c)
    alphabet={
    'M':'00630366/0600/6066','I':'0060/3036/0666','D':'00064665516000','A':'063066/1454','S':'600011122454655606',
    'P':'06005061625303','R':'06005061625303/3366','O':'105061655616050110','G':'501001051656636333','L':'000666',
    'F':'060060/0353','T':'0060/3036','U':'000516566560','E':'60000666/0353','V':'003660','N':'06006660',
    'X':'0066/0660','1':'123036/1656','0':'105061655616050110','2':'0110506162540666','4':'5056/50400464',
    '5':'600003536465561606','7':'006026','8':'105061625313010110/135364655616050413','9':'6303130101105061655606','C':'6050100105165665',
    'B':'060050616252036364655606','W':'00162633465660','K':'0006/600366','Y':'003360/3336'}
    def typ(st,a,b,size,co,w=1):
        for i,k in enumerate(st):
            for chain in alphabet.get(k,'').split('/'):
                q=[(a+(i*8+int(chain[j]))*size,b-int(chain[j+1])*size) for j in range(0,len(chain),2)]
                path(q,w,co)
    # Continuous engraved line fields; broken mint and indigo interference mesh.
    paint((y>19)&(y<H-20)&(x>16)&(x<W-16),'ced7b7')
    paint((np.sin(x*.078+np.sin(.042*y)*3.2)> .49)&(np.sin(y*.59+.014*x)>-.23),olive,.32)
    paint((np.cos(y*.114+np.sin(x*.037)*3)> .53)&(np.sin(x*.72-.02*y)>-.33),moss,.18)
    edge=np.minimum(np.minimum(x,W-1-x),np.minimum(y,H-1-y))
    paint((edge>12)&(edge<36),ink)
    paint((edge>20)&(edge<28)&(np.sin(.25*(x+y))>.02),mist)
    paint((edge>39)&(edge<43),moss)
    paint((edge>48)&(edge<50),olive)
    q=((x-576)/196)**2+((y-274)/210)**2
    paint(q<1.08,ink);paint((q<1.03)&(q>.96),ivory);paint((q<.924),moss)
    paint((q<.911)&(np.sin(y*.88+.004*x)>0),olive)
    paint((q<.842)&(np.sin(x*.62+np.cos(.045*y)*2.5)>.84),mist)
    def medal(x0,y0,r,spikes):
        X=x-x0;Y=y-y0;A=np.arctan2(Y,X);R=np.sqrt(X*X+Y*Y)/r
        paint(R<1.02,ink)
        paint((R<.98)&(R>.56)&(np.sin((R+.117*np.cos(spikes*A))*66)>-.12),mist)
        paint((R<.9)&(R>.5)&(np.sin((R-.121*np.cos(spikes*A))*54)>0),ivory)
        paint(R<.6,moss);paint((R>.54)&(R<.57),ivory)
    for i in [125,W-125]:
        for j in [115,H-115]:
            medal(i,j,74,13);typ('100',i-32,j+9,3,ivory,2)
    medal(288,272,81,17);typ('M',263,296,8,ivory,3)
    medal(1033,259,76,15);typ('M',1011,281,7,ivory,3)
    # Hand drawn relief of king Midas in profile. Not a real note or portrait.
    hull=[(411,144),(450,164),(497,181),(506,209),(483,273),(482,325),(503,361),(525,405),(543,419),(561,417),(574,435),(594,434),(619,415),(644,400),(658,364),(647,340),(654,322),(656,307),(678,278),(675,270),(656,265),(655,244),(648,238),(648,221),(639,202),(615,197),(593,199),(588,181),(659,153),(706,122),(653,102),(595,87),(549,87),(502,98),(458,109)]
    poly(hull,ink)
    skin=[(513,295),(538,333),(560,341),(583,372),(610,382),(630,368),(647,350),(640,336),(651,313),(669,281),(652,277),(645,262),(636,260),(644,246),(635,231),(612,210),(574,197),(571,173),(543,162),(519,182),(537,241),(510,271)]
    poly(skin,mist)
    poly([(553,334),(617,355),(634,339),(617,308),(601,295),(574,305),(557,277),(558,263),(593,252),(612,258),(582,237),(553,213),(538,197),(541,237),(518,285)],olive)
    poly([(626,257),(640,256),(651,250),(644,232),(637,217),(611,196),(586,190),(568,173),(549,170),(553,212),(578,227),(614,237)],moss)
    poly([(493,196),(526,188),(557,141),(587,194),(649,166),(592,115),(468,157)],olive)
    for pts in [[(604,326),(627,326),(639,321)],[(606,315),(622,312),(631,319)],[(640,313),(636,300),(647,283)],[(636,272),(653,277)],[(619,253),(641,255)],[(618,247),(641,244)],[(646,232),(627,230)],[(545,338),(569,357),(591,358),(608,380)],[(529,293),(536,310),(544,302),(541,276),(552,272)],[(604,276),(610,266),(609,246)]]:
        path(pts,3,ink)
    for k in range(26):
        cx=504+24*(k%5)+29*sin(k*.6);cy=310+16*(k//5)+10*cos(k*1.7)
        path([(cx+cos(t*.35+k)*12,cy+sin(t*.35+k)*8) for t in range(14)],1.2,mist)
    for k in range(12):
        path([(565+5*k,190),(554+6*k,219),(565+6*k,234)],1.3,ink)
    paint((q<.87)&(np.sin(y*1.11+.015*x)> .66),ink,.51)
    poly([(488,366),(469,434),(524,402),(562,462),(589,407),(642,454),(637,392),(570,376)],gold)
    path([(486,376),(471,432),(524,402),(562,462),(589,407),(642,454),(637,392),(493,369)],3,ivory)
    # Enlarged denominations, invented inscription, visible film-prop labeling.
    box(224,425,377,492,ivory);typ('MIDAS',233,479,3.55,ink,2)
    typ('PROP',233,448,3.45,moss,2)
    box(799,410,1060,488,ivory);typ('MIDAS',819,470,5.55,ink,3)
    box(794,143,921,395,ivory);typ('100',798,290,5.2,moss,3)
    typ('100',812,177,6,moss,3)
    box(211,67,404,103,ivory);typ('M 052481',221,94,2.77,moss,1.8)
    box(827,57,1108,137,ivory);typ('100',844,128,11.2,gold,6)
    box(767,37,786,516,'354f76')
    for j in range(48,511,28):box(771,j,781,j+12,'819fb8')
    px[:,:,:3]*=1.+rng.normal(0,.026,(H,W,1)).astype('float32')
    im=bpy.data.images.new('MIDAS • engraved paper | original prop',W,H,alpha=False)
    im.colorspace_settings.name='sRGB'
    im.pixels.foreach_set(np.clip(px,0,1).ravel());im.update();im.pack()
    m=matter(name,'d2c8a9',.61,noise=1400,height=.000075)
    n=m.node_tree.nodes;s=next(q for q in n if q.type=='BSDF_PRINCIPLED')
    tex=n.new('ShaderNodeTexImage');tex.image=im;tex.location=(-540,312)
    m.node_tree.links.new(tex.outputs['Color'],s.inputs['Base Color'])
    return m


def ss(t):t=max(0,min(1,t));return t*t*(3-2*t)
def ga(t):return exp(-t*t)
def prof(cp,t,closed=False):
    L=len(cp); p=t*(L if closed else L-1)
    j=int(p);v=p-j
    def get(i):return cp[i%L if closed else min(L-1,max(0,i))]
    return tuple(b+.5*v*(c-a+v*(2*a-5*b+4*c-d+v*(3*(b-c)+d-a))) for a,b,c,d in zip(*(get(j+i) for i in (-1,0,1,2))))
def sp(x,n):return (abs(x)**n)*(1 if x>=0 else -1)
def mix(a,b,u):return a+(b-a)*u

class Builder:
    def __init__(self):
        c=self.c=bpy.data.collections.new('MASCOT');bpy.context.scene.collection.children.link(c)
        self.matsets={}
        self.frame=Matrix.Identity(4)
    def mesh(self,name,verts,faces,m,uvs=None,rev=False,smooth=True):
        data=bpy.data.meshes.new(name)
        data.from_pydata(verts,[],[f[::-1] for f in faces] if rev else faces)
        data.update()
        if uvs:
            uv=data.uv_layers.new(name='Scrip')
            uv.data.foreach_set('uv',np.asarray([uvs[l.vertex_index] for l in data.loops],np.float32).ravel())
        if smooth:data.polygons.foreach_set('use_smooth',np.ones(len(data.polygons),dtype=bool))
        ob=bpy.data.objects.new(name,data);self.c.objects.link(ob)
        ob.matrix_world=self.frame.copy()
        data.materials.append(m)
        return ob
    def grid(self,name,m,nx,ny,fn,wrap=True,cycle=False,rev=False,uv=False,cap=False):
        V=[];F=[];U=[]
        h=ny if cycle else ny+1
        w=nx if wrap else nx+1
        for j in range(h):
            for i in range(w):
                q=fn(i/nx,j/ny)
                if uv:V.append(q[0]);U.append(q[1])
                else:V.append(q)
                if i<nx and j<ny:
                    a=i;b=(i+1)%w;c=j*w;d=((j+1)%h)*w
                    F.append((c+a,c+b,d+b,d+a))
        if cap:
            F+=[tuple(range(w-1,-1,-1)),tuple(range((h-1)*w,h*w))]
        return self.mesh(name,V,F,m,U,rev)
    def tube(self,name,m,path,r=.001,n=8,loop=False):
        # Rotation-minimizing-ish frame with minimal axial twist.
        P=[Vector(p[:3]) for p in path];A=[];B=[];N=len(P)
        for j,p in enumerate(P):
            t=(P[(j+1)%N if loop else min(j+1,N-1)]-P[(j-1)%N if loop else max(j-1,0)]).normalized()
            if isinstance(r,(tuple,list)):up=Vector(r[:3]);rad=r[3]
            else:up=Vector((0,1,0));rad=r
            if len(path[j])>3:rad=path[j][3]
            if abs(t.dot(up))>.97:up=Vector((0,0,1))
            x=t.cross(up).normalized()
            y=t.cross(x).normalized()
            A.append(x*rad);B.append(y*rad)
        def f(u,v):
            i=round(v*(N if loop else N-1))%N;a=u*2*pi
            return P[i]+A[i]*cos(a)+B[i]*sin(a)
        return self.grid(name,m,n,N if loop else N-1,f,True,loop,cap=not loop)
    def dot(self,name,m,c,r,q=24):
        def fn(u,v):
            a=u*2*pi;b=pi*(v-.5)
            return c[0]+r[0]*sin(a)*cos(b),c[1]-r[1]*cos(a)*cos(b),c[2]+r[2]*sin(b)
        return self.grid(name,m,q,max(12,q//2),fn)
    def hoop(self,name,m,rows,n=80,h=44,detail=None,cap=True):
        def fn(u,v):
            z,rx,ry,cx,cy=prof(rows,v)
            a=u*2*pi
            if detail:
                d=detail(a,v,z)
                rx+=d;ry+=d
            return cx+rx*sin(a),cy-ry*cos(a),z
        return self.grid(name,m,n,h,fn,cap=cap)
    def patch(self,ob,thickness=.0008):
        s=ob.modifiers.new('Turned edge','SOLIDIFY');s.thickness=thickness;s.offset=-1.
    def ring(self,name,m,c,r,b,axis='Y'):
        a,b0=(Vector((1,0,0)),Vector((0,0,1))) if axis=='Y' else (Vector((1,0,0)),Vector((0,1,0)))
        self.tube(name,m,[Vector(c)+r*cos(2*pi*i/40)*a+r*sin(2*pi*i/40)*b0 for i in range(40)],b,9,True)
    def materials(self):
        self.dark=matter('Basalt • 460 gsm brushed cotton','181a21',.71,sheen=.19,noise=1620,height=.00032)
        self.heavy=matter('Graphite • garment dyed sateen','1d2027',.73,sheen=.20,noise=1300,height=.00031)
        self.rib=matter('Anthracite • 2×2 rib cotton','171920',.77,sheen=.14,noise=1770,height=.00024)
        self.seam=matter('Charcoal • topstitch','34363c',.66,sheen=.11)
        self.black=matter('Carbon • hood lining','08090d',.87,sheen=.045,noise=880,height=.00027)
        self.skin=matter('Dawn • warm skin','c1876b',.51,noise=1420,height=.000087,sss=.115)
        self.lips=matter('Dawn • rosewood lips','af6c5a',.42,noise=1280,height=.000065,sss=.095)
        self.nails=matter('Dawn • satin nail','d89b85',.39,coat=.11,sss=.036)
        self.mouth=matter('Dawn • occlusion','421e1b',.72)
        self.gold=matter('Champagne • PVD','d7ab62',.23,.91,.2,noise=1790,height=.000023)
        self.brass=matter('Antique gold • stamped','ad8546',.36,.74,.1)
        self.frameBlack=matter('Onyx • hand polished acetate','100f13',.206,.17,.4)
        self.note=make_banknote()
        self.lens=matter('Smoke • coated optical glass','bed7eb',.095,1.)
        n=self.lens.node_tree.nodes;wire=self.lens.node_tree.links.new
        out=next(q for q in n if q.type=='OUTPUT_MATERIAL')
        bs=next(q for q in n if q.type=='BSDF_PRINCIPLED')
        tr=n.new('ShaderNodeBsdfTransparent');tr.inputs[0].default_value=(.85,.918,.9,1.)
        mx=n.new('ShaderNodeMixShader');mx.inputs[0].default_value=.08
        wire(tr.outputs[0],mx.inputs[1]);wire(bs.outputs[0],mx.inputs[2]);wire(mx.outputs[0],out.inputs[0])
        if hasattr(self.lens,'surface_render_method'):self.lens.surface_render_method='DITHERED'
    def face(self):
        rows=[(1.532,.010,.025,0,-.055),(1.538,.036,.055,0,-.03),(1.555,.056,.074,0,-.021),(1.581,.071,.089,0,-.008),(1.615,.078,.099,0,-.002),(1.653,.082,.107,0,.002),(1.69,.084,.108,0,.006),(1.739,.076,.094,0,.009),(1.761,.046,.065,0,.007),(1.77,.004,.015,0,.008)]
        # Cheekbone, jaw, muzzle and nose are sculpted on one continuous surface.
        def front(x,z):
            b=.013*ga((z-1.583)/.027)*ga(x/.039)+.0148*ga((z-1.552)/.018)*ga(x/.030)
            b+=.0031*ga((abs(x)-.027)/.022)*ga((z-1.615)/.023)
            b+=.0105*ga(x/.010)*ga((z-1.638)/.036)
            b+=.018*ga(x/.0125)*ga((z-1.61)/.010)+.0075*ga((abs(x)-.011)/.006)*ga((z-1.606)/.006)
            b+=.0014*ga((abs(x)-.0037)/.0025)*ga((z-1.598)/.0065)
            return b
        def fn(u,v):
            z,rx,ry,_,cy=prof(rows,v);a=2*pi*u;x=rx*sin(a)
            y=cy-ry*sp(cos(a),.795)-front(x,z)*ss((cos(a)-.25)*2)
            return x,y,z
        self.grid('01 · Face / integrated nose and philtrum',self.skin,160,119,fn,cap=True)
        def sample(x,z):
            lo,hi=0.,1.
            for _ in range(15):
                t=(lo+hi)*.5
                if prof(rows,t)[0]<z:lo=t
                else:hi=t
            _,rx,ry,_,cy=prof(rows,t)
            return cy-ry*max(0.,1-(x/rx)**2)**.3975-front(x,z)
        for s in [-1,1]:
            x=.0083*s;z=1.6054
            self.dot('01 · Nostril',self.mouth,(x,sample(x,z)+.0001,z),(.0023,.0012,.0013),16)
        def gap(t):return 1.5843+.00024*(t*t)-.00053*ga(t/.25)
        for s in [-1,1]:
            def lip(u,v):
                t=u*2-1;x=.021*t
                d=(1-t*t)*(.0048+.0016*ga((abs(t)-.27)/.17)-.0009*ga(t/.13)) if s==1 else (1-t*t)**1.39*.0065
                z=gap(t)+s*(.00048+v*d)*(1-.19*t*t)
                y=sample(x,z)-(.0014+.0018*sin(pi*v)+.0012*(1-v))*(1-v*v)*(1-t**2)+.00017*v
                return x,y,z
            self.grid('01 · Sculpted closed lip',self.lips,64,9,lip,False,rev=s<0)
        self.tube('01 · Expression',self.mouth,[(.021*t,sample(.021*t,gap(t))-.0001,gap(t),.00082*(1-t*t)+.00006) for t in (i/20 for i in range(-20,21))],.0008,9)
        self.hoop('01 · Neck',self.skin,[(1.425,.067,.068,0,.01),(1.519,.057,.063,0,.019),(1.61,.059,.059,0,.014)],60,12)
    def glasses(self):
        for s in [-1,1]:
            def money(u,v):
                t=(u-.5)*2
                top=1.761-.015*(s==1)-.006*u
                bottom=1.603+.012*(1-u)+.005*(s==-1)
                z=mix(bottom,top,v)
                x=.0023+.073*u+.0035*v+.011*(1-v)**3+.0017*sin(6.6*v+1.6*s)
                y=-.119-.0105*ga((v-.52)/.31)+.022*u**2-.006*t*(1-v)**1.7+.0023*sin(7.*u+4.4*v+s)*(.7+.4*v)
                y-=.017*(1-v)**6-.008*ga(v/.14)*u
                y+=.005*v**3
                return (s*x,y,z),(1-v,1-u if s<0 else u)
            p=self.grid('02 · Banknote mask / '+('west' if s<0 else 'east'),self.note,46,74,money,False,rev=s<0,uv=True)
            self.patch(p,.00038)
        # Custom acetate fronts with beveled crown, swept upsides and subtle pantoscopic tilt.
        loop=[(.008,1.675),(.014,1.68),(.028,1.682),(.049,1.6825),(.069,1.681),(.081,1.678),(.083,1.673),(.081,1.657),(.077,1.643),(.07,1.638),(.055,1.636),(.033,1.6365),(.021,1.639),(.016,1.645),(.012,1.656)]
        def py(x,z):return -.146+.015*(x/.085)**2+.066*(z-1.66)
        for s in (-1,1):
            v=[prof(loop,i/120,True) for i in range(120)]
            def shell(u,t):
                k=round(u*120)%120;x,z=v[k]
                a,b=v[(k-1)%120];c,d=v[(k+1)%120];q=Vector((c-a,d-b)).normalized()
                radius=.00304+.00073*ss((z-1.663)/.013)+.00066*ss((x-.069)/.012)
                r=2*pi*t
                dx=-q.y*sp(cos(r),.57)*radius;dz=q.x*sp(cos(r),.57)*radius
                return s*(x+dx),py(x+dx,z)+.0038*sp(sin(r),.62),z+dz
            self.grid('03 · Sculpted acetate rim',self.frameBlack,120,16,shell,True,True,rev=s<0)
            def lens(u,t):
                x,z=v[round(u*120)%120]
                x=mix(.046,x,t);z=mix(1.659,z,t)
                return s*x,py(x,z)-.0028*(1-t*t),z
            self.grid('03 · Coated lens',self.lens,120,11,lens,rev=s<0)
            q=[(.078,-.134,1.675),(.086,-.127,1.674),(.091,-.097,1.671),(.093,-.055,1.669),(.09,.004,1.663),(.083,.039,1.637)]
            self.tube('03 · Temple',self.frameBlack,[(s*x,y,z) for x,y,z in (prof(q,i/47) for i in range(48))],(.0,.0,1.,.004),12)
            for x,z in [( .0767,1.672),(.0807,1.6718)]:
                self.dot('03 · Brass corner rivet',self.gold,(s*x,py(x,z)-.0037,z),(.00114,.00075,.00106),16)
            self.tube('03 · Gilded hinge',self.gold,[(s*.0795,py(.0795,1.674)-.0041,1.6745),(s*.0795,py(.0795,1.674)-.0041,1.6691)],.00063,9)
        bridge=[(-.014,-.145,1.667),(-.009,-.146,1.67),(0,-.147,1.6715),(.009,-.146,1.67),(.014,-.145,1.667)]
        self.tube('03 · Keyhole bridge',self.frameBlack,[prof(bridge,j/40) for j in range(41)],.00374,12)


    def hood(self):
        def contour(u,v):
            a=u*2*pi;ca=cos(a);sa=sin(a)
            lo=ss((-ca-.04)*1.3);side=abs(sa)
            # Fabric lines first roll around the face, then sweep across the crown into the nape.
            cp=[(.093,.131,-.011),(.097,.137,-.069),(.101,.139,-.105),(.104,.142,-.119),(.107,.145,-.122),(.113,.149,-.118),(.120,.153,-.104),(.132,.157,-.072),(.138,.161,-.031),(.14,.164,.012),(.136,.161,.06),(.123,.15,.099),(.099,.112,.128),(.06,.069,.147),(.023,.026,.153),(.0001,.0001,.155)]
            rx,rz,d=prof(cp,v)
            t=ss(v/.28)*(1-ss((v-.67)/.33))
            o=(1.-ss((v-.36)/.39))
            w=.0027*sin(4*a+5*v+.75)+.0022*sin(7*a-3*v-.6)+.0011*sin(10*a+9*v-.2)
            w+=lo*(.0102*sin(11*a-6*v+.61)+.0057*sin(14*a-8*v+.56)+.0026*sin(22*a-7*v+1.6))
            rim=ga((v-.323)/.037)
            x=sp(sa,.952)*(rx*(1+.11*lo)+t*w+.0015*rim)
            z=1.655+sp(ca,.97)*(rz+.33*t*w-.0024*rim)
            y=d+(.041*side**1.95-.009*lo-.009*ca+.0048*sin(3*a+.26))*o+.34*t*w
            return (x,y,z)
        hood=self.grid('04 · Carved three-piece hood',self.heavy,174,94,contour)
        # Recessed lining around ears. Material slot keeps the weave continuous.
        hood.data.materials.append(self.black)
        for f in hood.data.polygons:
            if f.index<174*18:f.material_index=1
        self.tube('04 · Welted edge',self.rib,[contour(j/180,.287) for j in range(180)],.00163,8,True)
        self.tube('04 · Contrast double-needle seam',self.seam,[contour(j/176,.341) for j in range(176)],.00058,6,True)
        for s in (-1,1):
            self.tube('04 · Crown panel seam',self.rib,[contour(s*(.087+.021*sin(t*pi)),.321+t*.645) for t in (j/80 for j in range(81))],.00135,8)
        # Inner hood closes the negative space instead of letting the environment leak through.
        self.dot('04 · Recessed lining',self.black,(0,.053,1.644),(.127,.081,.146),56)
        # Neck pools on the sternum with overlapping folds.
        def roll(u,v):
            a=2*pi*u;z,x,y,h=prof([(1.405,.101,.108,0),(1.432,.139,.129,0),(1.45,.155,.137,.007),(1.468,.149,.124,.003),(1.489,.158,.136,.013),(1.505,.139,.131,.004),(1.522,.143,.119,.008),(1.549,.122,.098,.021),(1.582,.118,.089,.023),(1.604,.099,.085,.032)],v)
            x+=.003*sin(a*7+6*v)+.0025*sin(a*11+8*v)
            v1=ga((v-.52)/.36)
            z+=v1*(.011*sin(a*2+2*v)+.008*cos(4*a+4*v))
            z+=.014*abs(sin(a))*sin(3*v)+.029*ss(-cos(a))-.021*max(cos(a),0)**3
            return x*sin(a),h-y*cos(a)-.012*ga((v-.61)/.14),z
        self.grid('04 · Bunched cowl',self.dark,156,62,roll)
    def body(self):
        rows=[(.818,.169,.103,0,.001),(.837,.191,.116,0,.001),(.874,.187,.126,0,.001),(.889,.201,.137,-.005,-.003),(.911,.209,.143,-.006,-.009),(.932,.199,.139,-.002,-.006),(.966,.208,.148,0,-.005),(1.02,.198,.136,.002,-.002),(1.13,.193,.126,.002,0),(1.264,.205,.135,.002,.001),(1.351,.222,.135,0,.002),(1.391,.237,.125,0,.003),(1.428,.236,.117,0,.006),(1.454,.198,.11,0,.009),(1.479,.145,.096,0,.016),(1.505,.099,.081,0,.021)]
        def fold(a,v,z):
            b=.0026*sin(8*a+2.3*z)+.0024*sin(11*a-3.1*z)+.0016*cos(14*a+1.3*v)
            f=ga((z-.954)/.132)
            b+=.0062*sin(57*z+3.1*sin(3*a)+.3)*f+.0075*sin(7*a+4*z)*f+.004*sin(95*z-6*a+.75)*f
            b+=ga((z-1.304)/.103)*abs(sin(a))**4*(.011*sin(45*z+3*sin(a*4))+.005*sin(14*a+14*z-.87))
            return b
        self.hoop('05 · French terry / relaxed cut',self.dark,rows,184,102,fold)
        self.hoop('05 · Ribbed gathered waist',self.rib,[(.809,.179,.119,0,.001),(.813,.184,.122,0,.001),(.841,.19,.124,0,-.002),(.867,.191,.128,0,-.002),(.874,.188,.125,0,-.002)],240,17,lambda a,v,z:.00086*sin(108*a)+.003*sin(5*a))
        # Applied kangaroo pocket with sloped bound openings.
        def pouch(u,v):
            t=2*u-1;x=t*mix(.167,.107,ss(v))
            z=.917+.190*v-.009*t*t+.0043*sin(3*t)*sin(pi*v)
            y=-.157+.057*(x/.166)**2-.0073*sin(.7+v*pi)+.0036*sin(v*9+t*2.7)+.0021*sin(6*t+3*v)
            return x,y,z
        pp=self.grid('05 · Kangaroo pocket',self.heavy,66,33,pouch,False);self.patch(pp,.0023)
        for f in (0.,1.):
            self.tube('05 · Pocket binding',self.rib,[pouch(f,j/50) for j in range(51)],.0037,8)
            self.tube('05 · Pocket topstitch',self.seam,[pouch(.016+.968*f,j/50) for j in range(51)],.00092,6)
        self.tube('05 · Pocket seam',self.rib,[pouch(j/46,1) for j in range(47)],.0024,7)
        # Fine embroidery below the clasped hands, not a floating title.
        for s in (-1,1):
            loc=[(.001,1.252),(.009,1.248),(.025,1.265),(.039,1.251),(.046,1.297),(.023,1.28),(.0005,1.304)]
            self.tube('05 · Embroidered Midas crown',self.brass,[(s*x,-.142+.62*x*x,z) for x,z in loc],.00135,7)
        # Braided laces, punched eyelets and square-ended aglets.
        for s in (-1,1):
            base=(s*.067,-.12,1.447)
            self.ring('05 · Hood eyelet',self.brass,base,.0065,.00135)
            self.dot('05 · Hood eyelet bore',self.black,base,(.0056,.001,.0056),16)
            q=[base,(.07*s,-.136,1.438),(.077*s,-.145,1.401),(.085*s,-.143,1.351),(.095*s,-.141,1.305),(.083*s,-.14,1.246+s*.022)]
            cord=[prof(q,j/66) for j in range(67)]
            self.tube('05 · Braided cord',self.rib,cord,(0,1,0,.003),10)
            x,y,z=cord[-1]
            self.tube('05 · Brushed aglet',self.brass,[(x,y,z+.004),(x-.002*s,y,z-.015)],(0,1,0,.0033),12)
            self.tube('05 · Recess line',self.black,[(x-.0016*s,y,z-.011),(x-.0017*s,y,z-.0122)],(0,1,0,.00339),12)
    def sleeves(self):
        for s in (-1,1):
            rows=[(.122,.013,1.391,.052),(.168,.014,1.396,.072),(.206,.012,1.378,.087),(.234,-.007,1.342,.091),(.25,-.034,1.289,.088),(.267,-.074,1.22,.086),(.276,-.116,1.163,.086),(.273,-.164,1.135,.083),(.248,-.207,1.139,.081),(.217,-.227,1.172,.076),(.186,-.246,1.212,.078),(.145,-.26,1.251,.071),(.118,-.265,1.285,.075),(.102,-.266,1.311,.067),(.085,-.265,1.333,.065),(.081,-.265,1.341,.047),(.065,-.265,1.365,.04),(.055,-.265,1.387,.036)]
            def wrap(u,v):
                x,y,z,r=prof(rows,v)
                p=Vector((s*x,y,z))
                t=Vector(prof(rows,min(v+.004,1))[:3])-Vector(prof(rows,max(v-.004,0))[:3]);t.x*=s;t.normalize()
                # Parallel frame tracks the lower arm around the elbow.
                ref=Vector((0,-1,.3))
                if abs(t.dot(ref.normalized()))>.87:ref=Vector((0,-1,-.38))
                b=t.cross(ref).normalized();a=b.cross(t).normalized()
                theta=u*2*pi
                f=.30+.67*ga((v-.366)/.15)+.85*ga((v-.72)/.18)
                d=f*(.0023*cos(7*theta+3*v+s*.5)+.0024*cos(5*theta-3*v)+.00144*sin(9*theta+35*v+s))
                d+=f*.0041*sin(47*v+2.25*sin(theta*2+v*5)+.7*s)+.0019*f*sin(77*v-3.1*sin(theta+5*v))
                d+=ga((v-.775)/.085)*.0027*sin(91*v+2.6*sin(2*theta+s))
                if v>.875:
                    d=d*.165+.0012*sin(70*theta+v*3)
                return p+(r+d)*(a*cos(theta)+b*sin(theta))
            obj=self.grid('06 · Bent sleeve / gathered elbow',self.heavy,144,148,wrap,cap=True)
            obj.data.materials.append(self.rib)
            for f in obj.data.polygons:
                if f.index>144*129:f.material_index=1
            for v in (.877,.982):
                self.tube('06 · Rib cuff piping',self.rib,[wrap(k/128,v) for k in range(128)],.0016,7,True)


    def hands(self):
        for s in (-1,1):
            # The ulnar edge faces the spectator; thumbs rest on the chest side.
            cp=[(1.347,.077,-.265,.028,.034),(1.376,.06,-.265,.0258,.032),(1.391,.047,-.263,.024,.031),(1.405,.035,-.262,.022,.034),(1.426,.023,-.259,.019,.04),(1.449,.019,-.26,.0169,.041),(1.471,.017,-.26,.014,.038),(1.483,.016,-.254,.0115,.032),(1.489,.016,-.253,.009,.023),(1.493,.016,-.25,.004,.014)]
            def palm(u,v):
                z,x,y,rx,ry=prof(cp,v);a=2*pi*u
                rd=sp(sin(a),.78);depth=sp(cos(a),.86)
                ad=ga((z-1.446)/.033)*max(0,rd)**2
                return (s*(max(.00007,x+rx*rd-.0022*ga((z-1.433)/.029)+ad*.00087*cos(depth*11+1.5))),y-ry*depth,z)
            self.grid('07 · Joined palms',self.skin,66,59,palm,True,rev=s<0,cap=True)
            sizes=[(-.292,.0175,1.462,1.536,.0085),(-.2736,.0178,1.47,1.559,.00964),(-.2532,.0178,1.474,1.572,.01003),(-.233,.0162,1.47,1.566,.00948),(-.216,.0255,1.41,1.501,.0122)]
            for k,(yy,xx,z0,z1,rd) in enumerate(sizes):
                if k==4:
                    controls=[(1.409,.027,-.241,.013),(1.425,.022,-.226,.016),(1.445,.019,-.214,.0143),(1.462,.016,-.2075,.0127),(1.481,.0124,-.203,.0117),(1.493,.011,-.204,.0109),(1.498,.01,-.204,.007),(1.501,.01,-.205,.0015)]
                else:
                    controls=[(z0-.011,xx+.0017,yy+.003,.86*rd),(z0+.001,xx,yy,rd*1.04),(mix(z0,z1,.18),xx-.0018,yy-.0008,.95*rd),(mix(z0,z1,.39),.0133,yy+.0005,.93*rd),(mix(z0,z1,.46),.0123,yy+.0006,rd*.982),(mix(z0,z1,.56),.0108,yy+.0005,.89*rd),(mix(z0,z1,.68),.00955,yy+.0004,.83*rd),(mix(z0,z1,.75),.0089,yy+.0001,.85*rd),(z1-.012,.00638 if k<2 else .0067,yy-.0004,.808*rd),(z1-.006,.00612,yy-.0005,.763*rd),(z1-.002,.00587,yy-.0004,.595*rd),(z1,.00738,yy,.17*rd)]
                def digit(u,v):
                    z,x,y,r=prof(controls,v)
                    a=u*2*pi;q=(z-z0)/(z1-z0)
                    r*=1.-.038*ga((q-.462)/.011)-.031*ga((q-.495)/.009)-.027*ga((q-.73)/.009)
                    return (s*max(.00004,x+r*sp(sin(a),.92)),y-r*.965*cos(a),z)
                self.grid('07 · '+('Little','Ring','Middle','Index','Thumb')[k],self.skin,34,52,digit,True,rev=s<0,cap=True)
                def nail(u,v):
                    a=u*2*pi;zw=(.0056 if k==4 else .00515)*v*sp(cos(a),.77)
                    z=z1-(.008 if k==4 else .0072)+zw;yw=rd*.61*v*sp(sin(a),.88)
                    lo,hi=0.,1.
                    for _ in range(9):
                        t=(lo+hi)/2
                        if prof(controls,t)[0]<z:lo=t
                        else:hi=t
                    _,x,y,r=prof(controls,t)
                    return (s*(x+sqrt(max(.0,r*r-yw*yw))+.00028+.00014*(1.-v)),y+yw,z)
                self.grid('07 · Satin nail',self.nails,27,6,nail,True,rev=s>0)

    def legs(self):
        pant=matter('08 · Graphite / japanese twill','14171b',.76,sheen=.149,noise=1330,height=.00032)
        sole=matter('09 · Carbon outsole','101118',.81,noise=830,height=.00027)
        leather=matter('09 · Nappa / cowhide','20222a',.43,coat=.11,noise=1480,height=.00014)
        welt=matter('09 · Bone / EVA','a79f8c',.66,noise=1700,height=.00011)
        # Separate trouser seat and inseams provide the negative space of the stance.
        self.hoop('08 · Trouser seat',pant,[(.754,.119,.078,0,.026),(.785,.151,.093,0,.021),(.839,.164,.102,0,.01),(.952,.168,.104,0,.011)],64,26)
        for s in (-1,1):
            shift=-.018*s
            def rr():
                return [
                    (.091,.045,.045,.119*s,shift-.002),(.115,.049,.051,.119*s,shift),
                    (.135,.054,.056,.117*s,shift),(.158,.059,.069,.118*s,shift-.003),
                    (.181,.063,.071,.118*s,shift+.006),(.207,.059,.067,.117*s,shift+.004),
                    (.235,.065,.069,.117*s,shift+.004),(.302,.069,.074,.115*s,.008+shift*.82),
                    (.372,.070,.078,.115*s,.005+shift*.69),(.428,.069,.075,.113*s,-.013+shift*.65),
                    (.471,.077,.081,.109*s,-.019+shift*.6),(.508,.073,.079,.102*s,-.016+shift*.5),
                    (.625,.084,.085,.097*s,-.003),(.736,.091,.097,.09*s,.003),
                    (.786,.093,.099,.085*s,.004),(.873,.088,.099,.077*s,.009),(.932,.085,.093,.075*s,.012)]
            rows=rr()
            def detail(a,v,z):
                f=.7*ga((z-.186)/.081)+.72*ga((z-.478)/.082)+.29*ga((z-.708)/.117)
                return .00214*sin(a*7+6*z)+.0023*cos(a*5-5*z+s)+f*(.00585*sin(z*92+3.1*cos(2*a+2.7*z)+s)+.0027*cos(z*128+2.6*sin(a*3+5*z))+.0028*sin(10*a+9*z))
            self.hoop('08 · Tapered track trousers',pant,rows,91,116,detail)
            def selvedge(u,v):
                z,rx,ry,cx,cy=prof(rows,.114+.80*v)
                a=s*(pi*.48+.055*sin(pi*v)+u*.068)
                d=detail(a,v,z)+.0012
                return cx+(rx+d)*sin(a),cy-(ry+d)*cos(a),z
            self.grid('08 · Selvedge tape',self.rib,5,120,selvedge,False,rev=s<0)
            self.tube('08 · Blind seam',self.seam,[selvedge(.5,k/106) for k in range(107)],.00064,6)
            self.hoop('08 · Gathered ankles',self.rib,[(.105,.050,.054,.118*s,shift),(.11,.055,.057,.118*s,shift),(.125,.054,.056,.118*s,shift),(.15,.057,.061,.118*s,shift)],120,11,lambda a,v,z:.00087*cos(a*53))
            # Low court sneakers, curved toe boxes and an independent two-layer sole.
            p=[(-.092,.007,.123),(-.084,.034,.125),(-.051,.045,.127),(-.013,.051,.136),(.023,.055,.141),(.059,.055,.122),(.102,.06,.098),(.137,.063,.077),(.166,.059,.069),(.188,.044,.061),(.201,.025,.054),(.205,.004,.046)]
            def shoe(x,y,z):
                return .118*s+s*.125*y+x,shift-y+.125*s*x,z
            def outsole(u,v):
                y,w,z=prof(p,v)
                x=sin(u*2*pi)*w
                return shoe(x,y,.017+.009*ga((y-.205)/.063)+.017*sp(cos(u*2*pi),.35))
            self.grid('09 · Outsole / sculpted heel',sole,42,62,outsole,True,rev=True,cap=True)
            def strip(u,v):
                y,w,z=prof(p,v)
                a=u*2*pi
                return shoe((w+.0008)*sp(sin(a),.58),y,.032+.0071*ga((y-.205)/.064)+.0074*sp(cos(a),.42))
            self.grid('09 · Contrast midsole',welt,42,62,strip,True,rev=True,cap=True)
            def upper(u,v):
                y,w,z=prof(p,v)
                a=u*2*pi
                z0=.033+.007*ga((y-.205)/.058)
                return shoe(w*sp(sin(a),.83),y,z0+(z-z0)*max(0.,cos(a))**.81+.0026*min(0.,cos(a)))
            self.grid('09 · Sculpted court sneaker',leather,56,74,upper,True,rev=True,cap=True)
            for k in (-1,1):
                self.tube('09 · Quarter stitch',self.seam,[upper(k*(.103+.04*sin(.5*pi*t)),t) for t in (j/80 for j in range(81))],.0011,7)
                self.tube('09 · Counter seam',self.rib,[upper(k*.213,t) for t in (j/80 for j in range(81))],.0024,7)
                for j in range(5):
                    a=.388+j*.057;b=.388+(j+1)*.057
                    self.tube('09 · Flat lace',self.dark,[(x,y,z+.0041+.0018*ga((t-.5)/.43)) for t in (q/24 for q in range(25)) for x,y,z in [upper(k*(.066-.132*t),mix(a,b,t))]],(0,0,1,.00235),9)
                    x,y,z=upper(k*.068,a)
                    self.ring('09 · Eyelet',self.brass,(x,y,z+.0017),.0035,.00074,'Z')
            self.tube('09 · Toe cap seam',self.seam,[upper(.8+.4*t,.65+.076*cos(pi*t)) for t in (j/46 for j in range(47))],.00126,7)


    def all(self):
        self.materials()
        self.body();self.sleeves()
        self.frame=Matrix.Translation((0,0,1.642))@Matrix.Rotation(radians(3.75),4,'Y')@Matrix.Rotation(radians(1.2),4,'Z')@Matrix.Translation((0,0,-1.642))
        self.face();self.glasses();self.hood()
        self.frame=Matrix.Identity(4)
        self.hands()
        self.legs()
        for o in self.c.all_objects:o['midas_character']=True
        return self.c

def build_mascot():
    return Builder().all()

