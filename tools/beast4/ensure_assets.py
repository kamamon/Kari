"""★4 の 4 種のモデル（GLB）を確かめ、無ければ作る（npm run durgand:build など。tools/beast4/ensure.mjs から）。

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
sys.path.insert(0, str(P))
from build_beast import digest, clips  # noqa: E402
from species import SPECIES  # noqa: E402

SPEC = sys.argv[1]
TRIANGLES = {'durgand': 199852, 'nazrok': 199858, 'skorva': 199834, 'balkadon': 199890, 'murgant': 199476}[SPEC]
CACHE = ROOT / 'tools/out' / SPEC
KEY = digest(SPEC)


def parse(p):
    b = p.read_bytes()
    magic, v, size = struct.unpack_from('<4sII', b)
    assert magic == b'glTF' and v == 2 and size == len(b)
    n = struct.unpack_from('<I', b, 12)[0]
    return json.loads(b[20:20 + n]), memoryview(b)[28 + n:]


def validate(p):
    g, b = parse(p)
    ex = g['extras']
    assert ex['sourceSha256'] == KEY and ex['quality'] == 'game' and ex['monsterId'] == SPECIES[SPEC]['id']
    assert len(g["animations"]) == len(clips(SPEC)), len(g["animations"])
    J = len(g["skins"][0]["joints"])
    tris = 0
    for pr in g['meshes'][0]['primitives']:
        def acc(k):
            a = g['accessors'][k]
            v = g['bufferViews'][a['bufferView']]
            n = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
            return np.frombuffer(b, dtype={5126: '<f4', 5123: '<u2', 5125: '<u4'}[a['componentType']], offset=v.get('byteOffset', 0) + a.get('byteOffset', 0), count=a['count'] * n).reshape(-1, n)
        at = pr['attributes']
        pos, w, j, f = acc(at['POSITION']), acc(at['WEIGHTS_0']), acc(at['JOINTS_0']), acc(pr['indices'])
        assert f.max() < len(pos) and j.max() < J and np.isfinite(pos).all() and np.isfinite(w).all() and (w >= 0).all() and np.max(abs(w.sum(1) - 1)) < 1e-5
        tris += len(f) // 3
    assert tris == TRIANGLES, tris
    return g


CACHE.mkdir(parents=True, exist_ok=True)
TARGET.mkdir(parents=True, exist_ok=True)
f = CACHE / f'{SPEC}_game.glb'
try:
    g = validate(f)
except Exception:
    subprocess.run([sys.executable, str(P / 'build_beast.py'), '--species', SPEC, '--out', str(CACHE)], check=True, env={**os.environ, 'OPENBLAS_NUM_THREADS': '1'})
    g = validate(f)
out = TARGET / f.name
if not out.exists() or out.stat().st_size != f.stat().st_size or out.stat().st_mtime < f.stat().st_mtime:
    shutil.copyfile(f, out)

lens = {a['name']: a['extras']['durationTicks'] for a in g['animations']}
af = ROOT / f'public/data/actions/{SPEC}.json'
acts = json.loads(af.read_text())['actions'] if af.exists() or not os.environ.get('BEAST_BAKE') else []
bad = [(a['actionId'], a['clip'], a['durationTicks'], lens.get(a['clip'])) for a in acts if lens.get(a['clip']) != a['durationTicks']]
if bad and not os.environ.get('BEAST_BAKE'):
    raise SystemExit(f'{SPEC} の戦闘データが、モデルの動きと合いません（npm run {SPEC}:bake で作り直す）: ' + json.dumps(bad, ensure_ascii=False))
print(f'{SPEC}: ok', json.dumps({'triangles': TRIANGLES, 'joints': len(g['skins'][0]['joints']), 'clips': len(lens), 'bytes': out.stat().st_size, 'actions': len(acts)}), flush=True)
