"""Actual Blender mesh modeling of asymmetric mineral blades."""
import bpy,sys,json,math,random
from pathlib import Path
out=Path(sys.argv[sys.argv.index('--')+1]);bpy.ops.wm.read_factory_settings(use_empty=True);data=[]
for k in range(7):
 r=random.Random(901+k);n=5+k%3;verts=[];faces=[];angles=[i*2*math.pi/n+r.uniform(-.18,.18) for i in range(n)];rads=[r.uniform(.8,1.12) for i in range(n)]
 for z,rad in [(-.14,.72),(.12,1.),(.60,.69),(.86,.33)]:
  for i,a in enumerate(angles):verts.append((math.cos(a)*rad*rads[i]+.15*z,math.sin(a)*rad*rads[i]-.16*z,z+r.uniform(-.045,.045)))
 verts.append((.11+r.uniform(-.20,.20),-.15,1.));tip=len(verts)-1;faces.append(tuple(reversed(range(n))))
 for l in range(3):
  for i in range(n):faces.append((l*n+i,l*n+(i+1)%n,(l+1)*n+(i+1)%n,(l+1)*n+i))
 for i in range(n):faces.append((3*n+i,3*n+(i+1)%n,tip))
 mesh=bpy.data.meshes.new('CrystalCut'+str(k));mesh.from_pydata(verts,[],faces);mesh.update();obj=bpy.data.objects.new(mesh.name,mesh);bpy.context.collection.objects.link(obj);bpy.context.view_layer.objects.active=obj;obj.select_set(True)
 mod=obj.modifiers.new('Natural chipped bevel','BEVEL');mod.width=.024;mod.segments=1;mod.affect='EDGES';bpy.ops.object.modifier_apply(modifier=mod.name)
 m=obj.data;m.calc_loop_triangles();p=[];norm=[]
 for tri in m.loop_triangles:
  for i in tri.vertices:p.append(list(m.vertices[i].co));norm.append(list(tri.normal))
 data.append({'positions':p,'normals':norm});obj.select_set(False)
out.write_text(json.dumps(data,separators=(',',':')));print('BLENDER_CUTS',bpy.app.version_string,len(data),sum(len(x['positions'])//3 for x in data),flush=True)
