#!/usr/bin/env python3
"""ガルドロスの Hi3D モデル（利用者が Hi3D で作った、骨の無い静止モデル）を、いまの骨 79 本へ付けて、ゲームが読む GLB を作る。

  入力: art-source/monster/galdros/hi3d/galdros_hi3d_review.glb（利用者の ZIP。ChatGPT が 18 万三角形・絵 2K へ減らしたもの。SHA-256 を照合する）
        tools/galdros/rig_rest.json（骨の基準の姿勢。src/render/galdrosRig.ts と同じことを tests/galdros-hi3d.test.ts が確かめる）
  出力: public/assets/models/monsters/galdros_hi3d.glb（リポジトリに入れない。npm run galdros:build）

やること（numpy・scipy・Pillow だけ。Blender は要らない）:
  1. モデルの関節の位置（下の LANDMARKS。モデルの座標）と、骨ごとの太さから、頂点の重みを決める
     （体の中を通る近さ = ボクセルの中の最短の道のり。腹の皮が、近くの脚の骨に付かないように）
  2. モデルは歩いている途中の姿（脚が前後にずれ、尾が左へ曲がり、頭が低い）なので、骨の基準の姿勢へ合わせる
     （骨ごとの剛体の動きを、重みで混ぜる。形は伸ばさない: 脚・頭・尾は、向きと位置だけを変える）
  3. 尾を切る所で形を分け、切り口のふたを付ける。切り落とした先は、別の形（tail_drop）
  4. 口を、くちびるの線で上下に分け、口の中のふたを付ける（あごが開く）
  5. 頭の岩・背の岩を壊した形（モーフ 2 つ）、部位の番号（_PART）、岩の印（_ROCK）

骨の名前・数・並び・基準の位置は変えない（戦闘の追従の表は、これまでの体から作ったもののまま）。
"""
from __future__ import annotations

import hashlib
import io
import json
import pathlib
import struct
import sys

import numpy as np
from scipy import ndimage, sparse
from scipy.sparse import csgraph

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / 'art-source/monster/galdros/hi3d/galdros_hi3d_review.glb'
SRC_SHA = 'fc7500f35ff9e8e576457496c69e6c8e2878312aaad032e7bfba97172fe3507d'
RIG = ROOT / 'tools/galdros/rig_rest.json'
OUT = ROOT / 'public/assets/models/monsters/galdros_hi3d.glb'
DEBUG = ROOT / 'tools/out/galdros_hi3d'

# ---------------------------------------------------------------- モデルの関節（モデルの座標。m。+Y 上・+Z 頭・+X 左）
# 絵に格子を重ねて読んだ値（docs/spec.md の 39 章）。脚は、付け根（hip）・ひじ／ひざ（knee）・手首／足首（ankle。高さは骨と同じ 0.2）・
# 指の付け根（toe）・指の先（tip）。モデルは歩いている途中の姿なので、4 本とも違う。
LEGS = {
    'fore_l': dict(side=1, hip=(0.66, 1.05, 1.08), knee=(0.80, 0.66, 1.00), ankle=(0.88, 0.20, 1.50), toe=(0.92, 0.07, 1.68), tip=(0.96, 0.04, 1.86)),
    'fore_r': dict(side=-1, hip=(-0.66, 1.05, 0.95), knee=(-0.86, 0.70, 0.85), ankle=(-0.80, 0.20, 1.22), toe=(-0.80, 0.07, 1.42), tip=(-0.80, 0.04, 1.62)),
    'hind_l': dict(side=1, hip=(0.60, 1.15, -0.58), knee=(0.80, 0.68, -0.22), ankle=(0.86, 0.20, -0.55), toe=(0.90, 0.07, -0.38), tip=(0.92, 0.04, -0.20)),
    'hind_r': dict(side=-1, hip=(-0.60, 1.15, -0.80), knee=(-0.70, 0.66, -0.62), ankle=(-0.74, 0.20, -1.15), toe=(-0.72, 0.07, -0.95), tip=(-0.70, 0.04, -0.80)),
}
# 脚の骨の名前（付け根・下の節・足首・足の前半分）
LEG_BONES = {
    'fore_l': ('fore_upper_l', 'fore_lower_l', 'wrist_l', 'palm_l'),
    'fore_r': ('fore_upper_r', 'fore_lower_r', 'wrist_r', 'palm_r'),
    'hind_l': ('hind_upper_l', 'hind_lower_l', 'hock_l', 'metatarsus_l'),
    'hind_r': ('hind_upper_r', 'hind_lower_r', 'hock_r', 'metatarsus_r'),
}
# 合わせた後の、足の中心の横の位置（左右をそろえる。骨の足は ±1.1・±1.04 で、モデルの脚は、それより内側に付いたまま）
FOOT_X = {'fore': 1.04, 'hind': 0.98}
# 胴の関節（モデルの z）。骨の z（-0.95・-0.35・0・0.35・0.95）へ、前後に少し伸ばして合わせる
TRUNK_Z = {'pelvis': -0.75, 'lumbar': -0.20, 'body': 0.12, 'thorax': 0.45, 'chest': 1.00}
TRUNK_Y = 1.20
# 首・頭・あご（モデルの座標）と、合わせた後に骨から下げておく高さ（頭を骨の高さまで上げると、首が伸びすぎる）
HEAD = dict(neck_01=(0, 1.20, 1.36), neck_02=(0, 1.18, 1.53), head=(0, 1.15, 1.68), jaw=(0, 1.00, 1.74), nose=(0, 1.05, 2.40), chin=(0, 0.86, 2.25))
HEAD_DROP = dict(neck_01=0.06, neck_02=0.10, head=0.12)
# 尾: 付け根と、先の塊の中心（モデルの z）。間は、断面の中心をたどる
TAIL_ROOT_Z, TAIL_CLUB_Z = -1.36, -2.98
TAIL_END_Z = -3.40
# 骨の太さ（体の中を通る道のりを、これで割って比べる。太い骨ほど、遠くの皮まで受け持つ）
RADIUS = {'trunk': 0.78, 'neck': 0.55, 'head': 0.42, 'jaw': 0.30, 'tail': (0.42, 0.24), 'club': 0.36, 'upper': 0.36, 'lower': 0.27, 'foot': 0.24, 'toe': 0.20}
POWER = 6.0
VOXEL = 0.03
# ---- 大きさ（v0.97.0。利用者の指示 2026-11-30「モンスター小さくなりすぎ。ちゃんと原画やモデルと同じ大きさにして」。docs/spec.md の 39.5、D-206）
# 届いたモデルは、全長を 5.8m に合わせて縮めてある。首と尾が長い分、胴が小さく、設定図 v1（全長 5.8m・全高 2.45m・全幅 3.2m）に比べて、
# 胴の幅は 6 割、背の高さは 0.25m 低く、頭は 0.4m 低かった。骨の位置は変えずに、骨ごとの動きに、大きさの合わせを足す（全長は変わらない）。
SIZE = dict(
    trunk_widen=1.50,           # 胴の横幅（x）。肩と腰の付け根が、骨の付け根（±1.0・±0.95）の所へ来る
    trunk_raise=0.25,           # 胴を持ち上げる高さ（背の頂 2.48m。設定図は 2.46m）
    neck_widen=(1.30, 1.15),    # 首の横幅（neck_01・neck_02）
    neck_lift=(0.20, 0.30),     # 首を、骨の高さから上げる量（neck_01・neck_02）
    head_scale=1.20,            # 頭とあごの大きさ（設定図の頭は、モデルの頭の約 1.2 倍）
    head_lift=0.18,             # 頭を、骨の高さから上げる量（頭の岩の上端 約 2.1m。設定図と同じ）
    head_back=0.22,             # 頭を、骨より後ろへ置く量（大きくした頭の口先が、設定図の口先 +2.4m より前へ出ないように）
    leg_thick=1.30,             # 脚の太さ（節の向きに直交する向き）と、足の大きさ
    tail_thick=(1.30, 1.00),    # 尾の太さ（付け根 → 先）
)
# 口（モデルの座標）: くちびるの線は、口の角 (z = MOUTH_END) から前へ、少し下がる。前は、上のくちばしの鉤の後ろで下へ折れる
MOUTH_END, MOUTH_FRONT = 1.78, 2.17
LIP_Y, LIP_SLOPE = 0.975, -0.125
# 尾を切る節（この節から先が、切り落とされる。src/render/galdrosRig.ts の CUT = 4 と同じ）
CUT_BONE = 'tail_05'
# 部位の番号（public/data/monsters/galdros.json の parts の並び。命中の光りに使う）
PARTS = {'head': 0, 'tail': 1, 'back': 2, 'foreleg': 3, 'hindleg': 4, 'body': 5}
# 壊した岩: 頭の岩は、この線（骨の基準の姿勢の座標。z → y）より上、背の岩は、胴の皮の殻（楕円）より上を、低くする
HEAD_BREAK, BACK_BREAK = 0.6, 0.5


def srgb(hexcolor):
    c = np.array([(hexcolor >> 16) & 255, (hexcolor >> 8) & 255, hexcolor & 255]) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


FLESH_RIM, FLESH_MID, FLESH_PALATE, FLESH_TONGUE = srgb(0x200b0a), srgb(0x3c1513), srgb(0x2a0e0d), srgb(0x6a302d)
CUT_RIM, CUT_MID, CUT_BONE_COLOR = srgb(0x3a1a16), srgb(0x6e2f2a), srgb(0xb9a58c)


# ---------------------------------------------------------------- GLB の読み書き
def read_glb(path: pathlib.Path):
    raw = path.read_bytes()
    magic, version, total = struct.unpack_from('<4sII', raw)
    assert (magic, version, total) == (b'glTF', 2, len(raw)), 'GLB ではない'
    n, typ = struct.unpack_from('<I4s', raw, 12)
    assert typ == b'JSON'
    doc = json.loads(raw[20:20 + n])
    blob = memoryview(raw)[28 + n:]
    return raw, doc, blob


def accessor(doc, blob, i):
    a = doc['accessors'][i]
    v = doc['bufferViews'][a['bufferView']]
    dt = {5126: '<f4', 5125: '<u4', 5123: '<u2', 5121: 'u1'}[a['componentType']]
    k = {'VEC4': 4, 'VEC3': 3, 'VEC2': 2, 'SCALAR': 1}[a['type']]
    return np.frombuffer(blob, dt, a['count'] * k, v.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, k).copy()


def load_source():
    raw, doc, blob = read_glb(SRC)
    sha = hashlib.sha256(raw).hexdigest()
    if sha != SRC_SHA:
        raise SystemExit(f'元のモデルのハッシュが違う: {sha}')
    pr = doc['meshes'][0]['primitives'][0]
    P = accessor(doc, blob, pr['attributes']['POSITION']).astype(np.float64)
    UV = accessor(doc, blob, pr['attributes']['TEXCOORD_0']).astype(np.float64)
    F = accessor(doc, blob, pr['indices']).reshape(-1, 3).astype(np.int64)
    images = []
    for im in doc['images']:
        v = doc['bufferViews'][im['bufferView']]
        images.append(bytes(blob[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']]))
    return P, UV, F, images


def load_rig():
    doc = json.loads(RIG.read_text())
    names = [b['name'] for b in doc['bones']]
    parent = [b['parent'] for b in doc['bones']]
    pos = np.array([b['pos'] for b in doc['bones']], dtype=np.float64)
    assert len(names) == 79 and len(set(names)) == 79
    return names, parent, pos


# ---------------------------------------------------------------- 形の道具
def weld(P):
    """同じ位置の頂点（絵の継ぎ目で分かれたもの）をまとめる。返すのは、まとめた位置と、元の頂点 → まとめた番号。"""
    key = np.round(P / 1e-5).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    return P[first], inv.reshape(-1)


def vertex_normals(P, F):
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    N = np.zeros_like(P)
    for k in range(3):
        np.add.at(N, F[:, k], n)
    ln = np.linalg.norm(N, axis=1, keepdims=True)
    return N / np.maximum(ln, 1e-12)


def graph_of(nv, F):
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    e = np.unique(np.sort(e, axis=1), axis=0)
    A = sparse.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(nv, nv))
    A = (A + A.T).tocsr()
    deg = np.asarray(A.sum(axis=1)).ravel()
    return A, deg


def smooth(values, A, deg, rounds, keep=0.5):
    """頂点の値を、となりの平均へ寄せる（rounds 回）。"""
    D = sparse.diags(1.0 / np.maximum(deg, 1))
    for _ in range(rounds):
        values = keep * values + (1 - keep) * (D @ (A @ values))
    return values


def rot_x(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def rot_between(a, b):
    """向き a を、向き b へ回す、いちばん小さい回転。"""
    a = a / np.linalg.norm(a)
    b = b / np.linalg.norm(b)
    v = np.cross(a, b)
    c = float(a @ b)
    if np.linalg.norm(v) < 1e-9:
        return np.eye(3)
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k / (1 + c)


def along(u_from, u_to, lo, hi):
    """向き u_from を u_to へ回し、その向きにだけ伸び縮みさせる動き（3×3）。伸び縮みは lo〜hi に収める。返すのは、動きと、伸び縮みの倍率。"""
    a = u_from / np.linalg.norm(u_from)
    s = float(np.clip(np.linalg.norm(u_to) / np.linalg.norm(u_from), lo, hi))
    return rot_between(u_from, u_to) @ (np.eye(3) + (s - 1) * np.outer(a, a)), s


def affine(R, pivot, to):
    """pivot の周りで R だけ回して、pivot を to へ運ぶ動き（4×4）。"""
    M = np.eye(4)
    M[:3, :3] = R
    M[:3, 3] = np.asarray(to) - R @ np.asarray(pivot)
    return M


# ---------------------------------------------------------------- 体の中のボクセル
class Solid:
    """モデルの中身のボクセル。体の中を通る道のりを測る。"""

    def __init__(self, P, F, h=VOXEL):
        self.h = h
        self.lo = P.min(0) - 3 * h
        dims = np.ceil((P.max(0) + 3 * h - self.lo) / h).astype(int) + 1
        shell = np.zeros(dims, dtype=bool)
        # 面の上に点を置く（三角形の辺は 2〜3cm なので、頂点・重心・辺の真ん中で、すき間は出ない）
        a, b, c = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]
        pts = np.concatenate([P, (a + b + c) / 3, (a + b) / 2, (b + c) / 2, (c + a) / 2])
        ix = self.index(pts)
        shell[ix[:, 0], ix[:, 1], ix[:, 2]] = True
        # 面を 1 ボクセル太らせてから中を埋め、同じだけ削って戻す（斜めのすき間から、外とつながらないように）
        fat = ndimage.binary_dilation(shell, iterations=1)
        filled = ndimage.binary_fill_holes(fat)
        self.solid = ndimage.binary_erosion(filled, iterations=1) | shell
        self.dims = dims

    def index(self, p):
        return np.floor((np.asarray(p) - self.lo) / self.h).astype(int)

    def add_segment(self, a, b):
        """骨の線を、中身へ足す（面の外へ出ている所があっても、道がつながるように）。返すのは、その線のボクセル。"""
        n = max(2, int(np.linalg.norm(np.asarray(b) - np.asarray(a)) / (self.h * 0.5)) + 1)
        pts = np.asarray(a)[None] + (np.asarray(b) - np.asarray(a))[None] * np.linspace(0, 1, n)[:, None]
        ix = np.unique(self.index(pts), axis=0)
        ix = np.clip(ix, 0, self.dims - 1)
        self.solid[ix[:, 0], ix[:, 1], ix[:, 2]] = True
        return ix

    def build_graph(self):
        s = self.solid
        self.id = -np.ones(s.shape, dtype=np.int64)
        self.id[s] = np.arange(int(s.sum()))
        n = int(s.sum())
        rows, cols, vals = [], [], []
        offs = [(dx, dy, dz) for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1) if (dx, dy, dz) > (0, 0, 0)]
        X, Y, Z = s.shape
        for dx, dy, dz in offs:
            a = self.id[max(0, -dx):X - max(0, dx), max(0, -dy):Y - max(0, dy), max(0, -dz):Z - max(0, dz)]
            b = self.id[max(0, dx):X - max(0, -dx), max(0, dy):Y - max(0, -dy), max(0, dz):Z - max(0, -dz)]
            m = (a >= 0) & (b >= 0)
            rows.append(a[m])
            cols.append(b[m])
            vals.append(np.full(int(m.sum()), self.h * np.sqrt(dx * dx + dy * dy + dz * dz)))
        G = sparse.coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(n, n))
        self.G = (G + G.T).tocsr()
        return n

    def distance_from(self, seeds):
        ids = self.id[seeds[:, 0], seeds[:, 1], seeds[:, 2]]
        ids = ids[ids >= 0]
        return csgraph.dijkstra(self.G, directed=False, indices=ids, min_only=True)

    def sample(self, field, P):
        """ボクセルごとの値を、頂点の位置で読む（中身の 8 つのとなりの、重み付きの平均）。"""
        g = (P - self.lo) / self.h - 0.5
        i0 = np.floor(g).astype(int)
        f = g - i0
        out = np.zeros(len(P))
        wsum = np.zeros(len(P))
        for dx in (0, 1):
            for dy in (0, 1):
                for dz in (0, 1):
                    ix = np.clip(i0 + [dx, dy, dz], 0, self.dims - 1)
                    vid = self.id[ix[:, 0], ix[:, 1], ix[:, 2]]
                    w = np.abs(1 - dx - f[:, 0]) * np.abs(1 - dy - f[:, 1]) * np.abs(1 - dz - f[:, 2]) + 1e-6
                    ok = vid >= 0
                    val = np.where(ok, field[np.maximum(vid, 0)], 0.0)
                    ok &= np.isfinite(val)
                    out += np.where(ok, w * val, 0.0)
                    wsum += np.where(ok, w, 0.0)
        # 中身のとなりが 1 つも無い頂点は、いちばん近い中身のボクセルの値
        bad = wsum <= 0
        res = np.where(bad, np.inf, out / np.maximum(wsum, 1e-12))
        return res


# ---------------------------------------------------------------- モデルの骨（重みを決める線）
def tail_centerline(P):
    """尾の断面の中心を、z ごとにたどる（左へ曲がっている）。返すのは、z → (x, y) を引く関数。"""
    zs = np.arange(TAIL_END_Z + 0.05, -1.0, 0.05)
    cx, cy = [], []
    for z in zs:
        m = np.abs(P[:, 2] - z) < 0.05
        if z > -1.5:
            m &= np.abs(P[:, 0]) < 0.6
            m &= P[:, 1] > 0.6
        q = P[m]
        cx.append((q[:, 0].min() + q[:, 0].max()) / 2)
        cy.append((q[:, 1].min() + q[:, 1].max()) / 2)
    cx = ndimage.gaussian_filter1d(np.array(cx), 2)
    cy = ndimage.gaussian_filter1d(np.array(cy), 2)
    return lambda z: np.array([np.interp(z, zs, cx), np.interp(z, zs, cy), z])


def mesh_skeleton(P, names, rest):
    """モデルの座標での、骨の位置（J）と、重みを決める線（segs: 骨の名前 → (a, b, 太さ)）。"""
    J: dict[str, np.ndarray] = {}
    segs: dict[str, tuple[np.ndarray, np.ndarray, float]] = {}
    idx = {n: i for i, n in enumerate(names)}
    # 胴
    for n, z in TRUNK_Z.items():
        J[n] = np.array([0.0, TRUNK_Y, z])
    tail = tail_centerline(P)
    tz = np.linspace(TAIL_ROOT_Z, TAIL_CLUB_Z, 8)
    for i, z in enumerate(tz):
        J[f'tail_0{i + 1}'] = tail(z)
    for n in ('neck_01', 'neck_02', 'head', 'jaw'):
        J[n] = np.array(HEAD[n], dtype=float)
    r = RADIUS
    segs['pelvis'] = (J['pelvis'], np.array([0, 1.1, TAIL_ROOT_Z + 0.12]), r['trunk'] * 0.9)
    segs['lumbar'] = (J['lumbar'], J['pelvis'], r['trunk'])
    segs['body'] = (J['lumbar'], J['thorax'], r['trunk'])
    segs['thorax'] = (J['thorax'], J['chest'], r['trunk'])
    segs['chest'] = (J['chest'], J['neck_01'] - [0, 0, 0.1], r['trunk'] * 0.92)
    segs['neck_01'] = (J['neck_01'], J['neck_02'], r['neck'])
    segs['neck_02'] = (J['neck_02'], J['head'], r['neck'] * 0.9)
    segs['head'] = (J['head'] + [0, 0.05, 0.05], np.array(HEAD['nose']) + [0, 0.12, -0.15], r['head'])
    segs['jaw'] = (J['jaw'] + [0, -0.06, 0.1], np.array(HEAD['chin']) + [0, 0.0, -0.08], r['jaw'])
    for i in range(8):
        a = J[f'tail_0{i + 1}']
        b = J[f'tail_0{i + 2}'] if i < 7 else tail(TAIL_END_Z + 0.2)
        t = i / 7
        rad = r['club'] if i == 7 else r['tail'][0] + (r['tail'][1] - r['tail'][0]) * t
        segs[f'tail_0{i + 1}'] = (a, b, rad)
    for leg, L in LEGS.items():
        up, lo, foot, toe = LEG_BONES[leg]
        hip, knee, ankle, toe_p, tip = (np.array(L[k], dtype=float) for k in ('hip', 'knee', 'ankle', 'toe', 'tip'))
        # 付け根の回る点: 高さは骨の付け根（モデルの肩・腰は、それより低い所にある）、前後と横はモデルの付け根。
        # 脚を振った時に、回る点の近くの皮が大きく動かないように、付け根の節は、この点から、ひじ／ひざまでの皮を受け持つ
        pivot = np.array([hip[0], rest[idx[up]][1], hip[2]])
        J[up], J[lo], J[foot], J[toe] = pivot, knee, ankle, toe_p
        segs[up] = (pivot + (knee - pivot) * 0.3, knee, r['upper'])
        segs[lo] = (knee, ankle, r['lower'])
        segs[foot] = (ankle, toe_p, r['foot'])
        segs[toe] = (toe_p, tip, r['toe'])
    return J, segs


# ---------------------------------------------------------------- 重み
def bind_weights(Pw, Fw, segs, names):
    solid = Solid(Pw, Fw)
    order = list(segs.keys())
    seeds = [solid.add_segment(a, b) for a, b, _ in segs.values()]
    n = solid.build_graph()
    print(f'  ボクセル {n}（{VOXEL * 100:.0f}cm。体積 {n * VOXEL ** 3:.2f} m³）', flush=True)
    D = np.zeros((len(Pw), len(order)))
    for k, s in enumerate(seeds):
        field = solid.distance_from(s)
        D[:, k] = solid.sample(field, Pw)
    # ボクセルで読めなかった頂点は、線までのまっすぐな近さ
    for k, (a, b, _) in enumerate(segs.values()):
        bad = ~np.isfinite(D[:, k])
        if bad.any():
            D[bad, k] = seg_dist(Pw[bad], a, b)
    rad = np.array([s[2] for s in segs.values()])
    rel = np.maximum(D, 0.01) / rad[None]
    W = (rel.min(axis=1, keepdims=True) / rel) ** POWER
    W /= W.sum(axis=1, keepdims=True)
    idx = {nm: i for i, nm in enumerate(names)}
    full = np.zeros((len(Pw), len(names)))
    for k, nm in enumerate(order):
        full[:, idx[nm]] = W[:, k]
    return full, D, order


def seg_dist(P, a, b):
    ab = b - a
    t = np.clip(((P - a) @ ab) / max(float(ab @ ab), 1e-12), 0, 1)
    return np.linalg.norm(P - (a + t[:, None] * ab), axis=1)


def split_shoulder(W, Pw, J, names):
    """前脚の付け根の節の重みを、回る点に近い側は肩甲へ分ける。
    腕を高く振り上げた時（前脚叩き: 付け根の周りで 140° ほど回る）に、肩の皮が 1 段でつぶれないように、胴 → 肩甲（半分の回り）→ 付け根の節の 2 段で曲げる。"""
    idx = {n: i for i, n in enumerate(names)}
    for side in ('l', 'r'):
        up, lo, sc = idx[f'fore_upper_{side}'], f'fore_lower_{side}', idx[f'scapula_{side}']
        pivot, knee = J[f'fore_upper_{side}'], J[lo]
        u = knee - pivot
        t = np.clip(((Pw - pivot) @ u) / float(u @ u), 0, 1)
        f = np.clip((t - 0.45) / 0.5, 0, 1)
        f = f * f * (3 - 2 * f)
        U = W[:, up].copy()
        W[:, up] = U * f
        W[:, sc] += U * (1 - f)
    return W


def split_ribs(W, Pw, names):
    """胴の脇と腹の皮の重みの一部を、胸郭（左・右）へ分ける（呼吸でふくらむ）。背の岩の高さの所は分けない。"""
    idx = {n: i for i, n in enumerate(names)}
    sx = np.clip((Pw[:, 0] + 0.15) / 0.3, 0, 1)
    low = np.clip((1.45 - Pw[:, 1]) / 0.3, 0, 1) * np.clip((1.2 - np.abs(Pw[:, 2] - 0.1)) / 0.4, 0, 1)
    for n in ('body', 'thorax', 'lumbar'):
        take = W[:, idx[n]] * 0.55 * low
        W[:, idx[n]] -= take
        W[:, idx['ribs_l']] += take * sx
        W[:, idx['ribs_r']] += take * (1 - sx)
    return W


def prune(W, keep=4):
    """骨を 4 本までにして、足して 1 にする。"""
    order = np.argsort(-W, axis=1)[:, :keep]
    w = np.take_along_axis(W, order, axis=1)
    w[w < 0.004] = 0
    w /= w.sum(axis=1, keepdims=True)
    out = np.zeros_like(W)
    np.put_along_axis(out, order, w, axis=1)
    return out


# ---------------------------------------------------------------- 骨の基準の姿勢へ合わせる
def thick(u, k):
    """向き u に直交する向きだけを、k 倍にする（3×3）。"""
    a = u / np.linalg.norm(u)
    A = np.outer(a, a)
    return A + k * (np.eye(3) - A)


def fit_transforms(J, names, rest, size=True, quiet=False):
    """骨ごとの、モデルの座標 → 骨の基準の姿勢の座標の動き（4×4）。無い骨は、親と同じ。
    size = 大きさの合わせ（SIZE）を入れる。False は v0.96.0 の合わせ（壊した岩の範囲を決める時に使う）。"""
    idx = {n: i for i, n in enumerate(names)}
    K = {n: rest[idx[n]] for n in names}
    T: dict[str, np.ndarray] = {}
    z = SIZE if size else dict(trunk_widen=1.0, trunk_raise=0.0, neck_widen=(1.0, 1.0), neck_lift=(-HEAD_DROP['neck_01'], -HEAD_DROP['neck_02']),
                               head_scale=1.0, head_lift=-HEAD_DROP['head'], head_back=0.0, leg_thick=1.0, tail_thick=(1.0, 1.0))
    # 胴: 前後は骨の位置へ（少し伸びる）。横に広げ、上げる
    widen = np.diag([z['trunk_widen'], 1.0, 1.0])
    for n in TRUNK_Z:
        T[n] = affine(widen, J[n], [0, TRUNK_Y + z['trunk_raise'], K[n][2]])
    # 首と頭: 上と前へ運ぶ（回さない）。首は横に広げ、頭は大きくする
    for k, n in enumerate(('neck_01', 'neck_02')):
        T[n] = affine(np.diag([z['neck_widen'][k], 1.0, 1.0]), J[n], K[n] + [0, z['neck_lift'][k], 0])
    T['head'] = affine(np.eye(3) * z['head_scale'], J['head'], K['head'] + [0, z['head_lift'], -z['head_back']])
    T['jaw'] = T['head'].copy()
    T['ribs_l'] = T['ribs_r'] = T['body']
    # 尾: 節ごとに、モデルの向きを骨の向きへ回して、節の位置へ運ぶ（左への曲がりを伸ばし、少し下げる）。太さは、付け根ほど太く
    for i in range(8):
        a = f'tail_0{i + 1}'
        if i < 7:
            b = f'tail_0{i + 2}'
            u, R = J[b] - J[a], rot_between(J[b] - J[a], K[b] - K[a])
        else:
            u, R = J[a] - J['tail_07'], rot_between(J[a] - J['tail_07'], K[a] - K['tail_07'])
        k = z['tail_thick'][0] + (z['tail_thick'][1] - z['tail_thick'][0]) * i / 7
        T[a] = affine(R @ thick(u, k), J[a], K[a])
    # 脚: 足は、横と前後へ運ぶだけ（大きさは、地面に着く所を中心に）。下の節は、足首を骨の足首へ、ひじ／ひざを骨のひじ／ひざの向きへ（長さは 2 割まで合わせる）。
    # 付け根の節は、回る点を胴に付けたまま、ひじ／ひざを下の節へつなぐ（歩いている途中の脚を、立った姿へ戻す回転）。どの節も、太さを leg_thick 倍に
    lt = z['leg_thick']
    for leg, L in LEGS.items():
        up, lo, foot, toe = LEG_BONES[leg]
        fore = leg.startswith('fore')
        pivot, knee, ankle = J[up], J[lo], J[foot]
        dx = L['side'] * FOOT_X['fore' if fore else 'hind'] - (L['ankle'][0] + L['toe'][0]) / 2
        ankle_to = np.array([ankle[0] + dx, K[foot][1], K[foot][2]])
        sole = np.array([ankle[0], 0.0, ankle[2]])
        T[foot] = affine(np.eye(3) * lt, sole, ankle_to - [0, K[foot][1], 0])
        T[toe] = T[foot].copy()
        knee_want = np.array([knee[0] + dx, K[lo][1], K[lo][2]])
        M_lo, s_lo = along(ankle - knee, ankle_to - knee_want, 0.9, 1.2)
        T[lo] = affine(M_lo @ thick(ankle - knee, lt), ankle, ankle_to)
        knee_to = (T[lo] @ np.append(knee, 1))[:3]
        trunk = T['chest' if fore else 'pelvis']
        pivot_to = (trunk @ np.append(pivot, 1))[:3]
        M_up, s_up = along(knee - pivot, knee_to - pivot_to, 0.8, 1.25)
        T[up] = affine(M_up @ thick(knee - pivot, lt), knee, knee_to)
        if fore:
            # 肩甲は、胴と付け根の節の間（描画が、付け根の節の回りの半分で回す）
            T['scapula_' + leg[-1]] = (trunk + T[up]) / 2
        if not quiet:
            print(f'  {leg}: 横 {dx:+.2f}  下の節 ×{s_lo:.2f}  付け根 ×{s_up:.2f}  ひじ／ひざ → ({knee_to[1]:.2f}, {knee_to[2]:.2f})  骨 ({K[lo][1]:.2f}, {K[lo][2]:.2f})')
    return T


def deform(P, W, T, names):
    out = np.zeros_like(P)
    Ph = np.concatenate([P, np.ones((len(P), 1))], axis=1)
    for i, n in enumerate(names):
        w = W[:, i]
        if n not in T or not w.any():
            continue
        m = w > 0
        out[m] += w[m, None] * (Ph[m] @ T[n].T)[:, :3]
    return out


# ---------------------------------------------------------------- 形を切る
class Mesh:
    """描く形（絵の継ぎ目で頂点が分かれている）。attrs は、頂点ごとの値（UV・重み）。"""

    def __init__(self, V, F, attrs):
        self.V, self.F, self.attrs = V, F, attrs

    def cut(self, s, region):
        """頂点ごとの値 s の符号で、region の面（面ごとの真偽）を 2 つに切る。切り口の頂点は、両側に 1 つずつ作る。
        返すのは、面ごとの側（+1・-1。切らなかった面は 0）と、切り口の線分（側 → [(a, b)]。その側の頂点の番号）。"""
        s = np.where(np.abs(s) < 1e-7, 1e-7, s)
        V, F = self.V, self.F
        sf = s[F]
        cross = region & (sf.min(1) < 0) & (sf.max(1) > 0)
        newV, newA = [], {k: [] for k in self.attrs}
        made: dict[tuple[int, int], tuple[int, int]] = {}
        base = len(V)

        def split(i, j):
            key = (i, j) if i < j else (j, i)
            if key not in made:
                a, b = key
                t = s[a] / (s[a] - s[b])
                for _ in range(2):
                    newV.append(V[a] + t * (V[b] - V[a]))
                    for k, arr in self.attrs.items():
                        newA[k].append(arr[a] + t * (arr[b] - arr[a]))
                made[key] = (base + len(newV) - 2, base + len(newV) - 1)   # (+ の側, − の側)
            return made[key]

        faces, side = [], []
        segs = {1: [], -1: []}
        for fi in np.nonzero(cross)[0]:
            tri = F[fi]
            sg = np.sign(s[tri])
            k = int(np.nonzero(sg != np.sign(sg.sum()))[0][0])      # 1 つだけ反対の側にある頂点
            a, b, c = int(tri[k]), int(tri[(k + 1) % 3]), int(tri[(k + 2) % 3])
            sa = int(sg[k])
            ab, ac = split(a, b), split(a, c)
            near = 0 if sa > 0 else 1
            far = 1 - near
            faces.append((a, ab[near], ac[near]))
            side.append(sa)
            faces.append((ab[far], b, c))
            faces.append((ab[far], c, ac[far]))
            side += [-sa, -sa]
            segs[sa].append((ab[near], ac[near]))
            segs[-sa].append((ab[far], ac[far]))
        keep = ~cross
        old_side = np.where(region[keep], np.sign(s[F[keep]].sum(1)).astype(int), 0)
        self.V = np.concatenate([V, np.array(newV).reshape(-1, 3)])
        for k in self.attrs:
            self.attrs[k] = np.concatenate([self.attrs[k], np.array(newA[k]).reshape(-1, self.attrs[k].shape[1])])
        self.F = np.concatenate([F[keep], np.array(faces, dtype=np.int64).reshape(-1, 3)])
        return np.concatenate([old_side, np.array(side, dtype=int)]), segs


class Flesh:
    """口の中・切り口（頂点の色で描く。骨で動く）。"""

    def __init__(self, nb):
        self.V, self.C, self.W, self.F = [], [], [], []
        self.nb = nb

    def add(self, v, c, w):
        self.V.append(np.asarray(v, dtype=float))
        self.C.append(np.asarray(c, dtype=float))
        self.W.append(np.asarray(w, dtype=float))
        return len(self.V) - 1

    def tri(self, a, b, c, facing):
        """a・b・c の三角形を、表が facing の向きになるように足す。"""
        n = np.cross(self.V[b] - self.V[a], self.V[c] - self.V[a])
        self.F.append((a, b, c) if n @ facing >= 0 else (a, c, b))

    def bowl(self, mesh, W, segs, facing, depth, colors, center_w=None, close=True):
        """切り口の線分を縁にした、くぼんだふた。facing = ふたの表の向き。depth = 真ん中のくぼみ（facing と逆へ）。
        colors = (縁, 中ほど, 真ん中)。center_w = 真ん中の頂点の重み（無ければ、縁の平均）。"""
        pts = np.array([mesh.V[i] for seg in segs for i in seg])
        c = pts.mean(0) - depth * np.asarray(facing)
        cw = center_w if center_w is not None else np.mean([W[i] for seg in segs for i in seg], axis=0)
        ci = self.add(c, colors[2], cw)
        ends: dict[tuple, list[int]] = {}
        for a, b in segs:
            ia = self.add(mesh.V[a], colors[0], W[a])
            ib = self.add(mesh.V[b], colors[0], W[b])
            ma = self.add((mesh.V[a] + c) / 2 - 0.25 * depth * np.asarray(facing), colors[1], (W[a] + cw) / 2)
            mb = self.add((mesh.V[b] + c) / 2 - 0.25 * depth * np.asarray(facing), colors[1], (W[b] + cw) / 2)
            self.tri(ia, ib, mb, facing)
            self.tri(ia, mb, ma, facing)
            self.tri(ma, mb, ci, facing)
            for i, fi in ((a, ia), (b, ib)):
                ends.setdefault(tuple(np.round(mesh.V[i], 5)), []).append(fi)
        if close:
            # 開いた線（口）の両端をつなぐ面（のどの奥の壁）
            tips = [v[0] for v in ends.values() if len(v) == 1]
            if len(tips) == 2:
                wall = np.cross(np.asarray(facing), self.V[tips[1]] - self.V[tips[0]])
                wall = wall if wall @ (c - self.V[tips[0]]) > 0 else -wall
                self.tri(tips[0], tips[1], ci, wall)
        return ci

    def arrays(self):
        V, F = np.array(self.V), np.array(self.F, dtype=np.int64)
        return dict(P=V, C=np.array(self.C), W=np.array(self.W), F=F)


def smooth_normals(V, F):
    """同じ位置の頂点は、同じ法線（絵の継ぎ目・切り口で、陰が割れないように）。"""
    Vw, inv = weld(V)
    N = vertex_normals(Vw, inv[F])
    return N[inv]


def head_line(z):
    """頭の岩の下の線（骨の基準の姿勢の座標。z → y）。これより上が、頭の岩。"""
    return 1.52 + 0.24 * np.clip((2.54 - z) / 0.8, 0, 1.2)


def break_morphs(V, W, names, head_scale=1.0):
    """壊した形（頂点ごとの、ずれ）と、岩の印。頭の岩 = 1 + 強さ、背の岩 = 3 + 強さ（強さ 0〜1。色を暗くする割合）。
    V は、大きさを合わせる前の位置（範囲の線は、その位置で決めてある）。頭のずれは、頭の大きさの倍だけ大きくする（胴は高さを変えていない）。"""
    idx = {n: i for i, n in enumerate(names)}
    x, y, z = V.T
    rock = np.zeros(len(V))
    # でこぼこ（位置から決まる。同じ位置の頂点は同じ値）
    def noise(scale, seed):
        p = V * scale + seed
        return (np.sin(p[:, 0] * 1.7 + p[:, 2] * 2.3) * np.cos(p[:, 1] * 2.1 - p[:, 0] * 1.3) + np.sin(p[:, 2] * 3.1 + p[:, 1] * 1.9)) / 2
    # 頭の岩
    headw = W[:, idx['head']] + W[:, idx['jaw']] + W[:, idx['neck_02']]
    h = y - head_line(z)
    k = np.clip(h / 0.08, 0, 1) * np.clip((headw - 0.5) / 0.3, 0, 1)
    d_head = np.zeros_like(V)
    d_head[:, 1] = -k * np.maximum(h, 0) * (HEAD_BREAK + 0.25 * noise(9, 3.1)) * head_scale
    rock = np.where(k > 0.02, 1 + k, rock)
    # 背の岩: 胴の皮の殻（z ごとの楕円）より上
    trunk = sum(W[:, idx[n]] for n in ('body', 'lumbar', 'pelvis', 'thorax', 'chest'))
    top = 1.56 + 0.1 * np.cos(np.clip(z / 1.5, -1, 1) * np.pi / 2)
    shell = 1.05 + (top - 1.05) * np.sqrt(np.clip(1 - (x / 0.86) ** 2, 0, 1))
    h = y - shell
    k = np.clip(h / 0.1, 0, 1) * np.clip((trunk - 0.4) / 0.3, 0, 1) * np.clip((1.5 - np.abs(z + 0.05)) / 0.15, 0, 1) * (np.abs(x) < 0.86)
    d_back = np.zeros_like(V)
    d_back[:, 1] = -k * np.maximum(h, 0) * (BACK_BREAK + 0.22 * noise(6, 7.7))
    rock = np.where((k > 0.02) & (rock < 1), 3 + k, rock)
    return [('head_broken', d_head), ('back_broken', d_back)], rock


def part_ids(W, rock, names):
    idx = {n: i for i, n in enumerate(names)}
    def tot(pred):
        return sum(W[:, i] for n, i in idx.items() if pred(n))
    groups = [
        (PARTS['head'], tot(lambda n: n in ('head', 'jaw') or n.startswith(('plate_head', 'lid', 'eye', 'tongue')))),
        (PARTS['tail'], tot(lambda n: n.startswith('tail_'))),
        (PARTS['foreleg'], tot(lambda n: n.startswith(('fore_', 'wrist', 'palm', 'digit', 'plate_forearm')))),
        (PARTS['hindleg'], tot(lambda n: n.startswith(('hind_', 'hock', 'metatarsus', 'toes')))),
    ]
    part = np.full(len(W), PARTS['body'], dtype=float)
    best = np.full(len(W), 0.5)
    for pid, w in groups:
        m = w > best
        part[m] = pid
        best = np.maximum(best, w)
    part[rock >= 3] = PARTS['back']
    return part


# ---------------------------------------------------------------- 書き出し
class GlbWriter:
    def __init__(self):
        self.buf = bytearray()
        self.views: list[dict] = []
        self.accs: list[dict] = []

    def view(self, data, target=None):
        while len(self.buf) % 4:
            self.buf.append(0)
        v = {'buffer': 0, 'byteOffset': len(self.buf), 'byteLength': len(data)}
        if target:
            v['target'] = target
        self.views.append(v)
        self.buf.extend(data)
        return len(self.views) - 1

    def acc(self, a, typ, comp, target=None, minmax=False, normalized=False):
        a = np.ascontiguousarray(a)
        e = {'bufferView': self.view(a.tobytes(), target), 'componentType': comp, 'count': len(a), 'type': typ}
        if normalized:
            e['normalized'] = True
        if minmax:
            e['min'] = a.min(0).tolist()
            e['max'] = a.max(0).tolist()
        self.accs.append(e)
        return len(self.accs) - 1

    def sparse(self, a):
        """ほとんどが 0 の値（モーフのずれ）を、0 でない頂点だけで書く。"""
        nz = np.nonzero(np.abs(a).max(1) > 1e-6)[0]
        e = {'componentType': 5126, 'count': len(a), 'type': 'VEC3', 'min': a.min(0).tolist(), 'max': a.max(0).tolist(),
             'sparse': {'count': len(nz), 'indices': {'bufferView': self.view(nz.astype('<u4').tobytes()), 'componentType': 5125},
                        'values': {'bufferView': self.view(np.ascontiguousarray(a[nz]).tobytes())}}}
        self.accs.append(e)
        return len(self.accs) - 1

    def save(self, path, doc):
        doc = {**doc, 'buffers': [{'byteLength': len(self.buf) + (-len(self.buf)) % 4}], 'bufferViews': self.views, 'accessors': self.accs}
        js = json.dumps(doc, separators=(',', ':'), ensure_ascii=False).encode()
        js += b' ' * ((-len(js)) % 4)
        while len(self.buf) % 4:
            self.buf.append(0)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('wb') as o:
            o.write(struct.pack('<4sII', b'glTF', 2, 28 + len(js) + len(self.buf)))
            o.write(struct.pack('<I4s', len(js), b'JSON'))
            o.write(js)
            o.write(struct.pack('<I4s', len(self.buf), b'BIN\0'))
            o.write(self.buf)


PBR = [{'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicRoughnessTexture': {'index': 1}}, 'name': 'galdros_hi3d'}]


def glow_image(base_jpeg):
    """光る所の絵（岩の間の、琥珀色の晶と、橙の所）。色の絵から、橙で鮮やかな所だけを残す（怒りと級で、描画が明るさを変える）。"""
    from PIL import Image
    rgb = np.asarray(Image.open(io.BytesIO(base_jpeg)).convert('RGB').resize((1024, 1024), Image.LANCZOS)).astype(np.float32) / 255
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx = rgb.max(-1)
    sat = (mx - rgb.min(-1)) / np.maximum(mx, 1e-4)
    step = lambda x, a, c: np.clip((x - a) / (c - a), 0, 1)
    mask = step(sat, 0.36, 0.56) * step(mx, 0.28, 0.5) * (r > g) * (g > b) * step(r - b, 0.16, 0.3)
    mask = ndimage.gaussian_filter(mask, 1.2)
    out = (np.clip(rgb * mask[..., None] * 1.5, 0, 1) * 255).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(out).save(buf, 'JPEG', quality=86)
    return buf.getvalue(), float(mask.mean())


def write_static(path, P, N, UV, F, images):
    g = GlbWriter()
    pa = g.acc(P.astype('<f4'), 'VEC3', 5126, 34962, True)
    na = g.acc(N.astype('<f4'), 'VEC3', 5126, 34962)
    ua = g.acc(UV.astype('<f4'), 'VEC2', 5126, 34962)
    ia = g.acc(F.astype('<u4').reshape(-1), 'SCALAR', 5125, 34963)
    imgs = [{'bufferView': g.view(d), 'mimeType': 'image/jpeg'} for d in images]
    g.save(path, {
        'asset': {'version': '2.0', 'generator': 'Kari tools/galdros/hi3d_build.py'}, 'scene': 0, 'scenes': [{'nodes': [0]}],
        'nodes': [{'name': 'galdros_hi3d_fit', 'mesh': 0}],
        'meshes': [{'primitives': [{'attributes': {'POSITION': pa, 'NORMAL': na, 'TEXCOORD_0': ua}, 'indices': ia, 'material': 0}]}],
        'materials': PBR, 'textures': [{'source': i} for i in range(len(imgs))], 'images': imgs,
    })


def skin_arrays(W):
    """頂点ごとの、骨 4 本の番号と重み。"""
    order = np.argsort(-W, axis=1)[:, :4]
    w = np.take_along_axis(W, order, axis=1)
    order = np.where(w > 0, order, 0)
    w = w / w.sum(axis=1, keepdims=True)
    return order.astype('u1'), w.astype('<f4')


def write_game(path, body, images, names, parent, rest, extra_meshes=()):
    """ゲームが読む GLB。body は dict(P, N, UV, F, W, part, rock, morphs=[(名前, ずれ)])。骨 79 本は、基準の姿勢の節として入れる。"""
    g = GlbWriter()
    idx = {n: i for i, n in enumerate(names)}
    nodes = []
    for i, n in enumerate(names):
        p = rest[i] - (rest[idx[parent[i]]] if parent[i] else 0)
        node = {'name': n, 'translation': [round(float(x), 6) for x in p]}
        kids = [j for j, q in enumerate(parent) if q == n]
        if kids:
            node['children'] = kids
        nodes.append(node)
    ibm = np.tile(np.eye(4, dtype='<f4'), (len(names), 1, 1))
    ibm[:, 3, :3] = -rest          # 列優先（glTF）: 平行移動は 4 列目 = 並びの 12〜14 番
    ibm_acc = g.acc(ibm.reshape(-1, 16), 'MAT4', 5126)
    jo, wt = skin_arrays(body['W'])
    attrs = {
        'POSITION': g.acc(body['P'].astype('<f4'), 'VEC3', 5126, 34962, True),
        'NORMAL': g.acc(body['N'].astype('<f4'), 'VEC3', 5126, 34962),
        'TEXCOORD_0': g.acc(body['UV'].astype('<f4'), 'VEC2', 5126, 34962),
        'JOINTS_0': g.acc(jo, 'VEC4', 5121, 34962),
        'WEIGHTS_0': g.acc(wt, 'VEC4', 5126, 34962),
    }
    for key in ('part', 'rock'):
        if key in body:
            attrs['_' + key.upper()] = g.acc(body[key].astype('<f4'), 'SCALAR', 5126, 34962)
    prim = {'attributes': attrs, 'indices': g.acc(body['F'].astype('<u4').reshape(-1), 'SCALAR', 5125, 34963), 'material': 0}
    mesh = {'name': 'galdros_hi3d', 'primitives': [prim], 'extras': dict(body.get('extras') or {})}
    morphs = body.get('morphs') or []
    if morphs:
        prim['targets'] = [{'POSITION': g.sparse(d.astype('<f4'))} for _, d in morphs]
        mesh['extras']['targetNames'] = [n for n, _ in morphs]
        mesh['weights'] = [0.0] * len(morphs)
    meshes = [mesh]
    nodes.append({'name': 'galdros_hi3d', 'mesh': 0, 'skin': 0})
    scene_nodes = [0, len(nodes) - 1]
    materials = [dict(PBR[0])]
    for em in extra_meshes:
        a = {
            'POSITION': g.acc(em['P'].astype('<f4'), 'VEC3', 5126, 34962, True),
            'NORMAL': g.acc(em['N'].astype('<f4'), 'VEC3', 5126, 34962),
        }
        if 'UV' in em:
            a['TEXCOORD_0'] = g.acc(em['UV'].astype('<f4'), 'VEC2', 5126, 34962)
        if 'C' in em:
            a['COLOR_0'] = g.acc(em['C'].astype('<f4'), 'VEC3', 5126, 34962)
        if 'W' in em:
            j2, w2 = skin_arrays(em['W'])
            a['JOINTS_0'] = g.acc(j2, 'VEC4', 5121, 34962)
            a['WEIGHTS_0'] = g.acc(w2, 'VEC4', 5126, 34962)
        if em.get('material') == 'flesh' and len(materials) == 1:
            materials.append({'name': 'galdros_flesh', 'pbrMetallicRoughness': {'baseColorFactor': [1, 1, 1, 1], 'metallicFactor': 0, 'roughnessFactor': 0.75}})
        pr = {'attributes': a, 'indices': g.acc(em['F'].astype('<u4').reshape(-1), 'SCALAR', 5125, 34963), 'material': 1 if em.get('material') == 'flesh' else 0}
        meshes.append({'name': em['name'], 'primitives': [pr]})
        node = {'name': em['name'], 'mesh': len(meshes) - 1}
        if 'W' in em:
            node['skin'] = 0
        nodes.append(node)
        scene_nodes.append(len(nodes) - 1)
    glow, share = glow_image(images[0])
    materials[0]['emissiveTexture'] = {'index': 2}
    materials[0]['emissiveFactor'] = [1.0, 1.0, 1.0]
    print(f'  光る所: 絵の {share * 100:.1f}%')
    images = [*images, glow]
    imgs = [{'bufferView': g.view(d), 'mimeType': 'image/jpeg'} for d in images]
    g.save(path, {
        'asset': {'version': '2.0', 'generator': 'Kari tools/galdros/hi3d_build.py'}, 'scene': 0, 'scenes': [{'nodes': scene_nodes}],
        'nodes': nodes, 'meshes': meshes, 'skins': [{'joints': list(range(len(names))), 'inverseBindMatrices': ibm_acc, 'skeleton': 0}],
        'materials': materials, 'textures': [{'source': i} for i in range(len(imgs))], 'images': imgs,
    })


def main():
    debug = '--debug' in sys.argv
    P, UV, F, images = load_source()
    names, parent, rest = load_rig()
    Pw, inv = weld(P)
    Fw = inv[F]
    Fw = Fw[(Fw[:, 0] != Fw[:, 1]) & (Fw[:, 1] != Fw[:, 2]) & (Fw[:, 2] != Fw[:, 0])]
    print(f'元のモデル: 頂点 {len(P)}（まとめて {len(Pw)}）・三角形 {len(F)}', flush=True)
    A, deg = graph_of(len(Pw), Fw)
    J, segs = mesh_skeleton(Pw, names, rest)
    print('重み', flush=True)
    W, D, order = bind_weights(Pw, Fw, segs, names)
    W = smooth(W, A, deg, 6)
    W = split_shoulder(W, Pw, J, names)
    W = split_ribs(W, Pw, names)
    W = prune(W)
    print('骨の基準の姿勢へ合わせる', flush=True)
    T = fit_transforms(J, names, rest)
    Qw = deform(Pw, W, T, names)
    # 大きさを合わせる前の位置（壊した岩の範囲は、この位置で決める = v0.96.0 と同じ範囲）
    Q0 = deform(Pw, W, fit_transforms(J, names, rest, size=False, quiet=True), names)
    idx = {n: i for i, n in enumerate(names)}
    # P0 = モデルの座標（口の線は、モデルの座標で決める）
    mesh = Mesh(Qw[inv], F.copy(), {'UV': UV.copy(), 'W': W[inv], 'P0': Pw[inv], 'Q0': Q0[inv]})
    flesh = Flesh(len(names))

    # ---- 口: くちびるの線で上下に分ける（線は、モデルの座標で決める）
    Vm = mesh.attrs['P0']                         # モデルの座標
    lower = np.minimum(LIP_Y + LIP_SLOPE * (Vm[:, 2] - MOUTH_END) - Vm[:, 1], MOUTH_FRONT - Vm[:, 2])
    # 口の角より前は、頭（とあご）だけで動かす（顔が、首や胴の骨に引かれて伸びないように）
    g = np.clip((Vm[:, 2] - (MOUTH_END - 0.12)) / 0.14, 0, 1) * (np.abs(Vm[:, 0]) < 0.75) * (Vm[:, 1] > 0.6)
    g = g * g * (3 - 2 * g)
    Wh = mesh.attrs['W']
    only = np.zeros_like(Wh)
    only[:, idx['head']] = 1
    mesh.attrs['W'] = Wh * (1 - g[:, None]) + only * g[:, None]
    inbox = (Vm[:, 2] > MOUTH_END) & (np.abs(Vm[:, 0]) < 0.55) & (Vm[:, 1] > 0.6) & (Vm[:, 1] < 1.2)
    side, segs = mesh.cut(lower, inbox[mesh.F].all(1))
    Wm = mesh.attrs['W']
    Vm = mesh.attrs['P0']
    lower = np.minimum(LIP_Y + LIP_SLOPE * (Vm[:, 2] - MOUTH_END) - Vm[:, 1], MOUTH_FRONT - Vm[:, 2])
    # 切り口の頂点は、面の側で決める（値が 0 なので、符号では決まらない）。ほかの頂点は、線より下なら下あご
    is_low = (lower > 0) & (np.abs(Vm[:, 0]) < 0.55) & (Vm[:, 1] > 0.6)
    is_low[np.unique(mesh.F[side > 0])] = True
    is_low[np.unique(mesh.F[side < 0])] = False
    ramp = np.clip((Vm[:, 2] - (MOUTH_END + 0.03)) / 0.17, 0, 1)
    ramp = ramp * ramp * (3 - 2 * ramp) * is_low
    hj = Wm[:, idx['head']] + Wm[:, idx['jaw']]
    Wm[:, idx['jaw']] = hj * ramp
    Wm[:, idx['head']] = hj * (1 - ramp)
    up = np.array([0.0, 1.0, 0.0])
    jaw_w = np.zeros(len(names))
    jaw_w[idx['jaw']] = 1
    head_w = np.zeros(len(names))
    head_w[idx['head']] = 1
    if segs[1] and segs[-1]:
        flesh.bowl(mesh, Wm, segs[-1], -up, 0.10, (FLESH_RIM, FLESH_MID, FLESH_PALATE), head_w)     # 上あごの裏（下を向く）
        flesh.bowl(mesh, Wm, segs[1], up, 0.05, (FLESH_RIM, FLESH_MID, FLESH_TONGUE), jaw_w)       # 口の底と舌（上を向く）
    jawv = Wm[:, idx['jaw']] > 0.5
    topv = (Wm[:, idx['head']] > 0.5) & ~is_low
    bridge = jawv[mesh.F].any(1) & topv[mesh.F].any(1)
    print(f'  口: 切り口の線分 {len(segs[1])}・下あごの頂点 {int((ramp > 0.5).sum())}・上下をまたぐ面 {int(bridge.sum())}')
    if bridge.any():
        bc = Vm[mesh.F[bridge]].mean(1)
        print('    またぐ面の位置（モデルの座標）:', np.round(bc[:12], 2).tolist())
        for fi in np.nonzero(bridge)[0][:4]:
            tri = mesh.F[fi]
            print('     ', [(round(float(lower[v]), 4), bool(is_low[v]), round(float(hj[v]), 2), round(float(ramp[v]), 2), np.round(Vm[v], 3).tolist()) for v in tri], 'side', int(side[fi]) if fi < len(side) else None)

    # ---- 尾: 切る節の所で分ける。先の側は、切る節から先の骨だけで動く（切ると、節ごと 1 点へ縮む）
    cut_z = rest[idx[CUT_BONE]][2]
    cut_c = rest[idx[CUT_BONE]]
    tail_bones = [idx[f'tail_0{i}'] for i in range(1, 9)]
    tip_bones = tail_bones[tail_bones.index(idx[CUT_BONE]):]
    root_bones = [b for b in range(len(names)) if b not in tip_bones]
    near_tail = (np.abs(mesh.V[:, 0]) < 0.7) & (mesh.V[:, 2] < -1.6)
    side, segs = mesh.cut(cut_z - mesh.V[:, 2], near_tail[mesh.F].all(1))     # + = 先の側
    Wm = mesh.attrs['W']
    near_tail = (np.abs(mesh.V[:, 0]) < 0.7) & (mesh.V[:, 2] < -1.6)
    tip_v = np.zeros(len(mesh.V), dtype=bool)
    tip_v[np.unique(mesh.F[side > 0])] = True
    tip_v &= mesh.V[:, 2] < cut_z + 1e-6
    tip_v |= near_tail & (mesh.V[:, 2] < cut_z - 1e-6)
    for vs, bones, fallback in ((tip_v, root_bones, idx[CUT_BONE]), (near_tail & ~tip_v, tip_bones, tail_bones[tail_bones.index(idx[CUT_BONE]) - 1])):
        Wm[np.ix_(vs, bones)] = 0
        empty = vs & (Wm.sum(1) < 1e-6)
        Wm[empty, fallback] = 1
        Wm[vs] /= Wm[vs].sum(1, keepdims=True)
    back = np.array([0.0, 0.0, -1.0])
    if segs[-1]:
        flesh.bowl(mesh, Wm, segs[-1], back, -0.03, (CUT_RIM, CUT_MID, CUT_BONE_COLOR), close=False)      # 残った尾の切り口（後ろを向く）
    tip_f = np.isin(mesh.F, np.nonzero(tip_v)[0]).all(1)
    print(f'  尾: 切り口の線分 {len(segs[1])}・先の側の三角形 {int(tip_f.sum())}')

    # ---- 前脚の、隠れた上腕（そで）: 前腕の皮の写しを、骨の付け根（肩）から、ひじまでの線に沿って置く。
    # このモデルの上腕は短く、肩が低い。骨の付け根は高い所にあり、前脚叩きでは、その周りで腕が 140° ほど回るので、
    # 肩と前腕の間が空く。そこを、この写しが埋める。立っている時は、細くして体の中に隠す（太さは、描画が、腕の上がり方で決める）。
    # 動かす骨は、このモデルでは使わない眼の骨（eye_l・eye_r）を借りる（描画が、付け根の節の動き × 太さを書く。docs/spec.md の 39 章）
    sleeves = {}
    for side in ('l', 'r'):
        up, lo, eye = f'fore_upper_{side}', f'fore_lower_{side}', idx[f'eye_{side}']
        Wm = mesh.attrs['W']
        # 肩 = 胴の動きで運んだ付け根。高さは、骨の付け根（腕は、そこを中心に回る。胴を上げた分は入れない）
        p0 = (T['chest'] @ np.append(J[up], 1))[:3]
        p0[1] = rest[idx[up]][1]
        elbow = (T[lo] @ np.append(J[lo], 1))[:3]
        ankle = (T[lo] @ np.append(J[f'{"wrist"}_{side}'], 1))[:3]
        sel_v = Wm[:, idx[lo]] > 0.55
        sel_f = sel_v[mesh.F].all(1)
        used, remap = np.unique(mesh.F[sel_f], return_inverse=True)
        src_axis, dst_axis = ankle - elbow, elbow - p0
        # 前腕は、ひじ → 手首。写しは、肩 → ひじ（前腕の手首の側が、ひじへ来る）。長さを合わせ、太さは 0.9 倍
        M, _ = along(src_axis, dst_axis, 0.5, 2.0)
        a = src_axis / np.linalg.norm(src_axis)
        M = M @ (np.outer(a, a) + 0.9 * (np.eye(3) - np.outer(a, a)))
        V2 = p0 + (mesh.V[used] - elbow) @ M.T + dst_axis * 0.04
        base = len(mesh.V)
        w2 = np.zeros((len(used), len(names)))
        w2[:, eye] = 1
        mesh.V = np.concatenate([mesh.V, V2])
        mesh.attrs['UV'] = np.concatenate([mesh.attrs['UV'], mesh.attrs['UV'][used]])
        mesh.attrs['W'] = np.concatenate([Wm, w2])
        for key in ('P0', 'Q0'):
            mesh.attrs[key] = np.concatenate([mesh.attrs[key], mesh.attrs[key][used]])
        mesh.F = np.concatenate([mesh.F, base + remap.reshape(-1, 3)])
        d = dst_axis / np.linalg.norm(dst_axis)
        sleeves[side] = {'origin': [round(float(v), 5) for v in p0], 'axis': [round(float(v), 5) for v in d], 'bone': f'eye_{side}', 'triangles': int(sel_f.sum())}
        print(f'  そで（{side}）: 三角形 {int(sel_f.sum())}・肩 {np.round(p0, 2).tolist()} → ひじ {np.round(elbow, 2).tolist()}')
    Wm = mesh.attrs['W']
    tip_f = np.concatenate([tip_f, np.zeros(len(mesh.F) - len(tip_f), dtype=bool)])

    # ---- 体: 壊した形・部位の番号・法線
    morphs, rock = break_morphs(mesh.attrs['Q0'], Wm, names, SIZE['head_scale'])
    part = part_ids(Wm, rock, names)
    for side in ('l', 'r'):
        part[Wm[:, idx[f'eye_{side}']] > 0.5] = PARTS['foreleg']
    body = dict(P=mesh.V, N=smooth_normals(mesh.V, mesh.F), UV=mesh.attrs['UV'], F=mesh.F, W=Wm, part=part, rock=rock, morphs=morphs, extras={'sleeves': sleeves})
    extra = []
    fa = flesh.arrays()
    fa['N'] = smooth_normals(fa['P'], fa['F'])
    extra.append(dict(name='galdros_flesh', material='flesh', **fa))
    # 切り落とした尾の先（骨なし。原点は切り口の中心）
    used, remap = np.unique(mesh.F[tip_f], return_inverse=True)
    drop = dict(name='tail_drop', P=mesh.V[used] - cut_c, N=body['N'][used], UV=mesh.attrs['UV'][used], F=remap.reshape(-1, 3))
    extra.append(drop)
    if segs[1]:
        df = Flesh(len(names))
        df.bowl(mesh, Wm, segs[1], -back, -0.03, (CUT_RIM, CUT_MID, CUT_BONE_COLOR), close=False)        # 先の側の切り口（前を向く）
        da = df.arrays()
        extra.append(dict(name='tail_drop_flesh', material='flesh', P=da['P'] - cut_c, N=smooth_normals(da['P'], da['F']), C=da['C'], F=da['F']))
    write_game(OUT, body, images, names, parent, rest, extra)
    Nw = vertex_normals(Qw, Fw)
    print(f'{OUT.relative_to(ROOT)}: {OUT.stat().st_size / 1e6:.1f} MB・頂点 {len(mesh.V)}・三角形 {len(mesh.F)}（口の中と切り口 {len(fa["F"])}・尾の先 {len(drop["F"])}）・範囲 {mesh.V.min(0).round(2)} 〜 {mesh.V.max(0).round(2)}')
    if debug:
        DEBUG.mkdir(parents=True, exist_ok=True)
        write_static(DEBUG / 'fit.glb', Qw[inv], Nw[inv], UV, F, images)
        np.savez(DEBUG / 'stage.npz', Pw=Pw, Fw=Fw, inv=inv, W=W, Qw=Qw, D=D, order=np.array(order), names=np.array(names),
                 J=np.array([J.get(n, [np.nan] * 3) for n in names]), rest=rest)


if __name__ == '__main__':
    main()
