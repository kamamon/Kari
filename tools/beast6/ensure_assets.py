"""★6 の大型のモデル（GLB）を確かめ、無ければ作る（npm run lamelzard:build・organos:build。tools/beast6/ensure.mjs から。作りは tools/narvarg/ensure_assets.py と同じ）。

  python3 tools/beast6/ensure_assets.py <種>
  tools/out/<種>/<種>_game.glb                     作ったもの（控え。道具と元のモデルが変わっていなければ、作り直さない）
  → public/assets/models/monsters/<種>_game.glb  ゲームが読むもの（リポジトリに入れない）

作った後で、戦闘データ（public/data/actions/<種>.json。npm run <種>:bake の出力）の技が、モデルの動きと同じ名前・同じ長さかを確かめる。
"""
from pathlib import Path
import json, os, shutil, struct, subprocess, sys
import numpy as np

P = Path(__file__).parent
ROOT = P.parent.parent
TARGET = ROOT / 'public/assets/models/monsters'
SPEC = sys.argv[1]
os.environ['BEAST6_SPECIES'] = SPEC
sys.argv = sys.argv[:1]
sys.path.insert(0, str(P))
from build import digest, CLIPS, SP  # noqa: E402

JOINTS, TRIANGLES = {'lamelzard': (37, 199692), 'organos': (36, 201242)}[SPEC]
CACHE = ROOT / 'tools/out' / SPEC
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
    assert ex['sourceSha256'] == KEY and ex['quality'] == 'game' and ex['monsterId'] == SP['id']
    assert len(g['skins'][0]['joints']) == JOINTS and len(g['animations']) == len(CLIPS), (len(g['skins'][0]['joints']), len(g['animations']))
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
f = CACHE / f'{SPEC}_game.glb'
try:
    g = validate(f)
except Exception:
    subprocess.run([sys.executable, str(P / 'build.py'), '--species', SPEC, '--out', str(CACHE)], check=True, env={**os.environ, 'OPENBLAS_NUM_THREADS': '1'})
    g = validate(f)
out = TARGET / f.name
if not out.exists() or out.stat().st_size != f.stat().st_size or out.stat().st_mtime < f.stat().st_mtime:
    shutil.copyfile(f, out)

clips = {a['name']: a['extras']['durationTicks'] for a in g['animations']}
acts = json.loads((ROOT / f'public/data/actions/{SPEC}.json').read_text())['actions']
bad = [(a['actionId'], a['clip'], a['durationTicks'], clips.get(a['clip'])) for a in acts if clips.get(a['clip']) != a['durationTicks']]
if bad and not os.environ.get('BEAST6_BAKE'):
    raise SystemExit(f'{SPEC} の戦闘データが、モデルの動きと合いません（npm run {SPEC}:bake で作り直す）: ' + json.dumps(bad, ensure_ascii=False))
print(f'{SPEC}: ok', json.dumps({'triangles': TRIANGLES, 'joints': JOINTS, 'clips': len(clips), 'bytes': out.stat().st_size, 'actions': len(acts)}), flush=True)
