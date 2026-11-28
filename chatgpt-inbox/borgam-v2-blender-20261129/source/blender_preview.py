"""Load actual game GLB in Blender; preserve armature/actions, render on studio stage."""
import bpy,sys,math,json,os
from pathlib import Path
from mathutils import Vector
p=Path(sys.argv[sys.argv.index('--')+1]);out=Path(sys.argv[sys.argv.index('--')+2]);out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene;sc.render.fps=60
bpy.ops.import_scene.gltf(filepath=str(p.resolve()))
mesh=[o for o in sc.objects if o.type=='MESH'];rig=[o for o in sc.objects if o.type=='ARMATURE'];assert mesh and rig
act=next((a for a in bpy.data.actions if 'bg_roar' in a.name),None)
for o in rig:
 if o.animation_data and act:
  for t in o.animation_data.nla_tracks:t.mute=True
  o.animation_data.action=act
  if hasattr(act,'slots') and len(act.slots):
   try:o.animation_data.action_slot=act.slots[0]
   except Exception:pass
sc.frame_set(int((act.frame_range[0] if act else 0)+57))
bpy.context.view_layer.update()
# Bounds of the posed mesh, not the armature's undeformed bounding box.
def sample_points():
 dep=bpy.context.evaluated_depsgraph_get();arr=[]
 for o in mesh:
  ev=o.evaluated_get(dep);m=ev.to_mesh();step=max(1,len(m.vertices)//25000);mat=ev.matrix_world.copy()
  arr.extend(mat@m.vertices[i].co for i in range(0,len(m.vertices),step));ev.to_mesh_clear()
 return arr
pts=sample_points();lo=Vector(tuple(min(p[i] for p in pts) for i in range(3)));hi=Vector(tuple(max(p[i] for p in pts) for i in range(3)));center=(lo+hi)*.5;floor=lo.z-.025
# Save the actual rigged editable model before adding studio-only objects.
bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str((out/'borgam_v2.blend').resolve()),compress=True)
sc.render.engine='CYCLES';sc.cycles.device='CPU';sc.cycles.samples=12;sc.cycles.use_denoising=True;sc.cycles.max_bounces=6;sc.cycles.transparent_max_bounces=12;sc.cycles.transmission_bounces=4;sc.render.threads_mode='FIXED';sc.render.threads=4
sc.world=bpy.data.worlds.new('Neutral studio');sc.world.use_nodes=True;sc.world.node_tree.nodes['Background'].inputs[0].default_value=(.28,.31,.36,1);sc.world.node_tree.nodes['Background'].inputs[1].default_value=.38
sc.view_settings.view_transform='AgX';sc.view_settings.exposure=.65
bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,floor));ground=bpy.context.object;ground.name='Preview studio floor';mat=bpy.data.materials.new('Slate studio');mat.diffuse_color=(.115,.13,.145,1);mat.use_nodes=True;bs=mat.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(.115,.13,.145,1);bs.inputs['Roughness'].default_value=.82;ground.data.materials.append(mat)
def area(name,loc,target,power,size,color):
 d=bpy.data.lights.new(name,'AREA');d.energy=power;d.shape='DISK';d.size=size;d.color=color;o=bpy.data.objects.new(name,d);sc.collection.objects.link(o);o.location=loc;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
area('Warm key',(2,-7,8),center,2500,5,(1,.85,.65));area('Soft front fill',(-6,-5,4),center,1650,5,(.72,.82,1));area('Back rim',(0,5,7),center,3000,4,(.8,.9,1));area('Side rim',(6,1,5),center,1500,3,(1,.75,.42))
d=bpy.data.cameras.new('Model review');cam=bpy.data.objects.new('Model review',d);sc.collection.objects.link(cam);sc.camera=cam;d.type='ORTHO';sc.render.image_settings.file_format='PNG';sc.render.resolution_percentage=100
# The camera is the only difference between the full and detailed preview.
def render(name,target,direction,w,h,scale=None):
 target=Vector(target);direction=Vector(direction).normalized();cam.location=target+direction*20;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();sc.render.resolution_x=w;sc.render.resolution_y=h
 if scale is None:
  m=cam.rotation_euler.to_matrix();r=m@Vector((1,0,0));u=m@Vector((0,1,0));delta=[p-target for p in pts];scale=1.11*max(2*max(abs(p.dot(r)) for p in delta),2*max(abs(p.dot(u)) for p in delta)*w/h)
 d.ortho_scale=scale;sc.render.filepath=str((out/(name+'.png')).resolve());bpy.ops.render.render(write_still=True)
render('borgam_v2_full',center,(.72,-1,.15),1440,960)
head=next((o.matrix_world@o.pose.bones['head'].head for o in rig if 'head' in o.pose.bones),Vector((0,-2.4,2.8)))
render('borgam_v2_face',head+Vector((0,-.30,.08)),(.48,-1,.08),1120,960,3.15)
report={'blender':bpy.app.version_string,'input':p.name,'bones':[len(o.data.bones) for o in rig],'actions':len(bpy.data.actions),'pose':act.name if act else 'bind','mesh_objects':len(mesh),'triangles':sum(len(o.data.polygons) for o in mesh),'bounds':list(hi-lo),'actual_glb_render':True}
(out/'blender_report.json').write_text(json.dumps(report,indent=2));print('BLENDER_PREVIEW_OK',json.dumps(report),flush=True)
