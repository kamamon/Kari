"""ガルドロスの装備（岩殻〜輝殻の武器 11 系統と防具 5 部位）の形を、利用者の Hi3D のモデルから作る（Kari（Claude）。v0.117.0。D-226。docs/spec.md の 51 章）。

元（art-source/gear/galdros/hi3d/sheet1〜5.glb。並べ図 = いくつもの物を 1 枚に並べたもの。hi3d_source/prepare.py の出力）を、
つながった面の塊に分け、塊の箱が重なるものを 1 つの物にまとめ、表 PIECES の物ごとに:
  1. 向きを、ゲームの決まりへ回す（武器 = 原点は握り・+Y が先・-Z が刃。盾 = +Z が表。弩 = +Y が銃口・+Z が上。防具 = 体の座標。+Z が前・+X が本人の左）
  2. 大きさを合わせる（武器・盾 = これまでの仮の形の長さ。防具 = 体の決まった所の大きさ）
  3. 絵を、その物の UV の範囲で切り出す（色 1024・金属と粗さ 512）
して、public/assets/models/gear/galdros/<名前>.glb（リポジトリに入れない）へ書く。描画は src/render/galdrosGear.ts。
当たり判定・技・装備の値は変えない（見た目だけ）。

  python3 tools/galdros_gear/build.py [--if-needed]   （npm run galdrosgear:build = ensure.mjs が --if-needed で呼ぶ。dev・build・test・assets:validate の前に走る。
                                                       道具か元が変わった時・形が無い時だけ作る）
"""
from pathlib import Path
import hashlib, io, json, math, struct, sys
import numpy as np
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

P = Path(__file__).resolve().parent
ROOT = P.parent.parent
SRC = ROOT / 'art-source/gear/galdros/hi3d'
OUT = ROOT / 'public/assets/models/gear/galdros'

# ---------------------------------------------------------------- 物の表
# 並べ図の中の物は、中心の位置（並べ図の座標 x, y）で選ぶ（いちばん近い塊）。
# 武器の「長さ」と「下の端」は、これまでの仮の形（src/render の各系統の形）を測った値。握りが原点なので、下の端は柄頭の位置。
#   long: 物の長い向き。'auto' = 並べ図の面の中の主な向き（先 = 幅の広い端）、'up' = 主な向きのうち並べ図の上（+Y）の側が先
#         （並べ図 1・3 は、どれも先を上にして立ててある。鍔の広い剣は、幅で決めると逆になる）、'z+' = 並べ図の +Z（弩）
#   edge: 刃（-Z へ向ける側）の決め方。'thin' = 薄い側が刃、'convex' = 弓の背（ふくらむ側）、'face' = 面の向きのまま（槌・笛・槍）
WEAPONS = {
    # 名前: (並べ図, 中心, long, edge, 長さの範囲 [下, 上] m)
    'heavy_blade.a': (1, (-0.24, 0.66), 'up', 'thin', (-0.155, 1.795)),
    'guard_blade.a': (1, (0.34, 0.56), 'up', 'thin', (-0.122, 0.878)),
    'war_maul.a': (1, (0.35, -0.02), 'up', 'face', (-0.2, 1.25)),
    'twin_blades.a': (1, (0.33, -0.58), 'up', 'thin', (-0.08, 0.62)),
    'twin_blades_left.a': (1, (-0.23, -0.58), 'up', 'thin', (-0.08, 0.62)),
    'heavy_blade.b': (3, (-0.22, 0.62), 'up', 'thin', (-0.155, 1.795)),
    'guard_blade.b': (3, (0.35, 0.61), 'up', 'thin', (-0.122, 0.878)),
    'war_maul.b': (3, (0.35, -0.0), 'up', 'face', (-0.2, 1.25)),
    'twin_blades.b': (3, (0.32, -0.62), 'up', 'thin', (-0.08, 0.62)),
    'twin_blades_left.b': (3, (-0.25, -0.62), 'up', 'thin', (-0.08, 0.62)),
    'long_blade': (2, (-0.23, 0.59), 'auto', 'thin', (-0.27, 1.201)),
    'long_lance': (2, (0.38, 0.56), 'auto', 'face', (-0.541, 2.354)),
    'ring_bow': (2, (0.38, 0.07), 'auto', 'convex', (-0.748, 0.748)),
    'hunting_horn': (2, (-0.23, -0.42), 'auto', 'face', (-0.255, 1.0)),       # 先の朝顔が大きいので、これまでの形より短く（朝顔が胴より大きくならない）
    'gunlance': (2, (0.34, -0.43), 'auto', 'face', (-0.35, 2.398)),
    'light_bowgun': (4, (0.42, 0.66), 'z+', 'gun', (-0.31, 0.78)),
    'heavy_bowgun': (4, (-0.26, 0.03), 'z+', 'gun', (-0.31, 1.05)),
}
# 盾: (並べ図, 中心, 高さ m, 裏の面の z)。原点は裏面の中央、+Z が表、+Y が上（src/render/shield.ts）
SHIELDS = {
    'guard_shield.a': (1, (-0.26, -0.02), 0.6, -0.069),
    'guard_shield.b': (3, (-0.26, -0.01), 0.6, -0.069),
    'lance_shield': (2, (-0.25, 0.09), 1.1, -0.087),
    'gunlance_shield': (4, (-0.25, 0.65), 0.92, -0.087),   # 強く反った盾なので、低めに（幅と厚みが大きくなりすぎない）
}
# 防具: (並べ図, 中心, 部位, 合わせ方)。体の座標（m。Y 上、+Z 前、+X が本人の左。静止姿勢は腕を真下へ下ろした「気をつけ」。
# 骨の位置は src/render/bodySolve.ts の REST: 頭 1.58・首 1.52・肩 1.46（x ±0.185）・肘 1.17・手首 0.90・骨盤 0.92・膝 0.45・足首 0.04）
#   fit: 'width' = 左右の幅を w に、'height' = 高さを h に。top / bottom = 上の端 / 下の端の高さ。x, z = 中心（z は 'mid' = 箱の真ん中、'top' = 上の 3 割の真ん中）
ARMOR = {
    'head': (4, (0.38, 0.08), dict(fit='width', w=0.25, top=1.815, x=0.0, z=0.008)),
    'chest': (4, (-0.30, -0.58), dict(fit='width', w=0.60, top=1.605, x=0.0, z=0.0)),
    'arm_l': (5, (-0.52, 0.31), dict(fit='height', h=0.50, top=1.235, x=0.192, z=0.0, axis=True)),
    'arm_r': (4, (0.45, -0.54), dict(fit='height', h=0.50, top=1.235, x=-0.192, z=0.0, axis=True)),
    'waist': (5, (0.30, 0.29), dict(fit='width', w=0.52, top=1.085, x=0.0, z=0.0)),
    'leg_l': (5, (0.31, -0.47), dict(fit='height', h=0.58, bottom=0.0, x=0.095, z='top', zz=0.0)),
    'leg_r': (5, (-0.49, -0.47), dict(fit='height', h=0.58, bottom=0.0, x=-0.095, z='top', zz=0.0)),
}
TEX = (1024, 512)


# ---------------------------------------------------------------- glb
def load(path):
    b = open(path, 'rb').read()
    n = struct.unpack('<I', b[12:16])[0]
    g = json.loads(b[20:20 + n]); bin_ = b[20 + n + 8:]

    def acc(i):
        a = g['accessors'][i]; bv = g['bufferViews'][a['bufferView']]
        c = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
        dt = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}[a['componentType']]
        off = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
        st = bv.get('byteStride', 0); it = np.dtype(dt).itemsize * c
        if st and st != it:
            return np.frombuffer(bin_, np.uint8, a['count'] * st, off).reshape(-1, st)[:, :it].copy().view(dt).reshape(-1, c)
        return np.frombuffer(bin_, dt, a['count'] * c, off).reshape(-1, c)
    pr = g['meshes'][0]['primitives'][0]
    pos = acc(pr['attributes']['POSITION']).astype(np.float64)
    uv = acc(pr['attributes']['TEXCOORD_0']).astype(np.float64)
    idx = acc(pr['indices']).reshape(-1, 3).astype(np.int64)
    imgs = []
    for k in (g['materials'][0]['pbrMetallicRoughness']['baseColorTexture']['index'], g['materials'][0]['pbrMetallicRoughness']['metallicRoughnessTexture']['index']):
        bv = g['bufferViews'][g['images'][g['textures'][k]['source']]['bufferView']]
        imgs.append(Image.open(io.BytesIO(bin_[bv.get('byteOffset', 0):bv.get('byteOffset', 0) + bv['byteLength']])).convert('RGB'))
    return pos, uv, idx, imgs


def write_glb(path, pos, nor, uv, idx, color, mr):
    chunks = []; views = []; accs = []

    def add(data, target=None):
        off = sum(len(c) for c in chunks)
        chunks.append(data + b'\0' * ((-len(data)) % 4))
        v = {'buffer': 0, 'byteOffset': off, 'byteLength': len(data)}
        if target: v['target'] = target
        views.append(v); return len(views) - 1

    def acc(arr, typ, target):
        arr = np.ascontiguousarray(arr)
        ct = 5126 if arr.dtype == np.float32 else 5125
        a = {'bufferView': add(arr.tobytes(), target), 'componentType': ct, 'count': len(arr), 'type': typ}
        if typ == 'VEC3' and ct == 5126: a.update(min=arr.min(0).tolist(), max=arr.max(0).tolist())
        accs.append(a); return len(accs) - 1
    ip = acc(pos.astype(np.float32), 'VEC3', 34962)
    inn = acc(nor.astype(np.float32), 'VEC3', 34962)
    iu = acc(uv.astype(np.float32), 'VEC2', 34962)
    ii = acc(idx.reshape(-1).astype(np.uint32), 'SCALAR', 34963)
    imv = []
    for im in (color, mr):
        o = io.BytesIO(); im.save(o, 'JPEG', quality=88); imv.append(add(o.getvalue()))
    g = {'asset': {'version': '2.0', 'generator': 'Kari tools/galdros_gear/build.py'},
         'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'mesh': 0, 'name': path.stem}],
         'meshes': [{'name': path.stem, 'primitives': [{'attributes': {'POSITION': ip, 'NORMAL': inn, 'TEXCOORD_0': iu}, 'indices': ii, 'material': 0}]}],
         'materials': [{'name': 'galdros_gear', 'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicRoughnessTexture': {'index': 1}}}],
         'textures': [{'source': 0, 'sampler': 0}, {'source': 1, 'sampler': 0}], 'samplers': [{'magFilter': 9729, 'minFilter': 9987, 'wrapS': 33071, 'wrapT': 33071}],
         'images': [{'bufferView': imv[0], 'mimeType': 'image/jpeg'}, {'bufferView': imv[1], 'mimeType': 'image/jpeg'}],
         'accessors': accs, 'bufferViews': views, 'buffers': [{'byteLength': sum(len(c) for c in chunks)}]}
    j = json.dumps(g, separators=(',', ':')).encode(); j += b' ' * ((-len(j)) % 4)
    body = b''.join(chunks)
    with open(path, 'wb') as h:
        h.write(struct.pack('<4sII', b'glTF', 2, 28 + len(j) + len(body)))
        h.write(struct.pack('<I4s', len(j), b'JSON')); h.write(j)
        h.write(struct.pack('<I4s', len(body), b'BIN\0')); h.write(body)


# ---------------------------------------------------------------- 並べ図を物に分ける
def pieces(pos, idx, gap=0.01, min_tris=200):
    key = np.round(pos / 1e-4).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.reshape(-1)
    e = inv[idx]; n = inv.max() + 1
    r = np.concatenate([e[:, 0], e[:, 1], e[:, 2]]); c = np.concatenate([e[:, 1], e[:, 2], e[:, 0]])
    k, lab = connected_components(coo_matrix((np.ones(len(r)), (r, c)), shape=(n, n)), directed=False)
    tl = lab[e[:, 0]]
    bb = np.zeros((k, 2, 3))
    for j in range(k):
        v = pos[idx[tl == j].reshape(-1)]; bb[j] = [v.min(0), v.max(0)]
    par = list(range(k))

    def f(x):
        while par[x] != x: par[x] = par[par[x]]; x = par[x]
        return x
    for a in range(k):
        for b in range(a + 1, k):
            if np.all(bb[a, 0] - gap <= bb[b, 1]) and np.all(bb[b, 0] - gap <= bb[a, 1]): par[f(a)] = f(b)
    root = np.array([f(j) for j in range(k)])[tl]
    out = []
    for r_ in np.unique(root):
        m = root == r_
        if m.sum() < min_tris: continue
        v = pos[idx[m].reshape(-1)]
        out.append((m, (v.min(0) + v.max(0)) / 2))
    return out


def pick(sheet_pieces, at):
    d = [np.hypot(c[0] - at[0], c[1] - at[1]) for _, c in sheet_pieces]
    i = int(np.argmin(d))
    assert d[i] < 0.12, f'並べ図の {at} の近くに物が無い（いちばん近いのは {d[i]:.3f}m 先）'
    return sheet_pieces[i][0]


def sub(pos, uv, idx, mask):
    t = idx[mask]; used, inv = np.unique(t.reshape(-1), return_inverse=True)
    return pos[used].copy(), uv[used].copy(), inv.reshape(-1, 3)


def normals(pos, idx):
    """なめらかな法線（同じ位置の点は、UV の切れ目でも同じ法線）"""
    fn = np.cross(pos[idx[:, 1]] - pos[idx[:, 0]], pos[idx[:, 2]] - pos[idx[:, 0]])
    key = np.round(pos / 1e-5).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.reshape(-1)
    acc = np.zeros((inv.max() + 1, 3))
    for k in range(3): np.add.at(acc, inv[idx[:, k]], fn)
    n = acc[inv]; return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def crop(imgs, uv):
    """その物の UV の範囲だけの絵（色・金属と粗さ）と、写した UV"""
    lo = np.clip(uv.min(0) - 2 / 2048, 0, 1); hi = np.clip(uv.max(0) + 2 / 2048, 0, 1)
    out = []
    for im, size in zip(imgs, TEX):
        W, H = im.size
        box = (int(lo[0] * W), int(lo[1] * H), max(int(lo[0] * W) + 1, int(math.ceil(hi[0] * W))), max(int(lo[1] * H) + 1, int(math.ceil(hi[1] * H))))
        c = im.crop(box)
        s = min(1.0, size / max(c.size))
        out.append(c.resize((max(4, round(c.size[0] * s)), max(4, round(c.size[1] * s))), Image.LANCZOS))
    W, H = imgs[0].size
    x0, y0 = int(lo[0] * W), int(lo[1] * H)
    x1, y1 = max(x0 + 1, int(math.ceil(hi[0] * W))), max(y0 + 1, int(math.ceil(hi[1] * H)))
    nuv = np.stack([(uv[:, 0] * W - x0) / (x1 - x0), (uv[:, 1] * H - y0) / (y1 - y0)], 1)
    return out, nuv


# ---------------------------------------------------------------- 向き
def basis_from(y_axis, z_axis):
    """並べ図のベクトル y_axis → ゲームの +Y、z_axis → +Z となる回し（行がゲームの軸）"""
    y = y_axis / np.linalg.norm(y_axis)
    z = z_axis - y * (z_axis @ y); z /= np.linalg.norm(z)
    x = np.cross(y, z)
    return np.stack([x, y, z])


def long_axis(v, up=False):
    """並べ図の面（XY）の中の主な向き。先 = 外の 3 割の幅（面の中の横の広がり）が広い端（up なら、並べ図の上の側）"""
    c = v[:, :2] - v[:, :2].mean(0)
    w, vec = np.linalg.eigh(c.T @ c)
    a = np.array([*vec[:, 1], 0.0])
    t = v @ a; perp = v @ np.array([-a[1], a[0], 0.0])
    lo, hi = t.min(), t.max(); L = hi - lo
    wid = lambda m: np.ptp(perp[m]) if m.any() else 0
    if up:
        if a[1] < 0: a = -a
    elif wid(t > hi - 0.3 * L) < wid(t < lo + 0.3 * L): a = -a
    return a


def weapon_frame(v, long, edge):
    if long == 'z+':
        # 弩: 並べ図の +Z が銃口、+Y が上（照星の側）
        return basis_from(np.array([0, 0, 1.0]), np.array([0, 1.0, 0]))
    a = long_axis(v, up=long == 'up')
    perp = np.array([-a[1], a[0], 0.0])            # 面の中の、長い向きに直角な向き
    t = v @ a; u = v @ perp; L = np.ptp(t)
    mid = (t > t.min() + 0.35 * L) & (t < t.min() + 0.85 * L)
    if edge == 'thin':
        # 刃の側: 刃の幅の外の 2 割の、厚み（並べ図の Z の広がり）が薄い側
        uu = u[mid]; zz = v[mid, 2]
        bins = np.linspace(t[mid].min(), t[mid].max(), 12)
        thin_hi = 0.0; thin_lo = 0.0
        for b0, b1 in zip(bins, bins[1:]):
            m = (t[mid] >= b0) & (t[mid] < b1)
            if m.sum() < 20: continue
            lo_, hi_ = uu[m].min(), uu[m].max(); w = hi_ - lo_
            hi_m = m & (uu > hi_ - 0.2 * w); lo_m = m & (uu < lo_ + 0.2 * w)
            if hi_m.sum() > 3 and lo_m.sum() > 3: thin_hi += np.ptp(zz[hi_m]); thin_lo += np.ptp(zz[lo_m])
        edge_dir = perp if thin_hi < thin_lo else -perp
        return basis_from(a, -edge_dir)
    if edge == 'convex':
        # 弓の背（真ん中がふくらむ側）を -Z へ
        ends = (u[t < t.min() + 0.1 * L].mean() + u[t > t.max() - 0.1 * L].mean()) / 2
        bulge = u[mid].mean() - ends
        back = perp if bulge > 0 else -perp
        return basis_from(a, -back)
    return basis_from(a, perp)


# ---------------------------------------------------------------- 作る
def build_all():
    OUT.mkdir(parents=True, exist_ok=True)
    sheets = {}
    report = {}

    def sheet(n):
        if n not in sheets:
            pos, uv, idx, imgs = load(SRC / f'sheet{n}.glb')
            sheets[n] = (pos, uv, idx, imgs, pieces(pos, idx))
        return sheets[n]

    def emit(name, p, uv_, ix, imgs, mirror=False):
        if mirror:
            p = p * np.array([-1.0, 1, 1]); ix = ix[:, ::-1]
        nor = normals(p, ix)
        (col, mr), nuv = crop(imgs, uv_)
        write_glb(OUT / f'{name}.glb', p, nor, nuv, ix, col, mr)
        report[name] = {'triangles': int(len(ix)), 'min': np.round(p.min(0), 3).tolist(), 'max': np.round(p.max(0), 3).tolist()}

    for name, (n, at, long, edge, (y0, y1)) in WEAPONS.items():
        pos, uv, idx, imgs, ps = sheet(n)
        v, u, ix = sub(pos, uv, idx, pick(ps, at))
        Rm = weapon_frame(v, long, edge)
        p = (v - v.mean(0)) @ Rm.T
        s = (y1 - y0) / np.ptp(p[:, 1]); p *= s
        p[:, 1] += y0 - p[:, 1].min()
        if long == 'z+':
            # 弩: 左右と上下は、箱の真ん中（これまでの形も、握りの軸はほぼ箱の真ん中）
            p[:, 0] -= (p[:, 0].min() + p[:, 0].max()) / 2
            p[:, 2] -= (p[:, 2].min() + p[:, 2].max()) / 2
        else:
            # 握りの軸: 下の端から 15% の所までの真ん中（柄）を、X・Z の 0 へ
            grip = p[:, 1] < y0 + 0.15 * (y1 - y0)
            p[:, 0] -= (p[grip, 0].min() + p[grip, 0].max()) / 2
            p[:, 2] -= (p[grip, 2].min() + p[grip, 2].max()) / 2
        emit(name, p, u, ix, imgs)

    for name, (n, at, h, back) in SHIELDS.items():
        pos, uv, idx, imgs, ps = sheet(n)
        v, u, ix = sub(pos, uv, idx, pick(ps, at))
        # 盾の面: 広がりのいちばん小さい向きが表（並べ図の +Z の側）、いちばん大きい向きが上下（並べ図の +Y の側）
        c = v - v.mean(0)
        w, vec = np.linalg.eigh(c.T @ c)
        nrm = vec[:, 0] * (1 if vec[2, 0] > 0 else -1)
        up = vec[:, 2] * (1 if vec[1, 2] > 0 else -1)
        p = c @ basis_from(up, nrm).T
        p -= (p.min(0) + p.max(0)) / 2
        p *= h / np.ptp(p[:, 1])
        p[:, 2] += back - p[:, 2].min()
        emit(name, p, u, ix, imgs)

    for name, (n, at, o) in ARMOR.items():
        pos, uv, idx, imgs, ps = sheet(n)
        v, u, ix = sub(pos, uv, idx, pick(ps, at))
        p = v - (v.min(0) + v.max(0)) / 2
        if o.get('axis'):
            # 腕: 並べ図の面の中の長い向きを真下へ（指先が下）
            a = long_axis(v)
            t = p @ a
            if p[t > t.max() - 0.2 * np.ptp(t), 1].mean() > p[t < t.min() + 0.2 * np.ptp(t), 1].mean(): a = -a
            ang = math.atan2(a[0], -a[1])                # 下向き (0, -1) から a までの角
            c_, s_ = math.cos(ang), math.sin(ang)
            p = p @ np.array([[c_, -s_, 0], [s_, c_, 0], [0, 0, 1]])
            p -= (p.min(0) + p.max(0)) / 2
        s = o['w'] / np.ptp(p[:, 0]) if o['fit'] == 'width' else o['h'] / np.ptp(p[:, 1])
        p *= s
        if 'top' in o: p[:, 1] += o['top'] - p[:, 1].max()
        else: p[:, 1] += o['bottom'] - p[:, 1].min()
        if o['z'] == 'top':
            up = p[:, 1] > p[:, 1].max() - 0.3 * np.ptp(p[:, 1])
            p[:, 0] += o['x'] - (p[up, 0].min() + p[up, 0].max()) / 2
            p[:, 2] += o['zz'] - (p[up, 2].min() + p[up, 2].max()) / 2
        else:
            p[:, 0] += o['x'] - (p[:, 0].min() + p[:, 0].max()) / 2
            p[:, 2] += o['z'] - (p[:, 2].min() + p[:, 2].max()) / 2
        emit('armor_' + name, p, u, ix, imgs)

    (OUT / 'manifest.json').write_text(json.dumps({'source': digest(), 'pieces': report}, indent=1, ensure_ascii=False) + '\n')
    return report


def digest():
    h = hashlib.sha256()
    for f in [P / 'build.py', *sorted(SRC.glob('sheet*.glb'))]:
        h.update(f.name.encode()); h.update(f.read_bytes())
    return h.hexdigest()


def up_to_date():
    m = OUT / 'manifest.json'
    if not m.exists(): return False
    d = json.loads(m.read_text())
    names = [*WEAPONS, *SHIELDS, *('armor_' + k for k in ARMOR)]
    return d.get('source') == digest() and all((OUT / f'{n}.glb').exists() for n in names)


if __name__ == '__main__':
    if '--if-needed' in sys.argv and up_to_date():
        print('galdros gear: ok'); sys.exit(0)
    r = build_all()
    for k, v in r.items(): print(f'{k:22s} {v["triangles"]:6d}  {v["min"]}  {v["max"]}')
