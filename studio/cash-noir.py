"""MIDAS — native paper flutter stage. Geometry and animation editable in Blender."""
import bpy, math, sys, json, os, random, runpy
from pathlib import Path
from mathutils import Vector
from math import sin, cos, pi
cfg=json.loads(Path(sys.argv[sys.argv.index('--')+1]).read_text(encoding='utf-8-sig'))
out=Path(cfg['dir']);out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.name='MIDAS | Night Vault'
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
detail=mode=='detail'
close=portrait or detail
modefast=cfg.get('fastEngine',sys.platform=='win32' and not cfg.get('still'))
sc.render.engine=next(e.identifier for e in sc.render.bl_rna.properties['engine'].enum_items if e.identifier.startswith('BLENDER_EEVEE')) if modefast else 'CYCLES'
if modefast:
    e=sc.eevee
    if hasattr(e,'taa_render_samples'):e.taa_render_samples=max(12,min(18,S+1))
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
sc.view_settings.exposure=-.18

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
    if modefast and hasattr(d,'use_shadow') and (name.startswith(('A |','B |','D |','E |','Fill','Pool','Black-wall'))):
        d.use_shadow=False
    d.shape='RECTANGLE' if other else 'DISK';d.size=size
    if other:d.size_y=other
    o=obj(name,d,rig);o.location=loc;aim(o,to);return o
def lightbar(name,p,ex,c):
    m=mat(name,c,.35);bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Emission Color'].default_value=(*c,1);bs.inputs['Emission Strength'].default_value=2.3
    return cube(name,p,ex,m,.006)
# Nine Sixteen Vault — practicals, charcoal tonal scale and a hard amber rim.
w=bpy.data.worlds.new('Vault • dim lunar bounce');w.use_nodes=True;sc.world=w
w.node_tree.nodes.get('Background').inputs[0].default_value=(.044,.070,.103,1)
w.node_tree.nodes.get('Background').inputs[1].default_value=.095
ice=cfg.get('palette')=='ice'
warm=(1,.42,.13) if not ice else (.53,.73,1)
area('A | overhead gridded silk',(-1.68,-1.53,2.77),(0,0,1.43),208,(1,.78,.56),1.06,1.28)
area('B | narrow eyelight',(.43,-2.36,1.8),(0,-.10,1.62),24,(.83,.91,1),.21,.43)
area('C | copper edge',(.98,1.43,2.38),(0,0,1.32),510,warm,.36,1.7)
area('D | steel blue edge',(-.96,.28,2.08),(0,0,1.37),164,(.29,.49,1),.51,1.4)
area('E | rain / top falloff',(0,.8,4.2),(0,.7,1.16),390,(1,.64,.34),1.11,.98)
if not modefast:
    area('Fill | concrete bounce',(.06,-2.3,.5),(0,0,1.32),29,(.70,.81,.94),1.6,.83)
area('Black-wall gradient',(.78,.89,2.25),(.71,3.52,1.61),95,(.16,.33,.92),1.30,2.2)
area('Pool | directional shelf',(.0,2.53,3.53),(.09,3.58,.81),124,warm,.91,.33)

def surface(m,a,b,scale,dist):
    N=m.node_tree.nodes; L=m.node_tree.links; p=N.get('Principled BSDF')
    tex=N.new('ShaderNodeTexNoise');tex.inputs['Scale'].default_value=scale;tex.inputs['Detail'].default_value=3.0
    c=N.new('ShaderNodeValToRGB')
    c.color_ramp.elements[0].color=(*a,1);c.color_ramp.elements[1].color=(*b,1)
    L.new(tex.outputs['Fac'],c.inputs[0]);L.new(c.outputs[0],p.inputs['Base Color'])
    b=N.new('ShaderNodeBump');b.inputs['Strength'].default_value=.24;b.inputs['Distance'].default_value=dist
    L.new(tex.outputs['Fac'],b.inputs['Height']);L.new(b.outputs[0],p.inputs['Normal'])
    return m
con=surface(mat('Wet honed anthracite',(.023,.024,.027),.255,.27),(.012,.014,.017),(.036,.039,.045),147,.007)
wall=surface(mat('Blackened cast concrete',(.016,.022,.033),.51,.19),(.006,.009,.014),(.027,.033,.045),105,.012)
arc=surface(mat('Patinated cast brass',(.12,.054,.021),.38,.73),(.037,.017,.007),(.195,.096,.037),72,.006)
steel=surface(mat('Vault | brushed manganese',(.024,.031,.042),.38,.69),(.013,.019,.027),(.053,.065,.09),89,.008)
copper=mat('Vault | soft glow on aged copper',(.19,.084,.032),.33,.79)
cube('Dark studio floor', (0,0,-.075),(16,19,.15),con,.031)
cube('Vault enclosure',(0,4.24,2.28),(15,.20,4.76),wall)
cube('Vault ceiling', (0,2.8,4.61),(10,9,.25),steel,.02)

def annulus(name,x,y,z,inner,outer,depth,mt,lo=0,hi=2*pi,n=104):
    full=hi-lo>=2*pi-.001
    angles=[lo+(hi-lo)*i/n for i in range(n+(not full))]
    v=[(x+r*cos(a),y+d,z+r*sin(a)) for a in angles for r,d in ((inner,-depth/2),(outer,-depth/2),(inner,depth/2),(outer,depth/2))]
    f=[]
    for i in range(n):
        a=4*i;q=4*((i+1)%len(angles))
        for u,w in [(0,1),(1,3),(3,2),(2,0)]:
            f.append((a+u,a+w,q+w,q+u))
    if not full:f.extend([(0,2,3,1),tuple(len(v)-4+i for i in (0,1,3,2))])
    o=mesh(name,v,f,setcol,mt)
    for p in o.data.polygons:p.use_smooth=True
    b=o.modifiers.new('Machined edges','BEVEL');b.width=min(.016,depth*.23);b.segments=2
    o.modifiers.new('Planar normals','WEIGHTED_NORMAL')
    return o
cx,cz=.27,1.93
annulus('Vault door · massive face',cx,3.53,cz,.001,1.60,.16,steel)
annulus('Vault opening · nested lip',cx,3.33,cz,1.44,1.77,.29,steel)
annulus('Copper trim',cx,3.19,cz,1.42,1.465,.076,arc)
annulus('Beaded second band',cx,3.143,cz,1.75,1.79,.084,arc)
annulus('Three-quarter polished insert',cx,3.164,cz,1.478,1.521,.045,copper,.38,2.22,54)
for j in range(16):
    a=j*2*pi/16
    x=cx+1.605*cos(a);z=cz+1.605*sin(a)
    o=cube('Vault machined latch %02d'%j,(x,3.13,z),(.096,.168,.17),arc,.018)
    o.rotation_euler.y=pi/2-a
for side in [-1,1]:
    cube('Wing reveal '+str(side),(side*1.95,3.87,1.95),(.28,.65,3.8),steel,.054)
    cube('Wing rib '+str(side),(side*2.35,3.93,2.4),(.11,.39,4.4),arc,.025)
# Narrow practical windows; their geometric edges keep the glare local.
lightbar('Warm floor slit',(1.18,3.77,.087),(.77,.018,.024),(.83,.225,.043))
lightbar('Blue edge slot',(-1.91,3.32,2.37),(.022,.035,1.36),(.11,.38,.9))
lightbar('Amber edge slot',(1.86,3.42,2.48),(.016,.022,1.07),(.92,.24,.05))
if cfg.get('haze',True) and not modefast:
    mist=bpy.data.materials.new('Cold graphite haze · in rear of stage');mist.use_nodes=True
    n=mist.node_tree.nodes;n.clear();o=n.new('ShaderNodeOutputMaterial');v=n.new('ShaderNodeVolumeScatter')
    v.inputs['Color'].default_value=(.48,.61,.8,1);v.inputs['Density'].default_value=.004;v.inputs['Anisotropy'].default_value=.42
    mist.node_tree.links.new(v.outputs[0],o.inputs['Volume'])
    cube('Haze volume / never in front of face',(0,2.29,2.42),(6.4,3.90,4.8),mist,0)
if cfg.get('stageOnly',False):
    ink=mat('Proof paper',(.48,.62,.40),.61)
    o=cube('Proof ONLY', (0,0,.91),(.51,.28,1.82),wall)
else:
    ns=runpy.run_path(str(Path(__file__).with_name('mascot-noir.py')))
    mascot=ns['build_mascot']()
    if not isinstance(mascot,bpy.types.Collection) or not any(o.type=='MESH' for o in mascot.all_objects):
        raise RuntimeError('No native mascot meshes produced')
    ink=ns['make_banknote']()
    sc['MIDAS_asset']='Native standing MIDAS mascot, USD-inspired fictional prop'
    sc['MIDAS_note_engine']='Depth-layered 3D banknotes with separately tracked fall, gusts, two bend modes and floor settlement'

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
dur=frames/fps
notes=round(density*(134 if close else 154)*(1+dur/3.15))
indices=list(range(notes));R.shuffle(indices)
floorNotes=104 if not close else 40
for i in range(notes):
    o,uv=note('Silk paper / aerial %03d'%(i+1),R.uniform(-.054,.069),rain)
    o.shape_key_add(name='Basis')
    k=o.shape_key_add(name='Air load');k.slider_min=-1;k.slider_max=1
    k2=o.shape_key_add(name='Reverse edge curl');k2.slider_min=-1;k2.slider_max=1
    phase=R.random()*2*pi
    for n,(u,v) in enumerate(uv):
        k.data[n].co.z+=.023*sin(pi*u+phase*.31)+.013*(v-.5)*cos(2*pi*u+phase)
        k2.data[n].co.z+=.018*cos(pi*v+.8)+.012*sin(pi*(u+v)*1.72)
    if i%4==0:
        m=o.modifiers.new('Cotton paper edge · 0.19 mm','SOLIDIFY');m.thickness=.00019
    layer=i%12
    front=layer<3
    wing=3<=layer<6
    side=1 if (i//12+i)%2 else -1
    # Stage in three spatial depths, with foreground wing shutters and a back curtain.
    if front:
        y=R.uniform(-1.60,-.41) if close else R.uniform(-2.10,-.44)
        x=side*R.uniform(.115,.355) if close else side*R.uniform(.40,1.12)
        amp=R.uniform(.085,.245)
    elif wing:
        y=R.uniform(-.14,.67)
        x=side*R.uniform(.28,.80) if close else side*R.uniform(.39,1.13)
        amp=R.uniform(.11,.29)
    else:
        y=R.uniform(.62,3.20)
        x=R.uniform(-.88,.88) if close else R.uniform(-1.41,1.41)
        amp=R.uniform(.13,.41)
    cycle=R.uniform(2.42,3.84)
    launch=-3.64+(dur+3.82)*((indices[i]+R.random())/notes)
    speed=R.uniform(.68,1.86);ph2=R.uniform(-pi,pi);drift=R.uniform(-.31,.31)
    o['MIDAS_depth']='foreground' if front else 'wings' if wing else 'behind'
    # Sample curves four times per second or faster; Blender interpolates subframes
    # for real high-speed paper motion, not flipbook duplicates.
    for f in [*range(-1,frames+3,2),frames+3]:
        t=f/fps
        tt=min(t-launch,cycle); u=tt/cycle
        u2=max(0,min(1,u));rad=max(0,min(1,(u2-.85)/.15));settle=rad*rad*(3-2*rad)
        z=3.43*(1-(.77*u+.23*u2*u2))
        zz=(.115*sin(phase+2*pi*tt*1.49)+.025*cos(ph2+2*pi*tt*2.96))*(1-settle)
        gust=.1*cos((t*.84-y*.35)*2*pi)+.046*sin(t*4.25+y*2.5)
        xx=x+wind*(drift*u+amp*sin(phase+2*pi*tt*.48)+gust*(1-settle))
        if front:
            # Protect facial composition with an off-axis cone. Accounting for the
            # camera's angle avoids passing a sheet over the two prop bills.
            if close:
                plane=(-.61/1.49 if detail else .40/2.39)*abs(y+.03)
                clearance=.077 if detail else .105
                xx=plane+side*max(clearance,abs(xx))
            else:
                xx=side*max(.325+abs(y)*.11,abs(xx))
        elif wing:
            xx=side*max(.29,abs(xx))
        o.location=(xx,y+.145*cos(ph2+2*pi*tt*.58),max(.009+(i%13)*.00031,z+zz+.008))
        spin_t=min(t,launch+cycle)
        ra=.81+1.17*sin(phase+2*pi*spin_t*speed)
        rb=.32+1.10*cos(ph2+2*pi*spin_t*speed*.79)
        o.rotation_euler=(ra*(1-settle)+.027*sin(phase)*settle,
          rb*(1-settle)+.033*cos(ph2)*settle,ph2+spin_t*(1.9+speed)*side+.45*sin(2*pi*spin_t*.85+phase))
        k.value=min(.92,.54*wind)*sin(phase+spin_t*2*pi*speed*1.47)*(1-settle)
        k2.value=.53*cos(ph2+spin_t*2*pi*speed*.82)*(1-settle)
        o.keyframe_insert('location',frame=f,group='Gravity, gust and drag')
        o.keyframe_insert('rotation_euler',frame=f,group='Six-axis flutter')
        for q in (k,k2):q.keyframe_insert('value',frame=f,group='Paper elastic flutter')
for i in range(floorNotes):
    o,uv=note('Cash drifts / settled %03d'%(i+1),R.uniform(.005,.031),landing)
    d=R.uniform(.36,2.75);a=R.uniform(0,2*pi)
    o.location=(d*cos(a),d*sin(a),.007+(i%19)*.00035)
    o.rotation_euler=(R.uniform(-.065,.065),R.uniform(-.064,.064),a+R.uniform(-2,2))
sc['MIDAS_aerial_paper_count']=notes
sc['MIDAS_floor_paper_count']=floorNotes

# Hero wide -> deliberate paper wipe / fabric & hands -> final push into the mask.
camd=bpy.data.cameras.new('MIDAS / 9:16 gate')
cam=obj('Commissioned dolly',camd,rig);sc.camera=cam
camd.sensor_fit='VERTICAL';camd.sensor_height=24
camd.lens=83 if detail else 72 if portrait else 42
camd.clip_start=.08;camd.clip_end=65
camd.dof.use_dof=True;camd.dof.aperture_fstop=3.27 if close else 4.65
camd.dof.aperture_blades=9
focus=obj('Focus | tangible portrait',None,rig)
focus.location=(0,-.24,1.36) if detail else (0,-.155,1.62 if portrait else 1.24)
camd.dof.focus_object=focus
for f,u in [(1,0),(max(2,round(frames*.51)),.52),(frames,1)]:
    if mode=='locked': u=0
    if detail:
        camp=(-.74+.225*u,-1.51-.16*u,1.50+.06*u)
        target=(-.005,-.17,1.391+.055*u)
    elif portrait:
        camp=(.56-.30*u,-2.53+.25*u,1.515+.052*u)
        target=(0,-.03,1.53+.018*u)
    else:
        camp=(-.67+.88*u,-4.18+.31*u,.94+.15*u)
        target=(.012,.03,.910)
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
