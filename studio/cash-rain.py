"""MIDAS — native paper flutter stage. Geometry and animation editable in Blender."""
import bpy, math, sys, json, os, random, runpy
from pathlib import Path
from mathutils import Vector
from math import sin, cos, pi
cfg=json.loads(Path(sys.argv[sys.argv.index('--')+1]).read_text(encoding='utf-8-sig'))
out=Path(cfg['dir']);out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.name='MIDAS | Paper Fortune'
R=random.Random(int(cfg.get('seed',721633)))
S=cfg.get('samples',16)
frames=int(cfg['frames']);fps=int(cfg['fps'])
sc.frame_start=1;sc.frame_end=frames;sc.render.fps=fps
sc.unit_settings.system='METRIC';sc.unit_settings.scale_length=1
sc.render.resolution_x=int(cfg['width']);sc.render.resolution_y=int(cfg['height']);sc.render.resolution_percentage=100
sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGB';sc.render.image_settings.compression=11
sc.render.threads_mode='FIXED';sc.render.threads=4
mode=cfg.get('camera','push')
portrait=mode=='portrait'
modefast=cfg.get('fastEngine',sys.platform=='win32' and not cfg.get('still'))
sc.render.engine=next(e.identifier for e in sc.render.bl_rna.properties['engine'].enum_items if e.identifier.startswith('BLENDER_EEVEE')) if modefast else 'CYCLES'
if modefast:
    e=sc.eevee
    if hasattr(e,'taa_render_samples'):e.taa_render_samples=max(16,min(24,S+5))
    if hasattr(e,'use_shadows'):e.use_shadows=True
    if hasattr(e,'shadow_ray_count'):e.shadow_ray_count=2
    if hasattr(e,'shadow_step_count'):e.shadow_step_count=5
    if hasattr(e,'use_gtao'):e.use_gtao=True
    if hasattr(e,'gtao_distance'):e.gtao_distance=.15
else:
    sc.cycles.samples=max(S,34 if cfg.get('still') else 16)
    sc.cycles.use_denoising=bool(cfg.get('denoise',sys.platform=='win32'))
    if cfg.get('cyclesGPU',False):
        addon=bpy.context.preferences.addons.get('cycles')
        if not addon:raise RuntimeError('Cycles GPU not available')
        devices=addon.preferences; hw=False
        for api in ('OPTIX','CUDA','HIP','METAL','ONEAPI'):
            try:
                devices.compute_device_type=api;devices.refresh_devices()
                if not any(d.type==api for d in devices.devices):continue
                for d in devices.devices:d.use=(d.type==api)
                sc.cycles.device='GPU';sc['MIDAS_render_device']=api
                hw=True;break
            except (TypeError,RuntimeError):pass
        if not hw:raise RuntimeError('No supported GPU device found for the Cycles route')
    sc.cycles.max_bounces=5
    sc.cycles.diffuse_bounces=2
    sc.cycles.glossy_bounces=3
    sc.cycles.transmission_bounces=3
    sc.cycles.adaptive_threshold=.055 if cfg.get('still') else .09
    sc.cycles.use_light_tree=True
    sc.render.use_persistent_data=True
sc.render.use_motion_blur=not cfg.get('still',False) and (not modefast or cfg.get('realtimeBlur',False))
sc.render.motion_blur_shutter=.32
sc.view_settings.view_transform='AgX'
for l in ['AgX - Medium High Contrast','Medium High Contrast']:
    try: sc.view_settings.look=l;break
    except TypeError: pass
sc.view_settings.exposure=-.08

def col(name):
    t=bpy.data.collections.new(name); sc.collection.children.link(t);return t
setcol=col('01 · Vault set')
rig=col('02 · Camera and lighting')
rain=col('03 · Falling paper / editable keyframes')
landing=col('04 · Paper already on the ground')
def obj(name,data,col):
    o=bpy.data.objects.new(name,data);col.objects.link(o);return o
def aim(o,p):
    o.rotation_euler=(Vector(p)-o.location).to_track_quat('-Z','Y').to_euler()
def mat(name,color,rough=.35,metal=0):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*color,1)
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=m.diffuse_color;p.inputs['Roughness'].default_value=rough;p.inputs['Metallic'].default_value=metal
    return m
def mesh(name,verts,faces,where,mt=None):
    m=bpy.data.meshes.new(name);m.from_pydata(verts,[],faces);m.update()
    if mt:m.materials.append(mt)
    return obj(name,m,where)
def cube(name,center,extent,mt,bevel=.02):
    o=mesh(name,[(x*extent[0]/2,y*extent[1]/2,z*extent[2]/2)
      for z in (-1,1) for y in (-1,1) for x in (-1,1)],
      [(0,2,3,1),(4,5,7,6),(0,1,5,4),(2,6,7,3),(0,4,6,2),(1,3,7,5)],setcol,mt)
    o.location=center
    if bevel:
        b=o.modifiers.new('Machined softened edges','BEVEL');b.width=bevel;b.segments=3
    return o
def area(name,loc,to,power,color,size,other=None):
    d=bpy.data.lights.new(name,'AREA');d.energy=power;d.color=color
    if modefast and hasattr(d,'use_shadow') and (name.startswith('Fill') or name.startswith('Pool') or name.startswith('Black-wall')):
        d.use_shadow=False
    d.shape='RECTANGLE' if other else 'DISK';d.size=size
    if other:d.size_y=other
    o=obj(name,d,rig);o.location=loc;aim(o,to);return o
def lightbar(name,p,ex,c):
    m=mat(name,c,.35);bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Emission Color'].default_value=(*c,1);bs.inputs['Emission Strength'].default_value=2.3
    return cube(name,p,ex,m,.006)
w=bpy.data.worlds.new('Vault • dim blue green bounce');w.use_nodes=True;sc.world=w
w.node_tree.nodes.get('Background').inputs[0].default_value=(.084,.12,.143,1)
w.node_tree.nodes.get('Background').inputs[1].default_value=.13
ice=cfg.get('palette')=='ice'
area('Key | 240 cm silk',(-2.2,-3.3,3.8),(0,0,1.3),390,(.87,.94,1) if ice else (1,.83,.62),2.35,1.46)
area('Fill | soft booklight',(.34,-3.2,1.45),(0,-.04,1.48),91,(.74,.91,1),2.45)
area('Rim | warm gridded strip',(2.0,1.2,3.05),(0,0,1.23),710,(1,.53,.19) if not ice else (.67,.82,1),.68,2.4)
area('Edge | cool tungsten correction',(-1.7,.52,2.4),(0,0,1.33),230,(.48,.77,1),1.2,1.96)
area('Pool | overhead slit',(.12,1,3.8),(.2,1,.05),395,(.49,.77,.71),1.35)
area('Black-wall gradient',(0,1.60,1.9),(0,4.0,1.12),49,(.45,.63,.54),2.6,.65)
cement=mat('Vault | basalt microfinish',(.037,.045,.048),.39,.12)
p=cement.node_tree.nodes.get('Principled BSDF');N=cement.node_tree.nodes;L=cement.node_tree.links
co=N.new('ShaderNodeTexCoord');n=N.new('ShaderNodeTexNoise');n.inputs['Scale'].default_value=52;n.inputs['Detail'].default_value=2.5
L.new(co.outputs['Object'],n.inputs['Vector']);c=N.new('ShaderNodeValToRGB')
c.color_ramp.elements[0].color=(.013,.016,.018,1);c.color_ramp.elements[1].color=(.034,.042,.044,1)
c.color_ramp.elements[0].position=.22;c.color_ramp.elements[1].position=.72
L.new(n.outputs['Fac'],c.inputs[0]);L.new(c.outputs[0],p.inputs['Base Color'])
b=N.new('ShaderNodeBump');b.inputs['Strength'].default_value=.24;b.inputs['Distance'].default_value=.008;L.new(n.outputs['Fac'],b.inputs['Height']);L.new(b.outputs[0],p.inputs['Normal'])
cube('Basalt stage', (0,0,-.065),(16,19,.13),cement,.031)
wall=mat('Vault | zinc graphite',(.008,.013,.017),.58,.11)
panel=mat('Vault | oiled dark bronze',(.055,.041,.026),.27,.62)
cube('Back wall',(0,3.55,2),(15,.18,4.5),wall)
for j,x in enumerate((-4,-3.2,-2.46,2.35,3.03,3.8)):
    cube('Vault ribs %02d'%j,(x,3.40,2.0),(.051,.22,4.1),panel)
for j,(x,z) in enumerate(((-1.02,2.35),(1.08,1.86),(-2.2,1.06))):
    lightbar('Recessed bokeh strip %02d'%j,(x,3.34,z),(.018,.014,1.65 if j!=2 else .67),(.91,.42,.13) if j==1 else (.35,.52,.52))
if cfg.get('stageOnly',False):
    ink=mat('Proof paper',(.48,.62,.40),.61)
    o=cube('Proof ONLY', (0,0,.91),(.51,.28,1.82),wall)
else:
    ns=runpy.run_path(str(Path(__file__).with_name('mascot.py')))
    mascot=ns['build_mascot']()
    if not isinstance(mascot,bpy.types.Collection) or not any(o.type=='MESH' for o in mascot.all_objects):
        raise RuntimeError('No native mascot meshes produced')
    ink=ns['make_banknote']()
    sc['MIDAS_asset']='Native standing MIDAS mascot, USD-inspired fictional prop'
    sc['MIDAS_note_engine']='Deterministic wind trajectories, independently keyed rotations and deformable grids'

# A multicell note rather than a flat particle. The same template has a spring-like
# flex span, irregular edge waviness, and a tiny physical edge for reflected light.
def note(name,curl,where):
    nx,ny=9,5;vv=[];faces=[]
    uv=[(i/nx,j/ny) for j in range(ny+1) for i in range(nx+1)]
    for u,v in uv:
        x=(u-.5)*.156;y=(v-.5)*.066
        z=curl*(.69*((u-.5)**2-.07)+.22*sin(pi*u+v*pi*.6)+.19*(v-.5)*sin(2*pi*u))
        vv.append((x,y,z))
    for j in range(ny):
      for i in range(nx):
        a=j*(nx+1)+i;faces.append((a,a+1,a+nx+2,a+nx+1))
    o=mesh(name,vv,faces,where,ink)
    layer=o.data.uv_layers.new(name='Print UV')
    for f in o.data.polygons:
        f.use_smooth=True
        for li in f.loop_indices:layer.data[li].uv=uv[o.data.loops[li].vertex_index]
    return o,uv
density=float(cfg.get('density',1))
wind=float(cfg.get('wind',1))
notes=round(density*(38 if portrait else 52)*(1+frames/fps/2.5))
indices=list(range(notes));R.shuffle(indices)
for i in range(notes):
    o,uv=note('Tumbling prop %02d'%(i+1),R.uniform(-.041,.051),rain)
    o.shape_key_add(name='Basis')
    k=o.shape_key_add(name='Wind flex');k.slider_min=-1;k.slider_max=1
    phase=R.random()*2*pi
    for n,(u,v) in enumerate(uv):
        k.data[n].co.z+=.013*sin(pi*u+phase*.31)+.009*(v-.5)*cos(2*pi*u+phase)
    m=o.modifiers.new('Cotton paper edge · 0.19 mm','SOLIDIFY');m.thickness=.00019
    front=i%4==0
    side=1 if ((i//4 if front else i)%2) else -1
    if front:
        # Keep the face and held hands readable. Foreground papers remain on the sides.
        x=side*R.uniform(.22,.50) if portrait else side*R.uniform(.43,.92);y=R.uniform(-1.35,-.28);amp=R.uniform(.04,.19)
    elif i%3==0:
        x=side*R.uniform(.27,.72) if portrait else side*R.uniform(.39,1.0);y=R.uniform(.13,1.18);amp=R.uniform(.08,.24)
    else:
        x=R.uniform(-.72,.72) if portrait else R.uniform(-1.35,1.35);y=R.uniform(.62,2.7);amp=R.uniform(.08,.36)
    cycle=R.uniform(2.15,3.40);launch=-2.8+(frames/fps+2.92)*((indices[i]+R.random())/notes);speed=R.uniform(.65,1.4)
    ph2=R.uniform(-pi,pi);drift=R.uniform(-.25,.25)
    for f in range(0,frames+2):
        t=f/fps
        tt=min(t-launch,cycle); u=tt/cycle
        # Falls into frame from above, decelerates against air, then settles
        # on the floor without popping, teleporting or crossing through it.
        u2=max(0,min(1,u));rad=max(0,min(1,(u2-.86)/.14));settle=rad*rad*(3-2*rad)
        z=3.12*(1-(.82*u+.18*u2*u2))
        zz=(.09*sin(phase+2*pi*tt*1.6)+.02*cos(ph2+2*pi*tt*2.9))*(1-settle)
        xx=x+wind*(drift*u+amp*sin(phase+2*pi*tt*.52))
        if front:xx=side*max(.192 if portrait else .395,abs(xx))
        o.location=(xx,y+.16*cos(ph2+2*pi*tt*.62),max(.010+(i%9)*.0004,z+zz+.009))
        spin_t=min(t,launch+cycle)
        ra=.55+1.02*sin(phase+2*pi*spin_t*speed)
        rb=.36+1.10*cos(ph2+2*pi*spin_t*speed*.82)
        o.rotation_euler=(ra*(1-settle)+.032*sin(phase)*settle,
          rb*(1-settle)+.037*cos(ph2)*settle,ph2+spin_t*(1.9+speed)*side+.45*sin(2*pi*spin_t*.85+phase))
        k.value=min(.95,.46*wind)*sin(phase+spin_t*2*pi*speed*1.4)*(1-settle)
        o.keyframe_insert('location',frame=f,group='Air resistance and drift')
        o.keyframe_insert('rotation_euler',frame=f,group='Irregular tumble')
        k.keyframe_insert('value',frame=f,group='Paper bending')
for i in range(29):
    o,uv=note('Settled paper %02d'%(i+1),R.uniform(.010,.028),landing)
    d=R.uniform(.38,2.4);a=R.uniform(0,2*pi)
    o.location=(d*cos(a),d*sin(a),.008+.00034*i)
    o.rotation_euler=(R.uniform(-.065,.065),R.uniform(-.064,.064),a+R.uniform(-1.7,1.7))

# 9:16 two visual statements: planted full figure, then still hands and mask.
camd=bpy.data.cameras.new('Cinema gate 24x36')
cam=obj('Main camera',camd,rig);sc.camera=cam
camd.sensor_fit='VERTICAL';camd.sensor_height=24
camd.lens=64 if portrait else 42
camd.clip_start=.08;camd.clip_end=70
camd.dof.use_dof=True;camd.dof.aperture_fstop=3.6 if portrait else 4.7;camd.dof.aperture_blades=8
focus=obj('Focus | between glass and paper',None,rig);focus.location=(0,-.135,1.60 if portrait else 1.27)
camd.dof.focus_object=focus
for f,u in [(1,0),(frames,1)]:
    if mode=='locked': u=0
    if portrait:
        camp=(.39-.21*u,-2.50+.22*u,1.60+.044*u)
        target=(0,-.04,1.49+.036*u)
    else:
        camp=(.28-.37*u,-3.79+.29*u,1.08+.015*u)
        target=(0,.03,.905+.034*u)
    cam.location=camp;aim(cam,target);cam.keyframe_insert('location',frame=f);cam.keyframe_insert('rotation_euler',frame=f)
sc.frame_set(1)
sc.render.filepath='//frames/shot_'
for screen in bpy.data.screens:
  for a in screen.areas:
    if a.type=='VIEW_3D':a.spaces.active.region_3d.view_perspective='CAMERA'
bpy.ops.wm.save_as_mainfile(filepath=str(out/'scene.blend'),compress=True)
if not cfg.get('saveOnly'):
    if cfg.get('still'):
        sc.frame_set(max(1,round(frames*.51)))
        sc.render.filepath=str(out/'preview.png');bpy.ops.render.render(write_still=True)
    else:
        (out/'frames').mkdir(exist_ok=True)
        sc.render.filepath=str(out/'frames'/'shot_');bpy.ops.render.render(animation=True)
