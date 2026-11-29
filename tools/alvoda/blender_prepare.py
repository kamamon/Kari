"""Blender 4.5+/5.x: import the real GLB with skin/actions, prepare authoring .blend.
blender -b --python blender_prepare.py -- --input ../models/alvoda_master.glb --output ../models/alvoda_master.blend
The GLB from build_alvoda.py remains the combat reference; re-exported animations require rebaking."""
import argparse,sys,json
from pathlib import Path
import bpy
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
p=argparse.ArgumentParser();p.add_argument('--input',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--render',type=Path);a=p.parse_args(args)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(a.input.resolve()))
scene=bpy.context.scene;scene.unit_settings.system='METRIC';scene.render.fps=60;scene.frame_start=0;scene.frame_end=216
arms=[o for o in scene.objects if o.type=='ARMATURE'];meshes=[o for o in scene.objects if o.type=='MESH']
assert len(arms)==1,(len(arms), 'Armature count');arm=arms[0];arm.name='Alvoda_Armature';arm.show_in_front=True
assert len(arm.data.bones)==67,len(arm.data.bones)
assert any(any(m.type=='ARMATURE' and m.object==arm for m in o.modifiers) for o in meshes)
for act in bpy.data.actions:act.use_fake_user=True
# Preserve imported skin topology and animation; no remesh that destroys weights.
for o in meshes:
 o.name='Alvoda_'+o.name
 for face in o.data.polygons:face.use_smooth=True
# Authoring metadata and reference collections. Do not scale the model; importer converts axes automatically.
arm['monsterId']='monster.alvoda';arm['unit']='metres';arm['source']='alvoda_master.glb';arm['bake_required_after_animation_edits']=True
for o in list(bpy.context.selected_objects):o.select_set(False)
arm.select_set(True);bpy.context.view_layer.objects.active=arm
for im in bpy.data.images:
 if im.source=='FILE' and not im.packed_file:
  try:im.pack()
  except RuntimeError:pass
scene.frame_set(0);a.output.parent.mkdir(parents=True,exist_ok=True);bpy.ops.wm.save_as_mainfile(filepath=str(a.output.resolve()))
print(json.dumps({'armatures':len(arms),'bones':len(arm.data.bones),'meshObjects':len(meshes),'actions':len(bpy.data.actions),'blend':str(a.output)},ensure_ascii=False))
# Optional rendered QA. Not executed unless explicitly requested.
if a.render:
 from mathutils import Vector
 bpy.ops.object.camera_add(location=(11,-10,7));cam=bpy.context.object;cam.rotation_euler=(Vector((0,0,0.7))-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.type='ORTHO';cam.data.ortho_scale=15;scene.camera=cam
 for loc,power,size in [((3,-5,8),2300,6),((-6,3,6),1300,7),((2,5,3),900,4)]:
  bpy.ops.object.light_add(type='AREA',location=loc);light=bpy.context.object;light.data.energy=power;light.data.shape='DISK';light.data.size=size;light.rotation_euler=(-light.location).to_track_quat('-Z','Y').to_euler()
 scene.render.engine='BLENDER_EEVEE_NEXT';scene.render.resolution_x=1600;scene.render.resolution_y=900;scene.render.resolution_percentage=100;scene.render.filepath=str(a.render.resolve());bpy.ops.render.render(write_still=True)
