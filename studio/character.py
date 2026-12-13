"""MIDAS · create an editable, isolated lookdev rig from a production asset.
Only used by the local worker. Input is a generated, validated scene.blend.
"""
import json, math, sys
from pathlib import Path
import bpy
from mathutils import Vector

cfg = json.loads(Path(sys.argv[sys.argv.index('--') + 1]).read_text(encoding='utf-8'))
stage = Path(cfg['dir'])
is_mascot = bool(cfg.get('mascot'))
asset = 'MASCOT' if is_mascot else 'HEROINE'
lighting, framing = cfg['lighting'], cfg['framing']
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.name = 'MIDAS · Character lab'
# Append only the named collection. Never link the field, its world, cameras,
# composite or script text; the isolated .blend must survive moving to another PC.
if is_mascot and not cfg.get('source'):
    import runpy
    builder = 'mascot-noir.py' if cfg.get('cashStyle') == 'vault' else 'mascot.py'
    cast = runpy.run_path(str(Path(__file__).with_name(builder)))['build_mascot']()
    mode = 'generated'
else:
    with bpy.data.libraries.load(str(cfg['source']), link=False) as (available, keep):
        if asset in available.collections:
            keep.collections = [asset]
            mode = 'collection'
        elif not is_mascot:
            keep.objects = list(available.objects)
            mode = 'tags'
        else:
            raise RuntimeError('No MASCOT collection in this Blender scene')
    if mode == 'collection':
        cast = keep.collections[0]
        for obj in list(cast.all_objects):
            if obj.type in {'LIGHT','CAMERA','SPEAKER'}:
                bpy.data.objects.remove(obj, do_unlink=True)
    else:
        cast = bpy.data.collections.new(asset)
        for obj in keep.objects:
            if obj and obj.get('midas_character') and obj.type not in {'LIGHT','CAMERA','SPEAKER'}:
                cast.objects.link(obj)
if not any(o.type in {'MESH','CURVE','CURVES','SURFACE','FONT'} for o in cast.all_objects):
    raise RuntimeError('No HEROINE collection or tagged character in this shot. Omit sourceJobId to build the studio model.')
if cast.name not in sc.collection.children:
    sc.collection.children.link(cast)
cast.hide_render = False
cast.hide_viewport = False
bpy.ops.outliner.orphans_purge(do_recursive=True)
sc.frame_start = 1
sc.frame_end = max(1, cfg['frames'])
sc.render.fps = cfg['fps']
sc.frame_set(cfg.get("sourceFrame",1))
sc.unit_settings.system = "METRIC"
sc.unit_settings.scale_length = 1 if is_mascot else 0.1
bpy.context.view_layer.update()
rig = bpy.data.collections.new('STUDIO · Cameras and light')
sc.collection.children.link(rig)
def rig_object(name, data=None):
    obj = bpy.data.objects.new(name, data)
    rig.objects.link(obj)
    return obj

# Truly light painted surfaces without flattening the original hand-authored
# pigment shader. Keep its emission connected as input A (factor zero = raw).
mix = {'artwork':0., 'studio':.18, 'sunset':.36}[lighting]
adapted = 0
for mat in {m for obj in cast.all_objects for m in getattr(obj.data,'materials',[]) if m and m.use_nodes}:
    if is_mascot:
        continue
    tree = mat.node_tree
    output = next((n for n in tree.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output),None)
    if not output or not output.inputs[0].is_linked:
        continue
    base = output.inputs[0].links[0].from_node
    if base.type != 'EMISSION' or not mix:
        continue
    diffuse = tree.nodes.new('ShaderNodeBsdfDiffuse')
    diffuse.label = 'Pigment · diffuse'
    diffuse.location = (base.location.x, base.location.y-200)
    if base.inputs[0].is_linked:
        tree.links.new(base.inputs[0].links[0].from_socket, diffuse.inputs[0])
    else:
        diffuse.inputs[0].default_value = base.inputs[0].default_value
    amount = tree.nodes.new('ShaderNodeMixShader')
    amount.label = 'Studio light · 0 = original wash'
    amount.location = (base.location.x+220, base.location.y)
    amount.inputs[0].default_value = mix
    output.location = (base.location.x+460,base.location.y)
    tree.links.new(base.outputs[0],amount.inputs[1])
    tree.links.new(diffuse.outputs[0],amount.inputs[2])
    tree.links.new(amount.outputs[0],output.inputs[0])
    adapted += 1

sc.world = bpy.data.worlds.new('Studio · warm chalk' if lighting=='sunset' else 'Studio · oyster')
sc.world.color = (.76,.57,.40) if lighting=='sunset' else (.57,.62,.65)
sc.view_settings.view_transform = 'Standard'
sc.render.engine = 'CYCLES'
sc.cycles.samples = 8 if mix else 5
sc.cycles.max_bounces = 0
sc.cycles.use_denoising = False
sc.cycles.use_adaptive_sampling = False
sc.cycles.use_light_tree = False
if is_mascot:
    sc.world.use_nodes = True
    sky = sc.world.node_tree.nodes.get('Background')
    sky.inputs[0].default_value = (.31,.24,.18,1) if lighting == 'sunset' else (.27,.33,.41,1)
    sky.inputs[1].default_value = .86
    sc.view_settings.view_transform = 'AgX'
    sc.cycles.samples = 16
    sc.cycles.max_bounces = 5
    sc.cycles.use_denoising = sys.platform == 'win32'
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = .08
    sc.cycles.use_light_tree = True
sc.render.resolution_x = cfg['width']
sc.render.resolution_y = cfg['height']
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGB'
sc.render.image_settings.compression = 12
sc.render.use_persistent_data = True
sc.render.threads_mode = 'FIXED'
sc.render.threads = 4
# Artist convention: -Y front, face centred on (0,0,0), 1 unit = decimetre.
# Keep identical scale & eye-line for every angle, including profile and rear.
if framing == 'figure':
    corners = [o.matrix_world @ Vector(v) for o in cast.all_objects
               if o.type in {'MESH','CURVE','SURFACE'} and not o.hide_render for v in o.bound_box]
    if not corners:
        raise RuntimeError('No visible body geometry')
    bottom, top = min(p.z for p in corners), max(p.z for p in corners)
    radius = max(math.hypot(p.x,p.y) for p in corners)
    centre_z = (bottom+top)/2
    height = 1.10*max(top-bottom,2*radius*cfg['height']/cfg['width'],1)
elif is_mascot:
    centre_z,height = {'portrait':(1.564,.631),'bust':(1.408,.995)}[framing]
else:
    centre_z,height = {'portrait':(-.54,5.25),'bust':(-1.6,8.35)}[framing]
target = Vector((0,0,centre_z))
def aim(obj, vec):
    obj.rotation_euler = (-Vector(vec)).to_track_quat('-Z','Y').to_euler()
holder = rig_object('Light rig · choose camera in Copy Rotation')
holder.location = target
def lamp(name, direction, energy, color):
    data = bpy.data.lights.new(name,'SUN')
    data.energy, data.color, data.angle = energy, color, .073
    if is_mascot:
        data.angle = .40
        data.energy *= .94
    obj = rig_object(name,data)
    obj.parent = holder
    obj.location = Vector(direction)*height*1.25
    aim(obj,direction)

warm = lighting == 'sunset'
lamp('01 · Key',(-.96,-.66,.35) if warm else (-.72,-1,.85),4.8 if warm else 3.2,(1,.57,.27) if warm else (1,.94,.87))
lamp('02 · Sky',(.75,-.72,.24),1.25 if warm else 1.6,(.47,.65,1) if warm else (.75,.86,1))
lamp('03 · Kicker',(.84,.72,.44),5.2 if warm else 2.8,(1,.65,.31) if warm else (1,.93,.87))

views = [(0,'Front'),(45,'Three-quarter'),(90,'Profile'),(180,'Back')]
if cfg['turntable']:
    views.insert(3,(135,'Rear three-quarter'))
cameras = []
for angle, name in views:
    camdata = bpy.data.cameras.new(name)
    camdata.type = 'ORTHO'
    camdata.sensor_fit = 'VERTICAL'
    camdata.ortho_scale = height
    camdata.clip_end = max(200.,height*6.)
    cam = rig_object('%03d · %s'%(angle,name),camdata)
    a = math.radians(angle)
    offset = Vector((math.sin(a),-math.cos(a),0))*height*2.7
    cam.location = target+offset
    aim(cam,offset)
    cameras.append(cam)
# During rendering, aim the lighting rig at each view. In Blender, change the
# Copy Rotation target to match whichever camera is being edited.
constraint = holder.constraints.new('COPY_ROTATION')
constraint.target = cameras[0]
constraint.use_x = False
constraint.use_y = False
sc.camera = cameras[0]
sc.render.filepath = '//Render/character_'
sc['MIDAS_character'] = asset
if is_mascot:
    sc['MIDAS_mascot_variant'] = 'vault' if cfg.get('cashStyle') == 'vault' else 'studio'
sc['MIDAS_framing'] = framing
sc['MIDAS_lighting'] = lighting
sc['MIDAS_studio_mix'] = 0 if is_mascot else mix
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == 'VIEW_3D':
            area.spaces.active.region_3d.view_perspective = 'CAMERA'
            area.spaces.active.overlay.show_overlays = False
            area.spaces.active.shading.color_type = 'MATERIAL' if is_mascot else 'VERTEX'
            area.spaces.active.shading.light = 'STUDIO' if is_mascot else 'FLAT'
if any(im.source=='FILE' and im.filepath and not im.packed_file for im in bpy.data.images):
    bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(stage/'character.blend'),compress=True)
report = {'collection':cast.name,'isolation':mode,'objects':len(cast.all_objects),
          'meshes':sum(o.type=='MESH' for o in cast.all_objects),'framing':framing,
          'orthoScale':round(height,5),'lighting':lighting,'relitMaterials':adapted,
          'cameraType':'ORTHO','frame':sc.frame_current,'fps':sc.render.fps,'views':[]}
for i, ((angle,name),cam) in enumerate(zip(views,cameras)):
    print('MIDAS_VIEW: %d'%(i+1),flush=True)
    sc.camera = cam
    constraint.target = cam
    fn = 'view-%02d.png'%(angle//45)
    sc.render.filepath = str(stage/fn)
    bpy.ops.render.render(write_still=True)
    report['views'].append({'file':fn,'angle':angle,'name':name,'camera':cam.name})
(stage/'Work'/'model.json').write_text(json.dumps(report,ensure_ascii=False),encoding='utf-8')
