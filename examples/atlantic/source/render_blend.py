"""Render an edited Blender file preserving the zero-based plate names."""
from pathlib import Path
import bpy
scene=bpy.context.scene
dst=Path(__file__).resolve().parents[1]/'frames'
for n in range(480):
    scene.frame_set(n+1)
    scene.render.filepath=str(dst/f'{n:03}.jpg')
    bpy.ops.render.render(write_still=True)
