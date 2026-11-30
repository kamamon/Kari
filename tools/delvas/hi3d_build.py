"""砂潜蛇デルヴァスの Hi3D の体（v0.103.0。Claude。docs/spec.md の 36.9、D-212）。

利用者が Hi3D（画像から 3D を作る道具）で作ったモデル（art-source/monster/delvas/hi3d/delvas_hi3d_review.glb。
骨の無い静止モデル。prepare_hi3d.py が、Hi3D の出力 Hi3D-6.glb を 20 万三角形へ減らしたもの）を、
いまの骨 67 本と動き 42（npm run delvas:build が作る delvas_game.glb。tools/delvas/build_delvas.py）へ付けて、
ゲームが読む public/assets/models/monsters/delvas_hi3d.glb（リポジトリに入れない）を作る。

骨の名前・数・並び・基準の姿勢・動き・戦闘データ（当たり・追従の表）は変えない（delvas_game.glb の骨と動きを、そのまま写す）。
形だけを、骨の基準の姿勢へ合わせる:

1. 体と尾（body_warp）: Hi3D の z（尾の先 → 肩 → 口の角）を、骨の z へ（区切りの間は一様）。腹の線（体の芯の最も低い所をならした線）
   を地面（5cm 上）へそろえる = Hi3D の、波打って浮いた尾を、骨の真っすぐな基準の姿勢へ伸ばす。太さは K_BODY 倍（首から前は 1 倍）。
2. 頭（head_warp）: 口の角と鼻先の 2 点を、骨の空間の口の角・鼻先へ（回して・少し縮める）。首で、体と頭の動きを混ぜる。
3. 前脚（arm）: 付け根・ひじ・手首・手のひら・爪の先 4 本を、骨の位置へ（薄板スプラインの場。付け根の輪は体と同じ所へ）。
4. 口（split_mouth）: 口の線（口の角 → 鼻先）で面を分け、下あごを jaw の骨へ。口の中の天井・床（材質 mouth）と歯（tooth）を足す。
5. 重み: 背骨と尾は z で分けて混ぜる、前脚は骨の線分への近さ、眉の角（頭の部位を壊すと縮む）は brow_l・brow_r。
   面のつながりで 4 回ならす。
6. 背殻（部位 back）の鱗板は材質 shell（壊すと描画が暗くする）と、モーフ back_broken（鱗板を 4 割下げる）。

  python3 tools/delvas/hi3d_build.py [--game <delvas_game.glb>] [--out <出力>]
"""
from pathlib import Path
import argparse, hashlib, io, json, struct, sys
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter1d
from scipy.interpolate import RBFInterpolator

P = Path(__file__).resolve().parent
ROOT = P.parent.parent
SRC = ROOT / 'art-source/monster/delvas/hi3d/delvas_hi3d_review.glb'
SRC_SHA = 'e2b1da77ddb28758827105149f7a49a727b3ba4367f03bfdea2375de17127e09'
GAME = ROOT / 'public/assets/models/monsters/delvas_game.glb'
OUT = ROOT / 'public/assets/models/monsters/delvas_hi3d.glb'
JOINTS, CLIPS = 67, 42

# Hi3D の座標: 長い向き（z）を 13.38 倍（骨の全長 = 尾の先 -8.08 〜 鼻先 5.30）、左右の中心を 0、最も低い所を 0
SCALE = 13.38
# ---- 体と尾: Hi3D の z → 骨の z（尾の先・肩 = 前脚の付け根・口の角） ----
Z_BODY = np.array([[-6.69, -8.08], [3.85, 2.03], [4.95, 3.50]])
K_BODY = 1.12   # 体と尾の太さ（Hi3D の尾は細いので、少し太らせる。首から前は 1）
CLEAR = 0.05    # 腹の線の、地面からの高さ (m)
# ---- 頭: 口の角・鼻先（Hi3D → 骨） ----
CORNER_H = np.array([4.95, 1.42]); SNOUT_H = np.array([6.68, 1.00])
CORNER_R = np.array([3.50, 0.62]); SNOUT_R = np.array([5.30, 0.54])
JAW_FRONT = 6.08   # 下あごの先（Hi3D の z）。これより前は、上の嘴だけ
HEAD_HALF = 0.62   # 頭の半分の幅（Hi3D。これより外は前脚）
# ---- 前脚（左 = +x。右は x を反転）: Hi3D の点 → 骨の空間の点 ----
ARM_H = {'upper': (1.00, 1.15, 3.85), 'elbow': (1.45, 0.88, 3.98), 'wrist': (1.50, 0.42, 4.60), 'palm': (1.50, 0.16, 4.86),
         'tip1': (1.12, 0.07, 5.27), 'tip2': (1.35, 0.07, 5.35), 'tip3': (1.62, 0.08, 5.32), 'tip4': (1.85, 0.09, 5.07)}
ARM_R = {'upper': (0.94, 0.91, 2.03), 'elbow': (1.35, 0.62, 1.88), 'wrist': (1.62, 0.33, 2.12), 'palm': (1.73, 0.21, 2.48),
         'tip1': (1.48, 0.05, 3.21), 'tip2': (1.67, 0.05, 3.28), 'tip3': (1.86, 0.05, 3.28), 'tip4': (2.05, 0.05, 3.21)}
# ---- 背殻の鱗板（骨の空間） ----
SHELL_Y = 1.45            # これより上の面
SHELL_Z = (-1.5, 2.75)    # 背殻の部位の z の範囲（当たりは -1.1〜2.0）
SHELL_DROP = 0.4          # 壊した時に下げる割合


def smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ GLB を読む・書く
CT = {5126: '<f4', 5123: '<u2', 5125: '<u4', 5121: 'u1'}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


def read_glb(path):
    b = Path(path).read_bytes()
    magic, ver, total = struct.unpack_from('<4sII', b)
    assert magic == b'glTF' and ver == 2 and total == len(b)
    n = struct.unpack_from('<I', b, 12)[0]
    g = json.loads(b[20:20 + n])
    m = struct.unpack_from('<I', b, 20 + n)[0]
    return g, memoryview(b)[28 + n:28 + n + m]


def view_bytes(g, buf, i):
    v = g['bufferViews'][i]
    o = v.get('byteOffset', 0)
    return bytes(buf[o:o + v['byteLength']])


def accessor(g, buf, k):
    a = g['accessors'][k]
    v = g['bufferViews'][a['bufferView']]
    c = NC[a['type']]
    dt = np.dtype(CT[a['componentType']])
    assert v.get('byteStride', dt.itemsize * c) == dt.itemsize * c
    return np.frombuffer(buf, dt, count=a['count'] * c, offset=v.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, c).copy()


class GlbWriter:
    def __init__(self):
        self.buf = bytearray(); self.views = []; self.accs = []

    def view(self, data, target=None):
        while len(self.buf) % 4: self.buf.append(0)
        v = {'buffer': 0, 'byteOffset': len(self.buf), 'byteLength': len(data)}
        if target: v['target'] = target
        self.views.append(v); self.buf.extend(data); return len(self.views) - 1

    def acc(self, a, typ, comp, target=None, minmax=False, normalized=False):
        a = np.ascontiguousarray(a)
        e = {'bufferView': self.view(a.tobytes(), target), 'componentType': comp, 'count': len(a), 'type': typ}
        if minmax: e.update(min=a.min(0).tolist(), max=a.max(0).tolist())
        if normalized: e['normalized'] = True
        self.accs.append(e); return len(self.accs) - 1

    def copy(self, g, buf, k):
        """別の GLB の accessor を写す（min・max も）"""
        a = dict(g['accessors'][k])
        data = accessor(g, buf, k)
        a['bufferView'] = self.view(data.tobytes())
        a.pop('byteOffset', None)
        self.accs.append(a); return len(self.accs) - 1

    def sparse(self, d):
        """モーフのずれ（ほとんど 0）を、疎な accessor で"""
        nz = np.where(np.abs(d).max(1) > 1e-6)[0].astype('<u4')
        e = {'count': len(d), 'type': 'VEC3', 'componentType': 5126, 'min': d.min(0).tolist(), 'max': d.max(0).tolist()}
        if len(nz):  # 全部 0 なら、bufferView の無い accessor（glTF では 0 で埋まる）
            e['sparse'] = {'count': int(len(nz)), 'indices': {'bufferView': self.view(nz.tobytes()), 'componentType': 5125},
                           'values': {'bufferView': self.view(np.ascontiguousarray(d[nz].astype('<f4')).tobytes())}}
        self.accs.append(e); return len(self.accs) - 1

    def save(self, path, g):
        while len(self.buf) % 4: self.buf.append(0)
        g['buffers'] = [{'byteLength': len(self.buf)}]; g['bufferViews'] = self.views; g['accessors'] = self.accs
        js = json.dumps(g, separators=(',', ':'), ensure_ascii=False).encode(); js += b' ' * ((-len(js)) % 4)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, 'wb') as o:
            o.write(struct.pack('<4sII', b'glTF', 2, 28 + len(js) + len(self.buf)))
            o.write(struct.pack('<I4s', len(js), b'JSON')); o.write(js)
            o.write(struct.pack('<I4s', len(self.buf), b'BIN\0')); o.write(self.buf)


# ------------------------------------------------------------------ 元のモデルと骨
def load_source():
    assert hashlib.sha256(SRC.read_bytes()).hexdigest() == SRC_SHA, f'{SRC.name} のハッシュが違う（差し替えたら SRC_SHA と、この道具の点の表を合わせ直す）'
    g, buf = read_glb(SRC)
    pr = g['meshes'][0]['primitives'][0]
    V = accessor(g, buf, pr['attributes']['POSITION']).astype(np.float64) * SCALE
    V[:, 0] -= (V[:, 0].max() + V[:, 0].min()) / 2
    V[:, 1] -= V[:, 1].min()
    UV = accessor(g, buf, pr['attributes']['TEXCOORD_0'])
    F = accessor(g, buf, pr['indices']).reshape(-1, 3).astype(np.int64)
    images = [view_bytes(g, buf, im['bufferView']) for im in g['images']]
    return V, UV, F, images


def world_matrices(g):
    def local(n):
        M = np.eye(4)
        x, y, z, w = n.get('rotation', [0, 0, 0, 1])
        R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
        M[:3, :3] = R @ np.diag(n.get('scale', [1, 1, 1])); M[:3, 3] = n.get('translation', [0, 0, 0]); return M
    par = {c: i for i, n in enumerate(g['nodes']) for c in n.get('children', [])}
    W = {}
    def w(i):
        if i not in W: W[i] = (w(par[i]) if i in par else np.eye(4)) @ local(g['nodes'][i])
        return W[i]
    for i in range(len(g['nodes'])): w(i)
    return W


def load_rig(path):
    g, buf = read_glb(path)
    sk = g['skins'][0]
    assert len(sk['joints']) == JOINTS and len(g['animations']) == CLIPS, (len(sk['joints']), len(g['animations']))
    W = world_matrices(g)
    names = [g['nodes'][j]['name'] for j in sk['joints']]
    JP = np.array([W[j][:3, 3] for j in sk['joints']])
    # 基準の姿勢 = 骨を付けた時の姿勢（逆行列と合う）
    ibm = accessor(g, buf, sk['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1)
    assert max(np.abs(ibm[i] @ W[j] - np.eye(4)).max() for i, j in enumerate(sk['joints'])) < 1e-4
    return g, buf, names, JP


# ------------------------------------------------------------------ 形を骨の基準の姿勢へ
def belly_line(V):
    zs = np.arange(-6.8, 6.9, 0.05)
    lo = np.full(len(zs), np.nan)
    core = np.abs(V[:, 0]) < 0.45
    for i, z in enumerate(zs):
        s = V[core & (np.abs(V[:, 2] - z) < 0.05), 1]
        if len(s): lo[i] = s.min()
    ok = ~np.isnan(lo)
    lo = np.interp(zs, zs[ok], lo[ok])
    lo = np.where(zs > 3.6, np.interp(3.6, zs, lo), lo)   # 首から前（浮いた喉）は、そのまま
    return zs, gaussian_filter1d(lo, 6)                    # 0.3m でならす


def body_warp(V, zs, lo):
    x, y, z = V[:, 0], V[:, 1], V[:, 2]
    zr = np.interp(z, Z_BODY[:, 0], Z_BODY[:, 1])
    slope = (Z_BODY[-1, 1] - Z_BODY[-2, 1]) / (Z_BODY[-1, 0] - Z_BODY[-2, 0])
    zr = np.where(z > Z_BODY[-1, 0], Z_BODY[-1, 1] + (z - Z_BODY[-1, 0]) * slope, zr)
    zr = np.where(z < Z_BODY[0, 0], Z_BODY[0, 1] + (z - Z_BODY[0, 0]), zr)
    k = K_BODY + (1.0 - K_BODY) * smooth(z, 3.0, 3.8)
    return np.c_[k * x, k * (y - np.interp(z, zs, lo)) + CLEAR, zr]


def head_warp(V):
    dh = SNOUT_H - CORNER_H; dr = SNOUT_R - CORNER_R
    th = np.arctan2(dr[1], dr[0]) - np.arctan2(dh[1], dh[0])
    s = np.linalg.norm(dr) / np.linalg.norm(dh)
    c, sn = np.cos(th), np.sin(th)
    dz = V[:, 2] - CORNER_H[0]; dy = V[:, 1] - CORNER_H[1]
    return np.c_[V[:, 0] * s, CORNER_R[1] + s * (sn * dz + c * dy), CORNER_R[0] + s * (c * dz - sn * dy)]


def arm_weight(V):
    x, y, z = np.abs(V[:, 0]), V[:, 1], V[:, 2]
    lo = np.where(z > 4.25, 0.62, 0.80)
    return smooth(x, lo, lo + 0.2) * smooth(z, 3.25, 3.6) * (1 - smooth(y, 1.45, 1.65))


def warp(V):
    zs, lo = belly_line(V)
    t = smooth(V[:, 2], 4.3, 4.95)[:, None]
    T = body_warp(V, zs, lo) * (1 - t) + head_warp(V) * t
    a = arm_weight(V)
    out = T.copy()
    for sg in (1, -1):
        sel = (np.sign(V[:, 0]) == sg) & (a > 0)
        src = [np.array(ARM_H[k]) * [sg, 1, 1] for k in ARM_H]
        dst = [np.array(ARM_R[k]) * [sg, 1, 1] for k in ARM_H]
        ring = np.where((np.sign(V[:, 0]) == sg) & (a > 0.02) & (a < 0.35))[0]
        ring = np.random.default_rng(3).choice(ring, min(len(ring), 160), replace=False)
        src = np.r_[np.array(src), V[ring]]; dst = np.r_[np.array(dst), T[ring]]
        f = RBFInterpolator(src, dst - src, kernel='thin_plate_spline', smoothing=1e-3)
        w = a[sel][:, None]
        out[sel] = T[sel] * (1 - w) + (V[sel] + f(V[sel])) * w
    return out, a


# ------------------------------------------------------------------ 口
def lip_y(z):
    return CORNER_H[1] + (z - CORNER_H[0]) * (SNOUT_H[1] - CORNER_H[1]) / (SNOUT_H[0] - CORNER_H[0])


def split_mouth(V, F):
    """口の線で面を分け、両方の側が使う頂点を複製する（口の角より前だけ。口の角の後ろは切らない）"""
    cen = V[F].mean(1)
    fj = (cen[:, 1] < lip_y(np.maximum(cen[:, 2], CORNER_H[0]))) & (np.abs(cen[:, 0]) < HEAD_HALF) & (cen[:, 2] > CORNER_H[0] - 0.8) & (cen[:, 2] < JAW_FRONT)
    n = len(V)
    used_j = np.zeros(n, bool); used_h = np.zeros(n, bool)
    used_j[F[fj].ravel()] = True; used_h[F[~fj].ravel()] = True
    both = np.where(used_j & used_h & (V[:, 2] >= CORNER_H[0] - 0.01))[0]
    dup = np.full(n, -1); dup[both] = n + np.arange(len(both))
    F2 = F.copy()
    sel = fj[:, None] & (dup[F] >= 0)
    F2[sel] = dup[F][sel]
    src = np.r_[np.arange(n), both]
    jaw = np.zeros(len(src), bool)
    jaw[np.unique(F2[fj].ravel())] = True
    jaw &= (V[src][:, 2] >= CORNER_H[0] - 0.01) | (np.arange(len(src)) >= n)
    return src, F2, jaw


def boundary_edges(F, keys):
    _, inv = np.unique(keys, axis=0, return_inverse=True)
    inv = inv.ravel()
    Fw = inv[F]
    E = np.r_[Fw[:, [0, 1]], Fw[:, [1, 2]], Fw[:, [2, 0]]]
    Eo = np.r_[F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]
    _, idx, cnt = np.unique(np.sort(E, 1), axis=0, return_index=True, return_counts=True)
    return Eo[idx[cnt == 1]]


def cone(base, axis, r, n=6):
    a = axis / np.linalg.norm(axis)
    u = np.cross(a, [1, 0, 0]); u /= np.linalg.norm(u); v = np.cross(a, u)
    ring = [base + r * (np.cos(t) * u + np.sin(t) * v) for t in np.linspace(0, 2 * np.pi, n, endpoint=False)]
    return np.array(ring + [base + axis, base]), np.array([[i, (i + 1) % n, n] for i in range(n)] + [[(i + 1) % n, i, n + 1] for i in range(n)])


def mouth_parts(R, H, F, jaw, keys):
    """口の中の天井（頭）・床（下あご）と、歯。返す: [(名前, 頂点, 面, 骨 'head'|'jaw')]"""
    E = boundary_edges(F, keys)
    m = H[E].mean(1)
    E = E[(m[:, 2] > CORNER_H[0] - 0.02) & (m[:, 2] < JAW_FRONT + 0.06) & (np.abs(m[:, 0]) < HEAD_HALF) & (np.abs(m[:, 1] - lip_y(m[:, 2])) < 0.14)]
    out = []
    for side, jflag, dy in (('head', False, 0.035), ('jaw', True, -0.03)):
        e = E[jaw[E[:, 0]] == jflag]
        Pq = []; Fq = []
        for a, b in e:
            pa, pb = R[a], R[b]
            ma = np.array([0, pa[1] + dy, pa[2]]); mb = np.array([0, pb[1] + dy, pb[2]])
            pa = pa + (ma - pa) * 0.06; pb = pb + (mb - pb) * 0.06
            k = len(Pq); Pq += [pa, pb, mb, ma]; Fq += [[k, k + 1, k + 2], [k, k + 2, k + 3]]
        out.append(('inner_' + side, np.array(Pq), np.array(Fq), side))
        T = []; TF = []; n0 = 0
        last = {1: -99.0, -1: -99.0}
        for p in R[np.unique(e.ravel())][np.argsort(R[np.unique(e.ravel())][:, 2])]:
            sg = 1 if p[0] >= 0 else -1
            if p[2] - last[sg] < 0.075 or abs(p[0]) < 0.04: continue
            last[sg] = p[2]
            L = 0.07 + 0.05 * np.clip((5.2 - p[2]) / 1.6, 0, 1)
            cp, cf = cone(p + np.array([-0.08 * sg, 0.015 if side == 'jaw' else -0.015, 0]), np.array([-0.01 * sg, -L if side == 'head' else L, 0.012]), 0.022)
            T.append(cp); TF.append(cf + n0); n0 += len(cp)
        out.append(('teeth_' + side, np.concatenate(T), np.concatenate(TF), side))
    return out


# ------------------------------------------------------------------ 重み
def seg_dist(X, a, b):
    ab = b - a
    t = np.clip(((X - a) @ ab) / max(ab @ ab, 1e-12), 0, 1)
    return np.linalg.norm(X - (a + t[:, None] * ab), axis=1)


def weights(R, H, jaw, a, names, JP):
    idx = {n: i for i, n in enumerate(names)}
    n = len(R); W = np.zeros((n, len(names)))
    # 背骨と尾: z の区間で分け、継ぎ目で混ぜる。tail_k → tail_{k+1} の区間は tail_k、tail_01 → 胸 は body
    chain = ['tail_%02d' % k for k in range(25, 0, -1)] + ['body', 'chest', 'neck', 'head']
    zj = [JP[idx[c]][2] for c in chain]
    owners = [(-99.0, zj[0], 'tail_25')]
    for i in range(len(chain) - 1):
        c0, c1 = chain[i], chain[i + 1]
        owners.append((zj[i], zj[i + 1], 'body' if c0 == 'tail_01' else (c1 if c0.startswith('tail') else c0)))
    owners.append((zj[-1], 99.0, 'head'))
    z = R[:, 2]
    for z0, z1, b in owners:
        bw = 0.35 * min(z1 - z0, 0.8)
        W[:, idx[b]] += smooth(z, z0 - bw, z0 + bw) * (1 - smooth(z, z1 - bw, z1 + bw))
    W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
    # 下あご。口の角の後ろ（喉）は、jaw から頭へ混ぜる
    hz = H[:, 2]
    jw = np.where(jaw, 1.0, 0.0)
    throat = (~jaw) & (hz > CORNER_H[0] - 0.45) & (hz <= CORNER_H[0] + 0.05) & (H[:, 1] < CORNER_H[1] - 0.05) & (np.abs(H[:, 0]) < HEAD_HALF)
    jw = np.where(throat, 0.85 * smooth(hz, CORNER_H[0] - 0.45, CORNER_H[0]), jw)
    W = W * (1 - jw[:, None]); W[:, idx['jaw']] += jw
    # 眉の角: 頭の上の左右の角（頭の部位を壊すと、描画が brow の骨を縮める）
    for s, sg in (('l', 1), ('r', -1)):
        bw = smooth(sg * R[:, 0], 0.12, 0.3) * smooth(R[:, 1], 1.15, 1.45) * smooth(R[:, 2], 3.25, 3.6) * (1 - smooth(R[:, 2], 4.5, 4.9)) * (1 - jw)
        W = W * (1 - bw[:, None]); W[:, idx['brow_' + s]] += bw
    # 前脚: 骨の線分への近さ（太さで割る）
    for s, sg in (('l', 1), ('r', -1)):
        sel = (np.sign(H[:, 0]) == sg) & (a > 0)
        J = lambda nm: JP[idx[nm]]
        segs = [('shoulder_' + s, J('shoulder_' + s), J('upper_' + s), 0.45), ('upper_' + s, J('upper_' + s), J('elbow_' + s), 0.4),
                ('elbow_' + s, J('elbow_' + s), J('wrist_' + s), 0.3), ('wrist_' + s, J('wrist_' + s), J('palm_' + s), 0.22),
                ('palm_' + s, J('palm_' + s), np.mean([J('digit_%d_%s' % (k, s)) for k in range(1, 5)], 0), 0.16)]
        for k in range(1, 5):
            d, c = J('digit_%d_%s' % (k, s)), J('claw_%d_%s' % (k, s))
            segs += [('digit_%d_%s' % (k, s), d, c, 0.07), ('claw_%d_%s' % (k, s), c, c + np.array([0.03 * sg, -0.07, 0.3]), 0.05)]
        Rs = R[sel]
        D = np.stack([seg_dist(Rs, p, q) / r for _, p, q, r in segs], 1)
        k3 = np.argsort(D, 1)[:, :3]
        wk = 1 / np.maximum(np.take_along_axis(D, k3, 1), 0.05) ** 4
        wk /= wk.sum(1, keepdims=True)
        A = np.zeros((sel.sum(), len(names)))
        bones = np.array([idx[b] for b, *_ in segs])
        for c in range(3): np.add.at(A, (np.arange(len(k3)), bones[k3[:, c]]), wk[:, c])
        aa = a[sel][:, None]
        W[sel] = W[sel] * (1 - aa) + A * aa
    return W


def smooth_weights(W, F, keys, iters=4):
    _, inv = np.unique(keys, axis=0, return_inverse=True)
    inv = inv.ravel(); m = inv.max() + 1
    E = inv[np.r_[F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]]
    E = E[E[:, 0] != E[:, 1]]; E = np.r_[E, E[:, ::-1]]
    deg = np.maximum(np.bincount(E[:, 0], minlength=m), 1).astype(float)
    Wm = np.zeros((m, W.shape[1])); np.add.at(Wm, inv, W); Wm /= np.bincount(inv, minlength=m)[:, None]
    for _ in range(iters):
        s = np.zeros_like(Wm); np.add.at(s, E[:, 0], Wm[E[:, 1]])
        Wm = 0.5 * Wm + 0.5 * s / deg[:, None]
    return Wm[inv]


def top4(W):
    k = np.argsort(-W, 1)[:, :4]
    w = np.take_along_axis(W, k, 1)
    w[w < 0.01] = 0
    k = np.where(w > 0, k, 0)
    w /= w.sum(1, keepdims=True)
    return k.astype('<u2'), w.astype('<f4')


def normals(P, F, keys=None):
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    if keys is None:
        inv = np.arange(len(P))
    else:
        _, inv = np.unique(keys, axis=0, return_inverse=True); inv = inv.ravel()
    N = np.zeros((inv.max() + 1, 3))
    for c in range(3): np.add.at(N, inv[F[:, c]], fn)
    N = N[inv]
    return (N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)).astype('<f4')


# ------------------------------------------------------------------ 書き出し
def write(path, g0, buf0, prims, images, extras):
    """prims: [(名前, 材質の番号, dict(P,N,UV?,J,W,F,morph?))]。骨と動きは、delvas_game.glb の節・skin・animations を写す"""
    g = GlbWriter()
    sk0 = g0['skins'][0]
    nodes = [dict(n) for n in g0['nodes'] if 'mesh' not in n]
    mesh_node = next(i for i, n in enumerate(g0['nodes']) if 'mesh' in n)
    assert mesh_node == len(nodes), '形の節は、骨の節の後ろ（delvas_game.glb の並び）'
    primitives = []
    for name, mat, d in prims:
        at = {'POSITION': g.acc(d['P'].astype('<f4'), 'VEC3', 5126, 34962, True), 'NORMAL': g.acc(d['N'], 'VEC3', 5126, 34962)}
        if 'UV' in d: at['TEXCOORD_0'] = g.acc(d['UV'].astype('<f4'), 'VEC2', 5126, 34962)
        at['JOINTS_0'] = g.acc(d['J'], 'VEC4', 5123, 34962)
        at['WEIGHTS_0'] = g.acc(d['W'], 'VEC4', 5126, 34962)
        pr = {'attributes': at, 'indices': g.acc(d['F'].astype('<u4').reshape(-1), 'SCALAR', 5125, 34963), 'material': mat,
              'targets': [{'POSITION': g.sparse(d.get('morph', np.zeros((len(d['P']), 3))).astype('<f4'))}], 'extras': {'name': name}}
        primitives.append(pr)
    nodes.append({'name': 'Delvas_hi3d', 'mesh': 0, 'skin': 0})
    skin = {'joints': sk0['joints'], 'inverseBindMatrices': g.copy(g0, buf0, sk0['inverseBindMatrices']), 'skeleton': sk0.get('skeleton', 0), 'name': sk0.get('name', 'delvas')}
    anims = []
    cache = {}
    for a in g0['animations']:
        samplers = []
        for s in a['samplers']:
            for key in ('input', 'output'):
                if s[key] not in cache: cache[s[key]] = g.copy(g0, buf0, s[key])
            samplers.append({'input': cache[s['input']], 'output': cache[s['output']], 'interpolation': s.get('interpolation', 'LINEAR')})
        na = {'name': a['name'], 'channels': a['channels'], 'samplers': samplers}
        if 'extras' in a: na['extras'] = a['extras']
        anims.append(na)
    imgs = [{'bufferView': g.view(d), 'mimeType': 'image/jpeg'} for d in images]
    pbr = lambda name: {'name': name, 'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicRoughnessTexture': {'index': 1}, 'metallicFactor': 1.0, 'roughnessFactor': 1.0}}
    materials = [pbr('hi3d'), pbr('shell'),
                 {'name': 'mouth', 'doubleSided': True, 'pbrMetallicRoughness': {'baseColorFactor': [0.42, 0.12, 0.13, 1], 'metallicFactor': 0, 'roughnessFactor': 0.55}},
                 {'name': 'tooth', 'pbrMetallicRoughness': {'baseColorFactor': [0.86, 0.82, 0.70, 1], 'metallicFactor': 0, 'roughnessFactor': 0.4}}]
    g.save(path, {
        'asset': {'version': '2.0', 'generator': 'Kari tools/delvas/hi3d_build.py'}, 'scene': 0,
        'scenes': [{'nodes': [*g0['scenes'][0]['nodes'][:-1], len(nodes) - 1]}],
        'nodes': nodes, 'meshes': [{'name': 'Delvas_hi3d', 'primitives': primitives, 'weights': [0.0], 'extras': {'targetNames': ['back_broken'], **extras}}],
        'skins': [skin], 'animations': anims, 'materials': materials,
        'samplers': [{'magFilter': 9729, 'minFilter': 9987, 'wrapS': 33071, 'wrapT': 33071}],
        'textures': [{'source': 0, 'sampler': 0}, {'source': 1, 'sampler': 0}], 'images': imgs,
    })


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--game', type=Path, default=GAME)
    ap.add_argument('--out', type=Path, default=OUT)
    ap.add_argument('--debug', type=Path, help='確かめ用に、途中の値を npz へ')
    args = ap.parse_args()
    V, UV, F, images = load_source()
    g0, buf0, names, JP = load_rig(args.game)
    print(f'元のモデル: 頂点 {len(V)}・三角形 {len(F)}', flush=True)
    src, F2, jaw = split_mouth(V, F)
    H = V[src]; UV2 = UV[src]
    R, a = warp(H)
    keys = np.c_[np.round(H * 2000).astype(np.int64), jaw.astype(np.int64)]
    W = smooth_weights(weights(R, H, jaw, a, names, JP), F2, keys)
    J4, W4 = top4(W)
    N = normals(R, F2, keys)
    # 背殻の鱗板: 面の中心が高い所 → 材質 shell
    cen = R[F2].mean(1)
    shell_f = (cen[:, 1] > SHELL_Y) & (cen[:, 2] > SHELL_Z[0]) & (cen[:, 2] < SHELL_Z[1]) & (np.abs(cen[:, 0]) < 1.2)
    drop = SHELL_DROP * smooth(R[:, 1], SHELL_Y, SHELL_Y + 0.25) * smooth(R[:, 2], SHELL_Z[0], SHELL_Z[0] + 0.4) * (1 - smooth(R[:, 2], SHELL_Z[1] - 0.4, SHELL_Z[1]))
    morph = np.zeros_like(R); morph[:, 1] = -drop * (R[:, 1] - SHELL_Y)
    prims = []
    for name, mat, fsel in (('hi3d', 0, ~shell_f), ('shell', 1, shell_f)):
        used = np.unique(F2[fsel].ravel()); remap = np.full(len(R), -1); remap[used] = np.arange(len(used))
        prims.append((name, mat, {'P': R[used], 'N': N[used], 'UV': UV2[used], 'J': J4[used], 'W': W4[used], 'F': remap[F2[fsel]], 'morph': morph[used]}))
    idx = {n: i for i, n in enumerate(names)}
    for name, Pm, Fm, side in mouth_parts(R, H, F2, jaw, keys):
        j = np.zeros((len(Pm), 4), '<u2'); j[:, 0] = idx[side]
        w = np.zeros((len(Pm), 4), '<f4'); w[:, 0] = 1
        prims.append((name, 2 if name.startswith('inner') else 3, {'P': Pm, 'N': normals(Pm, Fm), 'J': j, 'W': w, 'F': Fm}))
    tris = sum(len(d['F']) for *_, d in prims)
    extras = {'source': SRC.name, 'sourceSha256': SRC_SHA, 'triangles': int(tris)}
    write(args.out, g0, buf0, prims, images, extras)
    print(json.dumps({'out': str(args.out.relative_to(ROOT) if args.out.is_relative_to(ROOT) else args.out), 'triangles': int(tris), 'vertices': int(sum(len(d['P']) for *_, d in prims)),
                      'shellTriangles': int(shell_f.sum()), 'jawVertices': int(jaw.sum()), 'bytes': args.out.stat().st_size}, ensure_ascii=False), flush=True)
    if args.debug:
        np.savez(args.debug, R=R, F=F2, UV=UV2, J4=J4, W4=W4, H=H, jaw=jaw, a=a, shell=shell_f)


if __name__ == '__main__':
    main()
