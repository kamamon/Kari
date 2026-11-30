# Blender（bpy）で、Hi3D の 200 万三角形を減らす（形と UV を保つ。一度だけ使った道具。ビルドでは走らない）。
# 引数: 入力 GLB、出力 GLB、目標の三角形の数（2026-12-01 は 180000）。bpy の入った python3 で: python3 -c "import runpy,sys; sys.argv=['x', IN, OUT, '180000']; runpy.run_path('decimate_blender.py', run_name='__main__')"
import sys, bpy
src, dst, target = sys.argv[-3], sys.argv[-2], int(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src, merge_vertices=True)
obs = [o for o in bpy.context.scene.objects if o.type == 'MESH']
assert len(obs) == 1, obs
ob = obs[0]
me = ob.data
n0 = sum(len(p.vertices) - 2 for p in me.polygons)
print('import tris', n0, 'verts', len(me.vertices))
bpy.context.view_layer.objects.active = ob
ob.select_set(True)
mod = ob.modifiers.new('dec', 'DECIMATE')
mod.decimate_type = 'COLLAPSE'
mod.ratio = target / n0
mod.use_collapse_triangulate = True
bpy.ops.object.modifier_apply(modifier=mod.name)
me = ob.data
n1 = sum(len(p.vertices) - 2 for p in me.polygons)
print('decimated tris', n1, 'verts', len(me.vertices))
bpy.ops.export_scene.gltf(filepath=dst, export_format='GLB', use_selection=True, export_texcoords=True, export_normals=False, export_materials='NONE', export_yup=True, export_apply=True)
print('wrote', dst)
