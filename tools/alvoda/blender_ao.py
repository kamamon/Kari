"""アルヴォーダ: Blender（Cycles）で、陰（アンビエントオクルージョン）を頂点へ焼く（Kari / Claude。v0.91.0）。

  python3 tools/alvoda/blender_ao.py        （bpy の入った python3 で。作業環境では、システムの python3）

することは 3 つ:
  1. build_alvoda.py で、陰を掛けていないモデルと、頂点の並び（位置）を作る（tools/out/alvoda/ao/）
  2. Blender へ読み込み、地面を置いて、Cycles の AO を頂点の色へ焼く（静止の姿）
  3. モデルの頂点の並びへ写して、tools/alvoda/blender_ao.npz（頂点ごとに 0〜255）へ書く

build_alvoda.py は、この npz があり、頂点の数が合えば、頂点の色へ掛ける。**形（art_model.py）を変えたら、焼き直す**。
CI では Blender を使わない（焼いた結果を、リポジトリへ入れてある。ボルガムの blender_crystal.json と同じ考え方）。
"""
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

P = Path(__file__).resolve().parent
ROOT = P.parent.parent
WORK = ROOT / 'tools/out/alvoda/ao'
SAMPLES = int(os.environ.get('AO_SAMPLES', '48'))
DIST = 1.2          # 陰を探す距離（m）


def main():
    import bpy
    from mathutils import kdtree
    WORK.mkdir(parents=True, exist_ok=True)
    venv = ROOT / 'tools/out/spinegale-venv/bin/python'
    py = str(venv) if venv.is_file() else sys.executable
    subprocess.run([py, str(P / 'build_alvoda.py'), '--quality', 'game', '--out', str(WORK)], check=True,
                   env={**os.environ, 'ALVODA_NO_AO': '1', 'ALVODA_DUMP': str(WORK / 'verts.npy'), 'OPENBLAS_NUM_THREADS': '1'})
    verts = np.load(WORK / 'verts.npy')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(WORK / 'alvoda_game.glb'))
    sc = bpy.context.scene
    ob = next(o for o in sc.objects if o.type == 'MESH')
    for m in list(ob.modifiers):
        ob.modifiers.remove(m)                      # 静止の姿で焼く
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, -0.01))
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = SAMPLES
    sc.cycles.device = 'CPU'
    world = bpy.data.worlds.new('w')
    sc.world = world
    world.light_settings.distance = DIST
    me = ob.data
    for a in list(me.color_attributes):
        me.color_attributes.remove(a)
    attr = me.color_attributes.new('ao', 'FLOAT_COLOR', 'POINT')
    me.color_attributes.active_color = attr
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    sc.render.bake.target = 'VERTEX_COLORS'
    bpy.ops.object.bake(type='AO')
    col = np.zeros(len(me.vertices) * 4, np.float32)
    attr.data.foreach_get('color', col)
    ao_b = col.reshape(-1, 4)[:, 0]
    co = np.zeros(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    mw = np.array(ob.matrix_world)
    co = co @ mw[:3, :3].T + mw[:3, 3]
    gl = np.stack([co[:, 0], co[:, 2], -co[:, 1]], -1)          # Blender（Z 上）→ glTF（Y 上）
    kd = kdtree.KDTree(len(gl))
    for i, p in enumerate(gl):
        kd.insert(p, i)
    kd.balance()
    out = np.zeros(len(verts), np.float32)
    worst = 0.
    for i, p in enumerate(verts):
        near = kd.find_range(p, 1e-4)
        if near:
            out[i] = float(np.mean([ao_b[k] for _, k, _ in near]))
        else:
            _, k, d = kd.find(p)
            out[i] = ao_b[k]
            worst = max(worst, d)
    np.savez_compressed(P / 'blender_ao.npz', ao=np.uint8(np.clip(out * 255 + .5, 0, 255)))
    print(f'verts {len(verts)} / blender {len(gl)}  ao mean {out.mean():.3f} min {out.min():.3f}  worst match {worst:.5f} m')


if __name__ == '__main__':
    main()
