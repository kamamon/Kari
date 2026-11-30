"""アルヴォーダのモデル（GLB）を確かめ、無ければ作る（npm run alvoda:build。tools/alvoda/ensure.mjs から）。

  tools/out/alvoda/alvoda_game.glb                     作ったもの（控え。build_alvoda.py が変わっていなければ、作り直さない）
  → public/assets/models/monsters/alvoda_game.glb    ゲームが読むもの（リポジトリに入れない）

ChatGPT の ensure_assets.py（Pull Request #60）と同じ考え方（作る道具のハッシュで作り直す・技の動きの名前と長さを照合）に、
形の確かめ（関節 106・動き 41・三角形・頂点の重み）を足したもの（Claude。v0.89.0）。
v0.91.0 から、皮の形と絵は、原画に合わせて作り直したもの（art_model.py・art_textures.py・../sculptkit.py と、
Blender で焼いた陰 blender_ao.npz）。三角形は 191,098（V1 は 268,520）。
v0.100.0（D-210）から、体は、利用者が Hi3D で作ったモデル（hi3d_body.py・hi3d_rig.py と、art-source/monster/alvoda/hi3d/alvoda_hi3d.glb）。
三角形は 201,262（元の 199,956 と、口の中 1,306。v0.100.0 は口の中が暗い帯で 200,282）。v0.98.0 までの体は ALVODA_BODY=art。
"""
from pathlib import Path
import hashlib, json, os, shutil, struct, subprocess, sys
import numpy as np

P = Path(__file__).resolve().parent
ROOT = P.parent.parent
TARGET = ROOT / 'public/assets/models/monsters'
CACHE = ROOT / 'tools/out/alvoda'
JOINTS, CLIPS, TRIANGLES = 106, 41, 201262
SOURCES = [P / 'build_alvoda.py', P / 'art_model.py', P / 'art_textures.py', P.parent / 'sculptkit.py', P / 'blender_ao.npz',
           P / 'hi3d_rig.py', P / 'hi3d_body.py', ROOT / 'art-source/monster/alvoda/hi3d/alvoda_hi3d.glb']
KEY = hashlib.sha256(b''.join(p.read_bytes() for p in SOURCES)).hexdigest()


def validate(p, stamp):
    assert stamp.is_file() and stamp.read_text() == KEY
    b = p.read_bytes()
    magic, v, size = struct.unpack_from('<4sII', b)
    assert magic == b'glTF' and v == 2 and size == len(b)
    n = struct.unpack_from('<I', b, 12)[0]
    g = json.loads(b[20:20 + n])
    buf = memoryview(b)[28 + n:]
    assert len(g['skins'][0]['joints']) == JOINTS and len(g['animations']) == CLIPS, (len(g['skins'][0]['joints']), len(g['animations']))
    tris = 0
    for pr in g['meshes'][0]['primitives']:
        def acc(k):
            a = g['accessors'][k]
            w = g['bufferViews'][a['bufferView']]
            c = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
            return np.frombuffer(buf, dtype={5126: '<f4', 5123: '<u2', 5125: '<u4'}[a['componentType']], offset=w.get('byteOffset', 0) + a.get('byteOffset', 0), count=a['count'] * c).reshape(-1, c)
        at = pr['attributes']
        pos, w, j, f = acc(at['POSITION']), acc(at['WEIGHTS_0']), acc(at['JOINTS_0']), acc(pr['indices'])
        assert f.max() < len(pos) and j.max() < JOINTS and np.isfinite(pos).all() and np.isfinite(w).all() and (w >= 0).all() and np.max(abs(w.sum(1) - 1)) < 1e-5
        tris += len(f) // 3
    assert tris == TRIANGLES, tris
    return g


CACHE.mkdir(parents=True, exist_ok=True)
TARGET.mkdir(parents=True, exist_ok=True)
f = CACHE / 'alvoda_game.glb'
stamp = CACHE / 'source.sha256'
try:
    g = validate(f, stamp)
except Exception:
    subprocess.run([sys.executable, str(P / 'build_alvoda.py'), '--quality', 'game', '--out', str(CACHE)], check=True, env={**os.environ, 'OPENBLAS_NUM_THREADS': '1'})
    stamp.write_text(KEY)
    g = validate(f, stamp)
out = TARGET / f.name
if not out.exists() or out.stat().st_size != f.stat().st_size or out.stat().st_mtime < f.stat().st_mtime:
    shutil.copyfile(f, out)

# 戦闘データと、モデルの動きが合っているか（技の clip の名前と長さ）
clips = {a['name']: a['extras']['durationTicks'] for a in g['animations']}
act = ROOT / 'public/data/actions/alvoda.json'
acts = json.loads(act.read_text())['actions'] if act.exists() else []
bad = [(a['actionId'], a['clip'], a['durationTicks'], clips.get(a['clip'])) for a in acts if clips.get(a['clip']) != a['durationTicks']]
if bad and not os.environ.get('ALVODA_BAKE'):
    raise SystemExit('アルヴォーダの戦闘データが、モデルの動きと合いません（npm run alvoda:bake で作り直す）: ' + json.dumps(bad, ensure_ascii=False))
print('alvoda: ok', json.dumps({'triangles': TRIANGLES, 'joints': JOINTS, 'clips': CLIPS, 'bytes': out.stat().st_size, 'actions': len(acts)}), flush=True)
