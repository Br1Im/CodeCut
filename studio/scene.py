"""MIDAS Studio. Parametric, offline, reusable 3D set. No network or untrusted scripts."""
import bpy, json, os, sys, math, random, time
from mathutils import Vector
from math import sin, cos, pi
cfg=json.load(open(sys.argv[sys.argv.index('--')+1],encoding='utf-8'))
assert cfg['kind'] in ('macro','hero')
root=os.path.abspath(cfg['dir'])
random.seed(317)
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
s=bpy.context.scene
s.render.engine=next(x.identifier for x in s.render.bl_rna.properties['engine'].enum_items if x.identifier.startswith('BLENDER_EEVEE'))
s.render.threads_mode='FIXED';s.render.threads=4
s.render.resolution_x=cfg['width'];s.render.resolution_y=cfg['height'];s.render.resolution_percentage=100
s.render.fps=cfg['fps'];s.frame_start=1;s.frame_end=cfg['frames']
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB';s.render.image_settings.compression=12
s.render.film_transparent=False;s.render.use_file_extension=True
if hasattr(s.eevee,'taa_render_samples'):s.eevee.taa_render_samples=cfg.get('samples',8)
if hasattr(s.eevee,'use_raytracing'):s.eevee.use_raytracing=False
s.view_settings.view_transform='AgX'
try:s.view_settings.look='AgX - Medium High Contrast'
except:pass
s.world=bpy.data.worlds.new('Deep ambient');s.world.use_nodes=True;s.world.node_tree.nodes['Background'].inputs[0].default_value=(.06,.105,.17,1);s.world.node_tree.nodes['Background'].inputs[1].default_value=.31
def mat(n,c,rough=.4,metal=0,emit=0):
    m=bpy.data.materials.new(n);m.diffuse_color=(*c,1);m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*c,1);p.inputs['Roughness'].default_value=rough;p.inputs['Metallic'].default_value=metal
    if emit:p.inputs['Emission Color'].default_value=(*c,1);p.inputs['Emission Strength'].default_value=emit
    return m
def bump(m,scale,strength,dist):
    t=m.node_tree;n=t.nodes.new('ShaderNodeTexNoise');n.inputs['Scale'].default_value=scale;n.inputs['Detail'].default_value=3
    b=t.nodes.new('ShaderNodeBump');b.inputs['Strength'].default_value=strength;b.inputs['Distance'].default_value=dist;t.links.new(n.outputs['Fac'],b.inputs['Height']);t.links.new(b.outputs['Normal'],t.nodes.get('Principled BSDF').inputs['Normal'])
def tone(v):
    return {'amber':(1,.27,.055),'ice':(.1,.52,1),'lime':(.44,.9,.09)}[cfg['palette']]
gold=tone('')
rubber=mat('Black vulcanized rubber',(.013,.019,.025),.72)
plastic=mat('Blue black powder coat',(.06,.085,.105),.37,.38);bump(plastic,90,.16,.025)
cloth=mat('Indigo cotton twill',(.025,.037,.048),.91);bump(cloth,155,.29,.035)
metal=mat('Oxidized brass',(.45,.24,.082),.26,.68);bump(metal,110,.12,.02)
paper=mat('Warm unbleached receipt',(.91,.76,.53),.73);bump(paper,155,.16,.015)
ink=mat('Carbon print',(.014,.028,.026),.68)
note=mat('Patinated banknote mask',(.52,.61,.36),.79);bump(note,86,.12,.02)
noteink=mat('Intaglio jade',(.08,.16,.09),.65)
cyan=mat('Blue display phosphor',(.05,.70,.9),.48,0,3.8)
warm=mat('Amber status lamp',gold,.38,0,2.4)
rail=mat('Glasses metal',(.18,.22,.24),.2,.78)
lens=mat('Smoked eyewear',(.012,.036,.055),.16,.41)
floor=mat('Petrol wall',(.039,.070,.088),.75);bump(floor,45,.11,.08)
def obj(o,n,m,parent=None):
    o.name=n;o.data.materials.append(m)
    if parent:o.parent=parent
    return o
def cube(n,p,d,m,b=.02,parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1,location=p);o=obj(bpy.context.object,n,m,parent);o.dimensions=d
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    if b:
        x=o.modifiers.new('Soft machined edges','BEVEL');x.width=b;x.segments=2
        y=o.modifiers.new('Face normals','WEIGHTED_NORMAL')
    return o
def sphere(n,p,d,m,parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=14,location=p);o=obj(bpy.context.object,n,m,parent);o.scale=d
    for v in o.data.polygons:v.use_smooth=True
    return o
def ring(n,p,major,minor,m,parent=None,rot=(pi/2,0,0),scl=(1,1,1)):
    bpy.ops.mesh.primitive_torus_add(major_segments=32,minor_segments=8,location=p,major_radius=major,minor_radius=minor,rotation=rot)
    o=obj(bpy.context.object,n,m,parent);o.scale=scl
    for v in o.data.polygons:v.use_smooth=True
    return o
def wire(n,coords,r,m,parent=None):
    c=bpy.data.curves.new(n,'CURVE');c.dimensions='3D';c.resolution_u=1;c.bevel_depth=r;c.resolution_u=2;c.bevel_resolution=1
    a=c.splines.new('POLY');a.points.add(len(coords)-1)
    for p,v in zip(a.points,coords):p.co=(*v,1)
    o=bpy.data.objects.new(n,c);bpy.context.collection.objects.link(o);return obj(o,n,m,parent)
def font_file():
    for path in [r'C:\Windows\Fonts\consolab.ttf',r'C:\Windows\Fonts\arialbd.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf','/usr/share/fonts/truetype/liberation2/LiberationMono-Bold.ttf']:
        if os.path.isfile(path):return bpy.data.fonts.load(path)
    return None
font=font_file()
def label(n,t,p,size,m,parent=None,rotation=(0,0,0)):
    c=bpy.data.curves.new(n,'FONT');c.body=t;c.size=size;c.extrude=.0001
    if font:c.font=font
    o=bpy.data.objects.new(n,c);bpy.context.collection.objects.link(o);o.location=p;o.rotation_euler=rotation;return obj(o,n,m,parent)
def empty(n,p=(0,0,0)):
    o=bpy.data.objects.new(n,None);bpy.context.collection.objects.link(o);o.location=p;return o
def area(n,p,target,power,size,color):
    l=bpy.data.lights.new(n,'AREA');l.energy=power;l.shape='DISK';l.size=size;l.color=color
    o=bpy.data.objects.new(n,l);bpy.context.collection.objects.link(o);o.location=p;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
def anchor_key(o,index,**kw):
    for k,v in kw.items():
        setattr(o,k,v);o.keyframe_insert(data_path=k,frame=index)
cube('Worktop',(.0,-.08,.72),(5,2.32,.16),floor,.045)
for i in range(13):
    cube('Worktop pin groove '+str(i),(-2.2+i*.34,-.67,.802),(.006,1.05,.001),rubber,.001)
cube('Floor',(0,0,-.15),(16,16,.20),floor)
cube('Far wall',(0,3.1,2.1),(12,.2,5.1),floor)
for i in range(12):
    x=-4+i*.72
    cube('Wall relief '+str(i),(x,2.98,2.1),(.025,.02,3.5),rubber)
for i in range(8):
    x=-3.2+i*.78
    cube('Far instrument '+str(i),(x,2.83,1.64),(.49,.13,.86),plastic,.042)
    for j in range(5):
        cube('Instrument vents',(x,2.757,1.37+j*.102),(.30,.012,.017),rubber,.003)
    cube('Meter glint',(x-.15,2.746,1.96),(.032,.016,.018),cyan if i%3==0 else warm,.004)
# Receipt station.
gx,gy=-.82,-.10
cube('Printer lower die cast shell',(gx,gy,1.025),(.99,.74,.43),plastic,.079)
cube('Printer cover',(gx,gy+.06,1.265),(.94,.58,.122),plastic,.035)
cube('Output slot',(gx,gy-.369,1.201),(.73,.028,.044),rubber,.008)
cube('Slot trim',(gx,gy-.382,1.23),(.75,.025,.02),metal,.004)
for i in range(7):
    cube('Status ticks',(gx-.34+i*.046,gy-.381,.96),(.024,.012,.012),warm if i in (0,1,2,5) else rubber,.003)
label('Machine serial','M I D A S / 0 3', (gx-.39,gy-.386,1.065),.047,paper,rotation=(pi/2,0,0))
for i in range(6):
    cube('Cover louvers',(gx+.23+i*.044,gy+.16,1.33),(.015,.26,.004),rubber,.002)
receipt=empty('Receipt travel',(gx,gy-.42,1.191))
receipt.rotation_euler=(math.radians(16),0,0)
cube('Receipt sheet',(0,-.24,0),(.57,.48,.007),paper,.005,receipt)
label('Receipt main heading','MIDAS // RECEIPT',(-.25,-.174,.006),.035,ink,receipt)
label('Dynamic receipt field',cfg['receipt'],(-.25,-.257,.006),.053,ink,receipt)
label('Receipt footer','TOMORROW / COPY 01',(-.25,-.327,.006),.029,ink,receipt)
for k in range(29):
    x=-.25+k*.0175
    cube('Receipt barcode '+str(k),(x,-.393,.006),(.003 if k%3 else .009,.039,.001),ink,0,receipt)
# Hooded hero. All facial components live on one pivot.
head=empty('MIDAS / head rig',(.62,.67,1.982))
sphere('Hood crown',(0,.016,.115),(.473,.399,.525),cloth,head)
sphere('Inner hood opening',(0,-.252,.054),(.352,.133,.40),rubber,head)
for side in [-1,1]:
    sphere('Hood hem',(side*.306,-.15,-.08),(.153,.255,.392),cloth,head)
line=[(.381*cos(i*pi/40),-.255+.075*abs(cos(i*pi/40)),.11+.465*sin(i*pi/40)) for i in range(41)]
wire('Hood crown seam',line,.009,plastic,head)
sphere('Hooded torso',(.62,.745,1.245),(.69,.46,.58),cloth)
for side in [-1,1]:
    sphere('Shoulder panel',(.62+side*.41,.66,1.436),(.31,.36,.25),cloth)
    wire('Drawstring',[(.62+side*.16,.257,1.74),(.62+side*.15,.222,1.44),(.62+side*.28,.223,1.34)],.009,metal)
# Engraved banknotes occupy the face plane, behind the frames of the glasses.
for side in [-1,1]:
    o=cube('Curved banknote card',(side*.105,-.428,-.018),(.335,.022,.408),note,.064,head)
    o.rotation_euler.y=side*.09;o.rotation_euler.z=side*-.13
for j in range(13):
    z=-.182+j*.028
    wire('Guilloche '+str(j),[(x/100,-.444-.015*cos(x*.075),z+.009*sin(x*.32+j*.9)) for x in range(-23,24,2)],.0014,noteink,head)
wire('Banknote engraved border',[(-.245,-.457,-.168),(-.245,-.457,.129),(.245,-.457,.129),(.245,-.457,-.168),(-.245,-.457,-.168)],.006,noteink,head)
label('Banknote print','0 3 / 1 7',(-.11,-.465,-.136),.041,noteink,head,(pi/2,0,0))
for side in [-1,1]:
    x=side*.158
    ring('Round eyewear frame',(x,-.472,.105),.133,.012,metal,head)
    sphere('Smoked lens',(x,-.467,.105),(.131,.025,.131),lens,head)
    for j in range(3):
        cube('Screen reflection strip',(x-.053+j*.037,-.493,.153-j*.016),(.018,.002,.006),cyan,0.001,head)
wire('Bridge of glasses',[(-.037,-.477,.105),(0,-.483,.136),(.037,-.477,.105)],.010,metal,head)
area('Warm practical',(-1.68,-1.23,2.73),(-.63,-.06,1.07),180,1.16,gold)
area('Cold soft key',(.97,-2.16,3.22),(.25,.33,1.64),320,2.2,(.28,.65,1))
area('Cream frontal bounce',(-.65,-2.78,1.64),(-.20,.12,1.30),78,1.30,(1,.79,.60))
area('Amber outline',(2.17,1.67,2.96),(.42,.7,1.51),340,1.24,gold)
area('Teal separator',(-2.68,1.81,2.42),(.35,.8,1.43),290,1.42,(.07,.57,1))
bpy.ops.object.camera_add();cam=bpy.context.object;s.camera=cam;cam.name='MIDAS vertical dolly'
cam.data.sensor_fit='VERTICAL';cam.data.clip_start=.025;cam.data.clip_end=100
def shot_cam(f,xyz,look,lensmm):
    cam.location=xyz;cam.rotation_euler=(Vector(look)-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.lens=lensmm
    cam.keyframe_insert(data_path='location',frame=f);cam.keyframe_insert(data_path='rotation_euler',frame=f);cam.data.keyframe_insert(data_path='lens',frame=f)
f1=s.frame_end;fmid=max(2,round(f1*.51))
movement=cfg['camera']; move=0 if movement=='locked' else 1
if cfg['kind']=='macro':
    origin=(-1.12,-2.03,1.79);target=(-.82,-.28,1.19)
    shot_cam(1,origin,target,34)
    shot_cam(f1,(origin[0]+(.42 if movement=='orbit' else .18)*move,origin[1]+.29*move,origin[2]-.10*move),(-.82,-.40,1.17) if move else target,33)
    anchor_key(receipt,1,location=(gx,gy+.01,1.192))
    anchor_key(receipt,max(2,round(f1*.22)),location=(gx,gy-.075,1.198))
    anchor_key(receipt,fmid,location=(gx,gy-.36,1.206))
    anchor_key(receipt,f1,location=(gx,gy-.43,1.209))
else:
    origin=(-.10,-2.55,2.42);target=(.62,.56,1.94)
    shot_cam(1,origin,target,43)
    shot_cam(f1,(origin[0]+(.95 if movement=='orbit' else .32)*move,origin[1]+.54*move,origin[2]-.13*move),target,41)
    anchor_key(head,1,rotation_euler=(.06,-.045,-.24))
    anchor_key(head,max(2,round(f1*.22)),rotation_euler=(.045,-.025,-.18))
    anchor_key(head,fmid,rotation_euler=(-.085,.016,.045))
    anchor_key(head,f1,rotation_euler=(-.09,.025,.083))
    anchor_key(receipt,1,location=(gx,gy-.43,1.21));anchor_key(receipt,f1,location=(gx,gy-.43,1.21))
s.frame_set(1)
s.render.filepath='//frames/shot_'
if font:font.pack()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(root,'scene.blend'))
if cfg.get('still'):
    s.frame_set(fmid);s.render.filepath=os.path.join(root,'preview.png');bpy.ops.render.render(write_still=True)
else:
    os.makedirs(os.path.join(root,'frames'),exist_ok=True)
    s.render.filepath=os.path.join(root,'frames','shot_')
    bpy.ops.render.render(animation=True)
