"""ボルガムの体を、利用者が Hi3D で作ったモデルへ（v0.104.0。docs/spec.md の 42 章。D-213）。

  元: art-source/monster/borgam/hi3d/borgam_hi3d_review.glb（骨なしの静止モデル。hi3d_prepare.py が Hi3D-5.glb から作った）
  骨と動き: tools/out/borgam/borgam_game.glb（npm run borgam:build の出力。92 関節・49 の動き。変えない）
  → tools/out/borgam/borgam_hi3d.glb → public/assets/models/monsters/borgam_hi3d.glb（リポジトリに入れない）

すること:
  1. 形を骨の基準の姿勢へ合わせる: モデルの関節の位置（LANDMARKS。絵に 0.5m の格子を重ねて読んだ値）を、骨の基準の位置へ運ぶ
     滑らかな変形（3 次元の多重調和の補間 = scipy の RBFInterpolator 'linear'。1 次の項つき）。
     届いたモデルは歩いている途中の姿で、左の後脚が前、頭が前に出ている。尾は骨より長い（長さは保つ）。
  2. 重み: これまでの体（ChatGPT の V2。毛の板・結晶・目を除く皮）の、近い 8 点の重みを、遠さの 2 乗で割って混ぜる（4 本まで）。
     尾の骨より後ろは、尾の線に沿って tail_01〜03 へ。口は、くちびるの線（LIP）より下を、あごの骨へ。
  3. 光る所: 色の絵の琥珀色の所を、光の絵（emissive）にする。帯電で明るさが変わる（borgamRig.ts。材質の名前 `hi3d_body`）。
     結晶の部位と濃さを頂点の値 `_CRYSTAL` に持つ（壊した部位の結晶は、描画が暗くして縮める）。
骨・動き・技・当たり判定・追従の表は、これまでのまま（描画だけ）。
"""
from pathlib import Path
import hashlib, io, json, struct, sys
import numpy as np
from PIL import Image, ImageFilter
from scipy.interpolate import RBFInterpolator
from scipy.spatial import cKDTree

P = Path(__file__).resolve().parent
ROOT = P.parent.parent
SRC = ROOT / 'art-source/monster/borgam/hi3d/borgam_hi3d_review.glb'
BASE = ROOT / 'tools/out/borgam/borgam_game.glb'
OUT = ROOT / 'tools/out/borgam/borgam_hi3d.glb'
MATERIAL = 'hi3d_body'

# モデル（hi3d_prepare.py の置き方。全長 8.3m）の関節 → 骨の名前。骨の位置は、元の GLB の inverseBindMatrices から読む
LANDMARKS = {
    'pelvis': (0, 2.0, -1.28), 'spine_01': (0, 2.25, -0.25), 'body': (0, 2.1, 0.55), 'chest': (0, 2.45, 1.37),
    'neck': (0, 2.55, 2.45), 'head': (0, 2.72, 3.2), 'jaw': (0, 2.25, 3.2),
    'tail_01': (0, 2.15, -2.1),
    'fore_clavicle_l': (0.8, 2.55, 1.6), 'fore_upper_l': (1.2, 2.35, 1.85), 'fore_elbow_l': (1.62, 1.45, 2.45), 'fore_wrist_l': (1.4, 0.6, 3.3), 'fore_palm_l': (1.4, 0.22, 3.55),
    'fore_clavicle_r': (-0.8, 2.55, 1.55), 'fore_upper_r': (-1.2, 2.35, 1.75), 'fore_elbow_r': (-1.65, 1.45, 2.25), 'fore_wrist_r': (-1.3, 0.6, 3.05), 'fore_palm_r': (-1.25, 0.22, 3.3),
    'hind_hip_l': (0.75, 1.75, -1.15), 'hind_knee_l': (0.85, 1.1, -0.75), 'hind_hock_l': (0.85, 0.45, -1.15), 'hind_palm_l': (1.0, 0.2, -0.85),
    'hind_hip_r': (-0.75, 1.75, -1.15), 'hind_knee_r': (-1.0, 1.1, -1.35), 'hind_hock_r': (-1.05, 0.5, -2.0), 'hind_palm_r': (-1.2, 0.2, -1.75),
}
# 骨の無い所の決まり（モデルの点 → 置く所）。'@骨' は、その骨の位置からのずれ
EXTRA = [
    ((0, 2.5, 4.05), (0, 2.72, 3.2)),          # 鼻先（上あごの先）
    ((0, 1.85, 3.85), (0, 2.12, 3.02)),        # 下あごの先
    ((0, 3.3, 3.0), (0, 3.45, 2.2)),           # 頭の上
    ((1.4, 0.1, 4.1), '@fore_tip2_l'), ((-1.25, 0.1, 3.75), '@fore_tip2_r'),
    ((1.0, 0.1, -0.35), '@hind_tip2_l'), ((-1.3, 0.1, -1.2), '@hind_tip2_r'),
    ((0, 2.35, -3.1), (0, 1.86, -3.77)), ((0, 2.6, -4.1), (0, 1.95, -4.77)),   # 尾は長さを保つ（骨の尾より 1.2m 長い）
    ((0, 0.9, 0.3), (0, 0.95, -0.25)), ((0, 3.2, 0.3), (0, 3.25, -0.25)),      # 腹と背（胴は 0.55m 後ろへ）
]
# 結晶の部位（頂点の値 _CRYSTAL の 1 つ目 = この並びの番号。描画 borgamRig.ts と同じ並び）
CRYSTAL_PARTS = ['back', 'arm_l', 'arm_r']
# くちびるの線（モデルの座標。(z, y)。正中の断面で読んだ。上の牙の先 y 2.1・下の歯 y 2.0・あご先 (3.75, 1.85)）
LIP = np.array([(3.2, 2.22), (3.55, 2.16), (3.8, 2.1), (4.3, 2.08)])
MOUTH_BACK, MOUTH_HALF_WIDTH = 3.3, 0.75
SKIN_MATERIALS = {'fur_dark', 'fur_mane', 'rock', 'skin', 'arm_skin', 'claw', 'ivory', 'mouth'}


def parse(p):
    b = Path(p).read_bytes()
    magic, v, size = struct.unpack_from('<4sII', b)
    assert magic == b'glTF' and v == 2 and size == len(b)
    n = struct.unpack_from('<I', b, 12)[0]
    return json.loads(b[20:20 + n]), memoryview(b)[28 + n:]


def accessor(g, b, k):
    a = g['accessors'][k]
    v = g['bufferViews'][a['bufferView']]
    n = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}[a['type']]
    dt = {5126: '<f4', 5125: '<u4', 5123: '<u2', 5121: 'u1'}[a['componentType']]
    return np.frombuffer(b, dtype=dt, offset=v.get('byteOffset', 0) + a.get('byteOffset', 0), count=a['count'] * n).reshape(-1, n)


def image_bytes(g, b, i):
    v = g['bufferViews'][g['images'][i]['bufferView']]
    o = v.get('byteOffset', 0)
    return bytes(b[o:o + v['byteLength']])


def digest():
    h = hashlib.sha256()
    for f in (SRC, Path(__file__)):
        h.update(f.read_bytes())
    g, _ = parse(BASE)
    h.update(g['extras']['sourceSha256'].encode())
    return h.hexdigest()


def joints_of(g, b):
    sk = g['skins'][0]
    ibm = accessor(g, b, sk['inverseBindMatrices']).reshape(-1, 4, 4)
    names = [g['nodes'][j]['name'] for j in sk['joints']]
    return names, {n: np.linalg.inv(m.T)[:3, 3] for n, m in zip(names, ibm)}


def vertex_normals(pos, f):
    # 継ぎ目（UV で分かれた同じ位置の頂点）をまたいで、なめらかにする
    key = np.round(pos * 2e4).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.ravel()
    fn = np.cross(pos[f[:, 1]] - pos[f[:, 0]], pos[f[:, 2]] - pos[f[:, 0]])
    acc = np.zeros((inv.max() + 1, 3))
    for k in range(3):
        np.add.at(acc, inv[f[:, k]], fn)
    n = acc[inv]
    return (n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)).astype('<f4')


def amber(rgb):
    """色の絵の琥珀色の所（結晶）。0〜1"""
    x = rgb.astype(np.float32) / 255
    mx, mn = x.max(-1), x.min(-1)
    sat = (mx - mn) / np.maximum(mx, 1e-4)
    r, g, bb = x[..., 0], x[..., 1], x[..., 2]
    warm = (r >= g) & (g > bb)
    hue = np.where(mx - mn > 1e-4, (g - bb) / np.maximum(r - bb, 1e-4), 0)   # 0 = 赤、1 = 黄
    m = warm * np.clip((sat - 0.42) / 0.2, 0, 1) * np.clip((mx - 0.42) / 0.2, 0, 1) * np.clip((hue - 0.25) / 0.15, 0, 1) * np.clip((0.95 - hue) / 0.15, 0, 1)
    return m


def build():
    g, b = parse(SRC)
    pr = g['meshes'][0]['primitives'][0]
    pos0 = accessor(g, b, pr['attributes']['POSITION']).astype(np.float64)
    uv = accessor(g, b, pr['attributes']['TEXCOORD_0']).astype('<f4').copy()
    f = accessor(g, b, pr['indices']).reshape(-1, 3).astype(np.int64)
    color = Image.open(io.BytesIO(image_bytes(g, b, 0))).convert('RGB')
    mr = image_bytes(g, b, 1)

    bg, bb = parse(BASE)
    names, J = joints_of(bg, bb)

    # 1. 形を骨へ
    src, dst = [], []
    for n, p in LANDMARKS.items():
        src.append(p); dst.append(J[n])
    for s, d in EXTRA:
        src.append(s); dst.append(J[d[1:]] if isinstance(d, str) else d)
    src, dst = np.array(src, float), np.array(dst, float)
    warp = RBFInterpolator(src, dst - src, kernel='linear', degree=1)
    pos = pos0 + warp(pos0)
    pos[:, 1] -= min(0.0, pos[:, 1].min())   # 足の裏を地面より下にしない

    # 2. 重み（これまでの体から写す）
    bp, bw = [], []
    for prim in bg['meshes'][0]['primitives']:
        if bg['materials'][prim['material']]['name'] not in SKIN_MATERIALS:
            continue
        at = prim['attributes']
        p = accessor(bg, bb, at['POSITION']).astype(np.float64)
        j = accessor(bg, bb, at['JOINTS_0']).astype(np.int64)
        w = accessor(bg, bb, at['WEIGHTS_0']).astype(np.float64)
        dense = np.zeros((len(p), len(names)))
        np.add.at(dense, (np.repeat(np.arange(len(p)), 4), j.ravel()), w.ravel())
        bp.append(p); bw.append(dense)
    bp, bw = np.vstack(bp), np.vstack(bw)
    d, idx = cKDTree(bp).query(pos, k=8)
    k = 1 / np.maximum(d, 0.01) ** 2
    W = np.einsum('nk,nkj->nj', k, bw[idx]) / k.sum(1, keepdims=True)

    # 尾: 骨の尾より後ろは、尾の線に沿って（これまでの体は尾が短い）
    ti = [names.index(n) for n in ('tail_01', 'tail_02', 'tail_03')]
    tz = np.array([J[n][2] for n in ('tail_01', 'tail_02', 'tail_03')])
    tail = pos[:, 2] < tz[0] + 0.15
    if tail.any():
        z = pos[tail, 2]
        t = np.interp(-z, -np.array([tz[0] + 0.15, tz[0], tz[1], tz[2]]), [0, 0, 1, 2])   # 0 = tail_01 … 2 = tail_03（それより後ろも 2）
        TW = np.zeros((tail.sum(), len(names)))
        lo = np.clip(np.floor(t).astype(int), 0, 1)
        fr = np.clip(t - lo, 0, 1)
        for a in range(2):
            sel = lo == a
            TW[sel, ti[a]] += 1 - fr[sel]
            TW[sel, ti[a + 1]] += fr[sel]
        blend = np.clip((tz[0] + 0.15 - z) / 0.3, 0, 1)[:, None]
        W[tail] = W[tail] * (1 - blend) + TW * blend

    # 口: 届いたモデルは口を開けている。くちびるの線（モデルの座標で読んだ値）より下を、あごの骨へ。上は頭だけ
    #     （これまでの体から写すと、上あごの先にも、あごの重みが混ざり、口を開けると鼻先が下へ伸びる）
    hj, jj = names.index('head'), names.index('jaw')
    W[:, hj] += W[:, jj]; W[:, jj] = 0
    z0, y0, x0 = pos0[:, 2], pos0[:, 1], np.abs(pos0[:, 0])
    lip = np.interp(z0, LIP[:, 0], LIP[:, 1])
    below = np.clip((lip - y0) / 0.06 + 0.5, 0, 1)
    front = np.clip((z0 - MOUTH_BACK) / 0.25, 0, 1) * np.clip((MOUTH_HALF_WIDTH - x0) / 0.15, 0, 1) * (y0 > 1.45)
    wj = (below * front)[:, None]
    face = front[:, None] * (1 - wj)   # 口より前の上の側は、頭だけ（首の重みを外す）
    HW = np.zeros_like(W); HW[:, hj] = 1
    JW = np.zeros_like(W); JW[:, jj] = 1
    W = W * (1 - face - wj) + HW * face + JW * wj
    jaw_vertices = int((wj[:, 0] > 0.5).sum())

    # 結晶: 絵の琥珀色の所。部位（背・左腕・右腕）と濃さを、頂点の値 _CRYSTAL に持つ（壊した結晶は、描画が暗くして縮める）。
    #       結晶の骨（これまでの体で、壊すと縮めていた骨）には重みを付けない（届いたモデルの結晶は、骨から離れた所にも散っている）
    col = np.asarray(color)
    h, w = col.shape[:2]
    am = amber(col)
    va = am[np.clip((uv[:, 1] * (h - 1)).astype(int), 0, h - 1), np.clip((uv[:, 0] * (w - 1)).astype(int), 0, w - 1)]
    part = np.where((pos[:, 0] > 0.75) & (pos[:, 2] > 0.5), CRYSTAL_PARTS.index('arm_l'), np.where((pos[:, 0] < -0.75) & (pos[:, 2] > 0.5), CRYSTAL_PARTS.index('arm_r'), CRYSTAL_PARTS.index('back')))
    crystal = np.stack([part.astype(np.float32), np.clip(va * 1.4, 0, 1).astype(np.float32)], 1).astype('<f4')
    crystal_vertices = int((va > 0.3).sum())

    # 4 本まで
    top = np.argsort(-W, axis=1)[:, :4]
    tw = np.take_along_axis(W, top, 1)
    tw = np.where(tw > 1e-4, tw, 0)
    tw /= tw.sum(1, keepdims=True)
    joints = top.astype('<u2')
    weights = tw.astype('<f4')

    normal = vertex_normals(pos, f)
    pos = pos.astype('<f4')

    # 3. 光る所の絵
    glow = Image.fromarray((np.clip(am * 1.25, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))
    glow_rgb = Image.merge('RGB', [glow.point(lambda v: v), glow.point(lambda v: int(v * 0.72)), glow.point(lambda v: int(v * 0.32))])

    # GLB: 骨・動き・skin は元の GLB のまま。体のメッシュと材質だけを替える
    buf = bytearray(); views = []; accs = []

    def add(data, target=None):
        while len(buf) % 4: buf.append(0)
        v = {'buffer': 0, 'byteOffset': len(buf), 'byteLength': len(data)}
        if target: v['target'] = target
        views.append(v); buf.extend(data); return len(views) - 1

    def put(a, typ, comp, target=None, minmax=False, normalized=False):
        a = np.ascontiguousarray(a)
        e = {'bufferView': add(a.tobytes(), target), 'componentType': comp, 'count': len(a), 'type': typ}
        if minmax: e.update(min=a.min(0).tolist(), max=a.max(0).tolist())
        accs.append(e); return len(accs) - 1

    def copy_acc(k):
        a = bg['accessors'][k]
        arr = accessor(bg, bb, k)
        e = {kk: vv for kk, vv in a.items() if kk not in ('bufferView', 'byteOffset')}
        e['bufferView'] = add(np.ascontiguousarray(arr).tobytes())
        accs.append(e); return len(accs) - 1

    def jpeg(im, q):
        o = io.BytesIO(); im.save(o, 'JPEG', quality=q, subsampling=0); return o.getvalue()

    pa = put(pos, 'VEC3', 5126, 34962, True); na = put(normal, 'VEC3', 5126, 34962); ua = put(uv, 'VEC2', 5126, 34962)
    ja = put(joints, 'VEC4', 5123, 34962); wa = put(weights, 'VEC4', 5126, 34962); ca = put(crystal, 'VEC2', 5126, 34962)
    ia = put(f.astype('<u4').ravel(), 'SCALAR', 5125, 34963)
    images = [{'bufferView': add(jpeg(color, 90)), 'mimeType': 'image/jpeg'}, {'bufferView': add(mr), 'mimeType': 'image/jpeg'},
              {'bufferView': add(jpeg(glow_rgb, 88)), 'mimeType': 'image/jpeg'}]
    skin = dict(bg['skins'][0]); skin['inverseBindMatrices'] = copy_acc(skin['inverseBindMatrices'])
    anims = []
    for a in bg['animations']:
        a = json.loads(json.dumps(a))
        for s in a['samplers']:
            s['input'] = copy_acc(s['input']); s['output'] = copy_acc(s['output'])
        anims.append(a)
    stats = {'vertices': int(len(pos)), 'triangles': int(len(f)), 'crystalVertices': crystal_vertices, 'jawVertices': jaw_vertices}
    extras = dict(bg['extras'])
    extras.update(quality='hi3d', sculptDesign='borgam-hi3d-v1', materialDesign='hi3d-5', hi3dSha256=digest(), baseSourceSha256=bg['extras']['sourceSha256'],
                  stats={MATERIAL: stats}, chargeMaterials=[MATERIAL])
    extras.pop('materialMaps', None)
    out = {
        'asset': {'version': '2.0', 'generator': 'Kari tools/borgam/hi3d_build.py'}, 'extras': extras,
        'scene': 0, 'scenes': bg['scenes'], 'nodes': bg['nodes'], 'skins': [skin], 'animations': anims,
        'meshes': [{'name': 'Borgam', 'primitives': [{'attributes': {'POSITION': pa, 'NORMAL': na, 'TEXCOORD_0': ua, 'JOINTS_0': ja, 'WEIGHTS_0': wa, '_CRYSTAL': ca}, 'indices': ia, 'material': 0}]}],
        'materials': [{'name': MATERIAL, 'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicRoughnessTexture': {'index': 1}, 'metallicFactor': 0.6, 'roughnessFactor': 1.0},
                       'emissiveTexture': {'index': 2}, 'emissiveFactor': [0.55, 0.36, 0.14], 'doubleSided': False}],
        'textures': [{'source': i, 'sampler': 0} for i in range(3)], 'samplers': [{'magFilter': 9729, 'minFilter': 9987, 'wrapS': 33071, 'wrapT': 33071}],
        'images': images, 'buffers': [{'byteLength': 0}], 'bufferViews': views, 'accessors': accs,
    }
    while len(buf) % 4: buf.append(0)
    out['buffers'][0]['byteLength'] = len(buf)
    js = json.dumps(out, separators=(',', ':'), ensure_ascii=False).encode()
    js += b' ' * ((-len(js)) % 4)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open('wb') as o:
        o.write(struct.pack('<4sII', b'glTF', 2, 28 + len(js) + len(buf)))
        o.write(struct.pack('<I4s', len(js), b'JSON')); o.write(js)
        o.write(struct.pack('<I4s', len(buf), b'BIN\0')); o.write(buf)
    lo, hi = pos.min(0), pos.max(0)
    print(f'{OUT.relative_to(ROOT)}: {OUT.stat().st_size / 1e6:.1f} MB・頂点 {len(pos)}・三角形 {len(f)}・結晶の頂点 {crystal_vertices}・あごの頂点 {jaw_vertices}・範囲 {np.round(lo, 2)} 〜 {np.round(hi, 2)}', flush=True)


if __name__ == '__main__':
    build()
