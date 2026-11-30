"""ボルガムのモデル（GLB）を確かめ、無ければ作る（npm run borgam:build。tools/borgam/ensure.mjs から）。

  tools/out/borgam/borgam_game.glb                     作ったもの（控え。道具と絵が変わっていなければ、作り直さない）
  → public/assets/models/monsters/borgam_game.glb    ゲームが読むもの（リポジトリに入れない）
  tools/out/borgam/borgam_hi3d.glb                     Hi3D の体（v0.104.0。上の骨と動きに、利用者の Hi3D のモデルを付けたもの。hi3d_build.py）
  → public/assets/models/monsters/borgam_hi3d.glb    ゲームが読むもの（リポジトリに入れない。読めなければ、上の体）

作った後で、戦闘データ（public/data/actions/borgam.json。npm run borgam:bake の出力）の技が、モデルの動きと同じ名前・同じ長さかを確かめる。
"""
from pathlib import Path
import json, os, shutil, struct, subprocess, sys
import numpy as np

P = Path(__file__).parent
ROOT = P.parent.parent
TARGET = ROOT / 'public/assets/models/monsters'
CACHE = ROOT / 'tools/out/borgam'
JOINTS, CLIPS, TRIANGLES = 92, 49, 372178
sys.path.insert(0, str(P))
from build_borgam import digest  # noqa: E402

KEY = digest()


def parse(p):
    b = p.read_bytes()
    magic, v, size = struct.unpack_from('<4sII', b)
    assert magic == b'glTF' and v == 2 and size == len(b)
    n = struct.unpack_from('<I', b, 12)[0]
    return json.loads(b[20:20 + n]), memoryview(b)[28 + n:]


def validate(p):
    g, b = parse(p)
    ex = g['extras']
    assert ex['sourceSha256'] == KEY and ex['quality'] == 'game' and ex['monsterId'] == 'monster.borgam'
    assert len(g['skins'][0]['joints']) == JOINTS and len(g['animations']) == CLIPS, (len(g['skins'][0]['joints']), len(g['animations']))
    tris = 0
    for pr in g['meshes'][0]['primitives']:
        def acc(k):
            a = g['accessors'][k]
            v = g['bufferViews'][a['bufferView']]
            n = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
            return np.frombuffer(b, dtype={5126: '<f4', 5123: '<u2', 5125: '<u4'}[a['componentType']], offset=v.get('byteOffset', 0) + a.get('byteOffset', 0), count=a['count'] * n).reshape(-1, n)
        at = pr['attributes']
        pos, w, j, f = acc(at['POSITION']), acc(at['WEIGHTS_0']), acc(at['JOINTS_0']), acc(pr['indices'])
        assert f.max() < len(pos) and j.max() < JOINTS and np.isfinite(pos).all() and np.isfinite(w).all() and (w >= 0).all() and np.max(abs(w.sum(1) - 1)) < 1e-5
        tris += len(f) // 3
    assert tris == TRIANGLES, tris
    return g


CACHE.mkdir(parents=True, exist_ok=True)
TARGET.mkdir(parents=True, exist_ok=True)
f = CACHE / 'borgam_game.glb'
try:
    g = validate(f)
except Exception:
    subprocess.run([sys.executable, str(P / 'build_borgam.py'), '--quality', 'game', '--out', str(CACHE)], check=True, env={**os.environ, 'OPENBLAS_NUM_THREADS': '1'})
    g = validate(f)
out = TARGET / f.name
if not out.exists() or out.stat().st_size != f.stat().st_size or out.stat().st_mtime < f.stat().st_mtime:
    shutil.copyfile(f, out)

# Hi3D の体（v0.104.0。D-213）: 利用者が Hi3D で作ったモデルを、いまの骨 92 本へ付けたもの（tools/borgam/hi3d_build.py）。
# 元のモデル・道具・骨と動きの GLB のどれかが変わったら作り直す（出力の extras.hi3dSha256 に控える）
import hi3d_build  # noqa: E402
HI3D_TRIANGLES = 180000


def validate_hi3d(p):
    h, b = parse(p)
    assert h['extras']['hi3dSha256'] == hi3d_build.digest() and h['extras']['quality'] == 'hi3d'
    assert [h['nodes'][j]['name'] for j in h['skins'][0]['joints']] == [g['nodes'][j]['name'] for j in g['skins'][0]['joints']]
    assert [a['name'] for a in h['animations']] == [a['name'] for a in g['animations']]
    pr = h['meshes'][0]['primitives'][0]
    assert h['accessors'][pr['indices']]['count'] // 3 == HI3D_TRIANGLES
    return h


hf = CACHE / 'borgam_hi3d.glb'
try:
    validate_hi3d(hf)
except Exception:
    hi3d_build.build()
    validate_hi3d(hf)
hout = TARGET / hf.name
if not hout.exists() or hout.stat().st_size != hf.stat().st_size or hout.stat().st_mtime < hf.stat().st_mtime:
    shutil.copyfile(hf, hout)

# 戦闘データと、モデルの動きが合っているか（技の clip の名前と長さ）
clips = {a['name']: a['extras']['durationTicks'] for a in g['animations']}
acts = json.loads((ROOT / 'public/data/actions/borgam.json').read_text())['actions']
bad = [(a['actionId'], a['clip'], a['durationTicks'], clips.get(a['clip'])) for a in acts if clips.get(a['clip']) != a['durationTicks']]
if bad and not os.environ.get('BORGAM_BAKE'):
    raise SystemExit('ボルガムの戦闘データが、モデルの動きと合いません（npm run borgam:bake で作り直す）: ' + json.dumps(bad, ensure_ascii=False))
print('borgam: ok', json.dumps({'triangles': TRIANGLES, 'joints': JOINTS, 'clips': CLIPS, 'bytes': out.stat().st_size, 'actions': len(acts), 'hi3d': {'triangles': HI3D_TRIANGLES, 'bytes': hout.stat().st_size}}), flush=True)
