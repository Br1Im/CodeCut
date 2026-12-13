"""Blender 4.3 Cycles. A conceptual optical cable, not an engineering diagram.
blender -b -t 6 --factory-startup --python source/cable.py -- frames 480
"""
import bpy as b, sys, math as m, random, pathlib
from mathutils import Vector
args=sys.argv[sys.argv.index('--')+1:]
out=pathlib.Path(args[0]);out.mkdir(exist_ok=True,parents=True)
frames=int(args[1]) if len(args)>1 else 1
b.ops.wm.read_factory_settings(use_empty=True)
sc=b.context.scene
sc.render.engine='CYCLES';sc.cycles.samples=4;sc.cycles.max_bounces=2;sc.cycles.use_denoising=False
sc.cycles.use_adaptive_sampling=True;sc.render.use_persistent_data=True
sc.world=b.data.worlds.new('Midnight');sc.world.use_nodes=True
sc.world.node_tree.nodes.get('Background').inputs[0].default_value=(.004,.012,.022,1)
sc.render.resolution_x=1664;sc.render.resolution_y=936;sc.render.resolution_percentage=100
sc.render.image_settings.file_format='JPEG';sc.render.image_settings.quality=98
sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast'
sc.render.fps=60
b.ops.object.empty_add();hub=b.context.object;hub.name='Cable'
def material(name,color,rough=.33,metal=.95,bump=0,emit=0):
    ma=b.data.materials.new(name);ma.use_nodes=True
    nd=ma.node_tree.nodes;li=ma.node_tree.links
    bs=nd.get('Principled BSDF');bs.inputs['Base Color'].default_value=(*color,1)
    bs.inputs['Metallic'].default_value=metal;bs.inputs['Roughness'].default_value=rough
    if bump:
        n=nd.new('ShaderNodeTexNoise');n.inputs['Scale'].default_value=260;n.inputs['Detail'].default_value=2.3
        v=nd.new('ShaderNodeTexCoord');li.new(v.outputs['Object'],n.inputs[0])
        t=nd.new('ShaderNodeBump');t.inputs['Strength'].default_value=bump;t.inputs['Distance'].default_value=.003
        li.new(n.outputs[0],t.inputs['Height']);li.new(t.outputs[0],bs.inputs['Normal'])
    if emit:
        bs.inputs['Emission Color'].default_value=(*color,1)
        bs.inputs['Emission Strength'].default_value=emit
    return ma
black=material('Rubber',(.009,.014,.024),.34,.10,.65)
steel=material('Steel',(.43,.48,.54),.23,.95,.15)
dark=material('Greys',(.14,.16,.17),.25,.84,.12)
copper=material('Copper',(.81,.31,.095),.28,.97,.18)
ivory=material('Resin',(.82,.76,.65),.23,.22)
tip=material('Light',(.19,.89,1),.18,.08,0,14)
cord=material('Jewel',(.025,.39,.69),.23,.5,0,.37)
cyan=material('Cyan',(.025,.61,.8),.19,.25,0,.88)
def part(obj,ma):
    obj.parent=hub;obj.data.materials.append(ma)
    return obj
def casing(xa,xb,r,ma,bv=.01):
    b.ops.mesh.primitive_cylinder_add(vertices=128,radius=r,depth=xb-xa,location=((xa+xb)/2,0,0),rotation=(0,m.pi/2,0))
    o=part(b.context.object,ma)
    if bv:
        mo=o.modifiers.new('Milled rim','BEVEL');mo.width=bv;mo.segments=4
    for p in o.data.polygons:p.use_smooth=len(p.vertices)==4
    return o
def filament(xa,xb,rad,phase,slope,width,ma,fan=0):
    d=b.data.curves.new('Helix','CURVE');d.dimensions='3D';d.bevel_depth=width;d.resolution_u=1;d.bevel_resolution=4;d.use_fill_caps=True
    s=d.splines.new('POLY');s.points.add(72)
    for i,p in enumerate(s.points):
        u=i/72;x=xa+u*(xb-xa);a=phase+slope*x
        z=rad+fan*(1-u)**2;p.co=(x,z*m.sin(a),z*m.cos(a),1)
    o=b.data.objects.new('Strand',d);b.context.collection.objects.link(o);part(o,ma)
    if fan:
        b.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,radius=width*.95,location=s.points[0].co.xyz)
        k=part(b.context.object,tip);k.scale.x=.35
casing(1.66,18,1.30,black,.058)
casing(1.58,1.73,1.16,dark)
casing(.18,1.70,.96,black,.020)
for i in range(32):
    filament(.10,1.88,1.039,2*m.pi*i/32,.31,.091,steel if i%7 else dark)
casing(.07,.20,.95,ivory,.012)
casing(-.77,.16,.865,copper,.028)
for i in range(8):
    casing(-.70+i*.026,-.695+i*.026,.866,dark,.002)
casing(-.82,-.7,.76,dark)
casing(-1.64,-.77,.58,black,.012)
for i in range(21):filament(-1.53,-.78,.642,2*m.pi*i/21,-.57,.087,steel)
casing(-1.92,-1.47,.56,steel,.025)
casing(-1.981,-1.85,.49,copper,.019)
casing(-2.01,-1.91,.384,black,.016)
random.seed(20)
for n,r in ((12,.287),(6,.152),(1,0)):
    for i in range(n):
        filament(-2.8-random.uniform(0,1.05),-1.96,r,2*m.pi*i/n,.42,.046,cord if i%4 else cyan,.12 if r else .001)
def track(o,target):o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
def lamp(name,loc,energy,color,size,width,target=(.4,0,0)):
    b.ops.object.light_add(type='AREA',location=loc);l=b.context.object;l.name=name;l.data.energy=energy;l.data.color=color
    l.data.shape='RECTANGLE';l.data.size=size;l.data.size_y=width;track(l,target);return l
main=lamp('Softbox',(-1,-5,5.6),840,(.83,.9,1),6,1)
lamp('Strip',(-5,4,2.1),1650,(.07,.6,1),7,.7,(-1,0,0))
lamp('Sunset',(3,3,3.8),1800,(1,.6,.25),5,.8,(3,0,-1))
lamp('Bounce',(-4.2,-4,-1.8),460,(.23,.55,.72),5,.28)
lamp('Hair',(2,1,-6),800,(.1,.38,1),5,.75)
lamp('Core',(-5,-1,2),80,(.3,.9,1),2,.5,(-2,0,1))
b.ops.object.camera_add();cam=b.context.object;sc.camera=cam;cam.data.lens=62
sc.frame_end=max(frames,2)
for i in range(frames):
    u=i/frames; t=(u*(.74 + u*(.78 - .52*u))) if frames>1 else .5
    main.location.x=1-4*t
    hub.rotation_euler=(.55*t,.55-.17*t,.12*(t-.5))
    # Camera moves towards the lit fibres in the last third.
    cam.location=(-10+1.6*t,-13.5+3*t,2.9-2*t)
    cam.data.lens=60+4*t
    track(cam,(-1.37-.49*t,0,.50+.22*t))
    for obj in [hub,cam,main]:
        for prop in ['location','rotation_euler']:obj.keyframe_insert(data_path=prop,frame=i+1)
    cam.data.keyframe_insert(data_path='lens',frame=i+1)
if frames>1:b.ops.wm.save_as_mainfile(filepath=str(out/'cable.blend'))
sc.frame_set(1)
for i in range(frames):
    dest=out/(str(i).zfill(3)+'.jpg')
    if dest.exists():continue
    sc.frame_set(i+1);sc.render.filepath=str(dest);b.ops.render.render(write_still=True)
