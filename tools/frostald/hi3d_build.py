#!/usr/bin/env python3
"""フロストアルドの Hi3D モデル（利用者が Hi3D で作った、骨の無い静止モデル）を、いまの骨 79 本と 56 の動きへ付けて、ゲームが読む GLB を作る。

  入力: art-source/monster/frostald/hi3d/frostald_hi3d_source.glb（利用者が添付した Hi3D-3.glb のまま。200 万三角形・絵 8K。SHA-256 を照合する）
        art-source/monster/frostald/hi3d/frostald_hi3d_game_mesh.npz（上を 40 万三角形へ減らした形。頂点は元の位置のまま = 絵の位置も同じ。
                                                                     作り方は下の reduce()。pymeshlab が要るので、ここでは作らない）
        public/assets/models/monsters/frostald_game.glb（npm run frostald:build の出力。骨・基準の姿勢・56 の動き・これまでの体の重みを読む）
  出力: public/assets/models/monsters/frostald_hi3d.glb（高密度版 = 200 万三角形・絵 4K。通常の狩り）
        public/assets/models/monsters/frostald_hi3d_game.glb（軽い版 = 40 万三角形・絵 2K。?frostaldQuality=game）
        どちらもリポジトリに入れない（npm run frostald:build が作る）。

やること（numpy・scipy・Pillow だけ。Blender は要らない）:
  1. 全長をこれまでの体（7.91m）にそろえる（同じ倍率で縮める。形は伸ばさない）
  2. モデルは歩いている途中の姿（脚が外へ開いて前後にずれ、尾が左上へ反る）なので、骨の基準の姿勢へ合わせる:
     脚と尾は、節ごとの剛体の動き（向きと位置だけ）を、近さの重みで混ぜる。胴・首・頭は、そのまま
     脚は、骨の真上ではなく、少し外（LEG_OUT）に残す = モデルの、脚を開いた構えを残す（当たりは骨のまま）
  3. 重みは、これまでの体（ChatGPT の organic-v6。79 関節の重み）から、近い頂点のものを写して、皮の上でならす
     あご（jaw）だけは、モデルのくちびるの線で上下に分けて決める（これまでの体と口の位置が違うため）
  4. 口の中のふた（あごを開いた時の口の中。上あごと舌の床・頬。暗い肉の色）を足す
骨の名前・数・並び・基準の位置と、動き・技・当たり判定・追従の表は変えない。
"""
from __future__ import annotations

import hashlib
import io
import json
import pathlib
import struct
import sys

import numpy as np
from PIL import Image
from scipy import sparse
from scipy.spatial import cKDTree

Image.MAX_IMAGE_PIXELS = None
ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC_DIR = ROOT / 'art-source/monster/frostald/hi3d'
SRC = SRC_DIR / 'frostald_hi3d_source.glb'
SRC_SHA = '80f5f850c589e4b8e1a6a392f896aa2bb9e7c7cb8da247f430e86505d7d0c681'
GAME_MESH = SRC_DIR / 'frostald_hi3d_game_mesh.npz'
RIG = ROOT / 'public/assets/models/monsters/frostald_game.glb'
OUT_DIR = ROOT / 'public/assets/models/monsters'
OUTS = {'hd': (OUT_DIR / 'frostald_hi3d.glb', 4096, 2048), 'game': (OUT_DIR / 'frostald_hi3d_game.glb', 2048, 1024)}

# ---------------------------------------------------------------- 大きさ（モデルの座標 → 骨の座標）
# 元のモデルは、全長 1（z）。これまでの体と同じ全長（z = -4.738 〜 +3.170）へ、同じ倍率で縮める。横は中心、下は地面（y = 0）。
TARGET_Z = (-4.738, 3.170)

# ---------------------------------------------------------------- モデルの関節（全長をそろえた後の座標。m。+Y 上・+Z 頭・+X 左）
# 脚の柱の断面の中心を、高さごとに測った値（付け根 = 肩・腰、ひじ／ひざ、足首、足の中心、爪先）。モデルは歩いている途中の姿で、4 本とも違う。
LEGS = {
    'l': {'fore': [(1.00, 1.15, 1.10), (1.28, 0.68, 1.48), (1.33, 0.22, 1.84), (1.36, 0.12, 2.00), (1.36, 0.05, 2.28)],
          'hind': [(0.95, 1.15, -0.85), (1.08, 0.66, -1.12), (1.17, 0.22, -1.10), (1.24, 0.12, -0.90), (1.24, 0.05, -0.60)]},
    'r': {'fore': [(-1.00, 1.15, 0.92), (-1.35, 0.68, 1.25), (-1.37, 0.22, 1.50), (-1.37, 0.12, 1.68), (-1.37, 0.05, 1.94)],
          'hind': [(-0.95, 1.15, -0.62), (-1.13, 0.66, -0.94), (-1.30, 0.22, -0.84), (-1.36, 0.12, -0.64), (-1.36, 0.05, -0.36)]},
}
# 脚を、骨より外に残す量（m。モデルは脚を大きく開いて構えている。全部を骨へ寄せると、太い脚が胴にめり込む）
LEG_OUT = {'fore': 0.22, 'hind': 0.12}
# 尾の中心の線（全長をそろえた後の座標。z → (x, y)。断面の中心を測った値。尾は左（+x）へ曲がり、先が上へ反る）
TAIL_LINE = [(-1.42, 0.10, 1.15), (-1.70, 0.15, 1.18), (-2.00, 0.26, 1.16), (-2.30, 0.36, 1.11), (-2.60, 0.45, 1.06),
             (-2.90, 0.56, 1.03), (-3.20, 0.69, 1.02), (-3.50, 0.81, 1.08), (-3.80, 0.91, 1.20), (-4.10, 1.02, 1.38),
             (-4.40, 1.06, 1.60), (-4.75, 1.19, 1.90)]
# これまでの体の尾の先（骨の tail_12 の先。体の尾の端）
TAIL_TIP_BIND = (0.0, 0.62, -4.73)
# 胴・首・頭の芯（動かさない所。合わせの重みを比べる時だけ使う）と、その太さの分の有利（m）
SPINE = [(0, 1.15, -1.30), (0, 1.12, -0.95), (0, 1.20, 0.0), (0, 1.25, 0.85), (0, 1.39, 1.34), (0, 1.45, 1.72), (0, 1.46, 2.03), (0, 1.42, 2.85)]
SPINE_BONUS = 0.35
SOFT = 0.08
# 口: くちびるの線（モデルの座標 = 骨の座標。頭は動かしていない）。口の角 (z = MOUTH_BACK, y = LIP_BACK) から口先 (MOUTH_FRONT, LIP_FRONT) へ
MOUTH_BACK, MOUTH_FRONT, LIP_BACK, LIP_FRONT = 2.38, 3.08, 1.30, 1.20
JAW_FROM = 2.12          # これより後ろは、あごに付けない（のどは、ここから口の角まで、少しずつあごへ）
JAW_HALF_WIDTH = 0.62
# 重みを写さない骨（これまでの体の目・まぶた・舌の位置は、このモデルと違う）→ 頭へ
TO_HEAD = ('eye_l', 'eye_r', 'lid_l', 'lid_r', 'tongue')


# ---------------------------------------------------------------- GLB の読み書き
class Glb:
    def __init__(self, path: pathlib.Path):
        self.raw = path.read_bytes()
        n = struct.unpack_from('<I', self.raw, 12)[0]
        self.doc = json.loads(self.raw[20:20 + n])
        o = 20 + n
        self.blob = memoryview(self.raw)[o + 8:o + 8 + struct.unpack_from('<I', self.raw, o)[0]]

    def acc(self, i):
        a = self.doc['accessors'][i]
        v = self.doc['bufferViews'][a['bufferView']]
        dt = np.dtype({5126: '<f4', 5125: '<u4', 5123: '<u2', 5121: 'u1'}[a['componentType']])
        k = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}[a['type']]
        off = v.get('byteOffset', 0) + a.get('byteOffset', 0)
        st = v.get('byteStride', 0)
        if st and st != k * dt.itemsize:
            rows = np.frombuffer(self.blob, np.uint8, a['count'] * st, off).reshape(-1, st)[:, :k * dt.itemsize]
            out = np.ascontiguousarray(rows).view(dt).reshape(-1, k)
        else:
            out = np.frombuffer(self.blob, dt, a['count'] * k, off).reshape(-1, k)
        if a.get('normalized'):
            out = out.astype(np.float32) / np.iinfo(dt).max
        return out.copy()

    def image(self, i):
        v = self.doc['bufferViews'][self.doc['images'][i]['bufferView']]
        o = v.get('byteOffset', 0)
        return bytes(self.blob[o:o + v['byteLength']])


class Writer:
    def __init__(self):
        self.chunks, self.views, self.accs, self.size = [], [], [], 0

    def view(self, data: bytes, target=None):
        pad = (-self.size) % 4
        if pad:
            self.chunks.append(b'\0' * pad)
            self.size += pad
        v = {'buffer': 0, 'byteOffset': self.size, 'byteLength': len(data)}
        if target:
            v['target'] = target
        self.chunks.append(data)
        self.size += len(data)
        self.views.append(v)
        return len(self.views) - 1

    def acc(self, a: np.ndarray, typ, comp, target=None, minmax=False, normalized=False):
        a = np.ascontiguousarray(a)
        e = {'bufferView': self.view(a.tobytes(), target), 'componentType': comp, 'count': int(a.shape[0]), 'type': typ}
        if normalized:
            e['normalized'] = True
        if minmax:
            e['min'] = a.min(0).astype(float).tolist()
            e['max'] = a.max(0).astype(float).tolist()
        self.accs.append(e)
        return len(self.accs) - 1

    def save(self, path: pathlib.Path, doc):
        doc['buffers'] = [{'byteLength': self.size}]
        doc['bufferViews'] = self.views
        doc['accessors'] = self.accs
        js = json.dumps(doc, separators=(',', ':'), ensure_ascii=False).encode()
        js += b' ' * ((-len(js)) % 4)
        bin_ = b''.join(self.chunks)
        bin_ += b'\0' * ((-len(bin_)) % 4)
        total = 12 + 8 + len(js) + 8 + len(bin_)
        tmp = path.with_suffix('.tmp')
        with open(tmp, 'wb') as f:
            f.write(struct.pack('<4sII', b'glTF', 2, total))
            f.write(struct.pack('<I4s', len(js), b'JSON') + js)
            f.write(struct.pack('<I4s', len(bin_), b'BIN\0') + bin_)
        tmp.replace(path)


# ---------------------------------------------------------------- 骨とこれまでの体
def load_rig():
    g = Glb(RIG)
    sk = g.doc['skins'][0]
    names = [g.doc['nodes'][i]['name'] for i in sk['joints']]
    ibm = g.acc(sk['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1)
    world = np.linalg.inv(ibm)
    pos = {n: world[k][:3, 3].astype(np.float64) for k, n in enumerate(names)}
    P, J, W = [], [], []
    for pr in g.doc['meshes'][0]['primitives']:
        P.append(g.acc(pr['attributes']['POSITION']))
        J.append(g.acc(pr['attributes']['JOINTS_0']).astype(np.int64))
        W.append(g.acc(pr['attributes']['WEIGHTS_0']).astype(np.float64))
    assert len(names) == 79, '骨が 79 本ではない'
    assert len(g.doc['animations']) == 56, '動きが 56 ではない'
    return g, names, pos, np.concatenate(P).astype(np.float64), np.concatenate(J), np.concatenate(W)


# ---------------------------------------------------------------- 形の道具
def seg_dist(P, a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    t = np.clip(((P - a) @ d) / max(d @ d, 1e-12), 0, 1)
    return np.linalg.norm(P - (a + t[:, None] * d), axis=1)


def rot_between(a, b):
    a = a / np.linalg.norm(a)
    b = b / np.linalg.norm(b)
    v = np.cross(a, b)
    c = float(a @ b)
    if np.linalg.norm(v) < 1e-9:
        return np.eye(3)
    vx = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + vx + vx @ vx / (1 + c)


def graph(nv, F):
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    A = sparse.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(nv, nv)).tocsr()
    A = ((A + A.T) > 0).astype(np.float32)
    deg = np.asarray(A.sum(1)).ravel()
    return A, np.maximum(deg, 1).astype(np.float32)


def weld(P):
    key = np.round(P / 1e-6).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    return first, inv.reshape(-1)


def normals(P, F):
    first, inv = weld(P)  # 絵の継ぎ目で分かれた頂点も、同じ向きにする
    Pw, Fw = P[first], inv[F]
    n = np.cross(Pw[Fw[:, 1]] - Pw[Fw[:, 0]], Pw[Fw[:, 2]] - Pw[Fw[:, 0]])
    N = np.zeros_like(Pw)
    for k in range(3):
        np.add.at(N, Fw[:, k], n)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    return N[inv]


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def lip_y(z):
    t = np.clip((z - MOUTH_BACK) / (MOUTH_FRONT - MOUTH_BACK), 0, 1)
    return LIP_BACK + (LIP_FRONT - LIP_BACK) * t


# ---------------------------------------------------------------- 1. 大きさ
def place(P):
    s = (TARGET_Z[1] - TARGET_Z[0]) / (P[:, 2].max() - P[:, 2].min())
    off = np.array([(P[:, 0].max() + P[:, 0].min()) / 2, P[:, 1].min(), P[:, 2].min()])
    return (P - off) * s + np.array([0, 0, TARGET_Z[0]]), s


# ---------------------------------------------------------------- 2. 骨の基準の姿勢へ合わせる
def segments(pos):
    """合わせの節: (モデルの始まり, モデルの終わり, 骨の始まり, 骨の終わり, 外へ残す量, 脚か)。"""
    segs = []
    for side, legs in LEGS.items():
        sx = 1 if side == 'l' else -1
        for kind, pts in legs.items():
            bones = [f'{kind}_upper_{side}', f'{kind}_lower_{side}', f'{kind}_ankle_{side}', f'{kind}_paw_{side}']
            bind = [pos[b] for b in bones]
            # 爪先: 足の中心から、モデルと同じ長さだけ前へ
            tip = pos[bones[3]] + np.array([0, -0.07, np.linalg.norm(np.subtract(pts[4], pts[3]))])
            bind.append(tip)
            off = np.array([sx * LEG_OUT[kind], 0, 0])
            for k in range(4):
                segs.append((np.array(pts[k]), np.array(pts[k + 1]), bind[k], bind[k + 1], off, True))
    # 尾: 骨の節の長さの割合で、モデルの尾の線を分ける（伸び縮みは、尾の長さの違いの分だけ）
    names = [f'tail_{i:02d}' for i in range(1, 13)]
    bind = [pos[n] for n in names] + [np.array(TAIL_TIP_BIND)]
    bl = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(bind, axis=0), axis=1))])
    line = np.array([(x, y, z) for z, x, y in TAIL_LINE])
    ll = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
    hi = np.stack([np.interp(bl / bl[-1] * ll[-1], ll, line[:, k]) for k in range(3)], 1)
    for k in range(len(bind) - 1):
        segs.append((hi[k], hi[k + 1], bind[k], bind[k + 1], np.zeros(3), False))
    return segs


def pose_weights(P, segs):
    d = [np.full(len(P), np.inf)]
    for a, b in zip(SPINE[:-1], SPINE[1:]):
        d[0] = np.minimum(d[0], seg_dist(P, a, b))
    d[0] -= SPINE_BONUS
    for a, b, *_ in segs:
        d.append(seg_dist(P, a, b))
    d = np.stack(d, 1)
    w = np.exp(-(d - d.min(1, keepdims=True)) / SOFT)
    return w / w.sum(1, keepdims=True)


def repose(P, segs):
    w = pose_weights(P, segs)
    out = P * w[:, :1]
    legness = np.zeros(len(P))
    shift = np.zeros_like(P)
    for k, (a, b, ba, bb, off, leg) in enumerate(segs):
        R = rot_between(b - a, bb - ba)
        q = (P - a) @ R.T + ba + off
        out += q * w[:, k + 1:k + 2]
        if leg:
            legness += w[:, k + 1]
            shift += off * w[:, k + 1:k + 2]
    return out, shift


# ---------------------------------------------------------------- 3. 重み
def transfer_weights(Pb, shift, rigP, rigJ, rigW, names, A, deg):
    """これまでの体の、近い頂点の重みを写す（脚は、外へ残した分を戻して探す）。79 本の密な表で返す。"""
    tree = cKDTree(rigP)
    q = Pb - shift
    W = np.zeros((len(Pb), len(names)), np.float32)
    for s in range(0, len(q), 200_000):
        d, i = tree.query(q[s:s + 200_000], k=8, workers=-1)
        f = 1.0 / (d + 0.01) ** 2
        f /= f.sum(1, keepdims=True)
        rows = np.repeat(np.arange(len(d)), 8 * 4)
        cols = rigJ[i].reshape(len(d), -1)
        vals = (rigW[i] * f[:, :, None]).reshape(len(d), -1)
        blk = np.zeros((len(d), len(names)), np.float64)
        np.add.at(blk, (rows, cols.ravel()), vals.ravel())
        W[s:s + len(d)] = blk
    ix = {n: k for k, n in enumerate(names)}
    for n in TO_HEAD:
        W[:, ix['head']] += W[:, ix[n]]
        W[:, ix[n]] = 0
    # 皮の上でならす（近い頂点の探し方の段差を消す）
    for _ in range(3):
        W = 0.5 * W + 0.5 * (A @ W) / deg[:, None]
    # あご: くちびるの線より下を、あごへ
    x, y, z = Pb[:, 0], Pb[:, 1], Pb[:, 2]
    below = smoothstep(lip_y(z) + 0.012, lip_y(z) - 0.012, y)
    back = smoothstep(JAW_FROM, MOUTH_BACK, z)
    jm = (below * back * (np.abs(x) < JAW_HALF_WIDTH) * (y > 0.70)).astype(np.float32)
    hg = W[:, ix['head']] + W[:, ix['jaw']]
    sn = W[:, ix['snout']]
    W[:, ix['jaw']] = (hg + sn) * jm
    W[:, ix['head']] = hg * (1 - jm)
    W[:, ix['snout']] = sn * (1 - jm)
    return W, jm


def split_lips(P, F, UV, W, ix):
    """閉じた口は、上と下のくちびるが 1 枚の皮でつながっている。口の角から前は、くちびるの線で皮を切り、
    線より上の面は頭だけ・下の面はあごだけで動かす（切らないと、口を開いた時に、皮が幕のように伸びる）。"""
    c = P[F].mean(1)
    zone = (c[:, 2] > MOUTH_BACK) & (np.abs(c[:, 0]) < JAW_HALF_WIDTH) & (np.abs(c[:, 1] - lip_y(c[:, 2])) < 0.35)
    jawface = zone & (c[:, 1] < lip_y(c[:, 2]))
    headface = zone & ~jawface
    nv = len(P)
    usej = np.zeros(nv, bool)
    useh = np.zeros(nv, bool)
    usej[F[jawface].ravel()] = True
    useh[F[headface].ravel()] = True
    both = np.flatnonzero(usej & useh)
    dup = np.full(nv, -1)
    dup[both] = nv + np.arange(len(both))
    F = F.copy()
    fj = np.flatnonzero(jawface)
    sub = F[fj]
    F[fj] = np.where(dup[sub] >= 0, dup[sub], sub)  # あごの面は、写しの頂点を使う
    # 切り口の辺（頭の面とあごの面が分け合っていた辺）。頭の側は元の番号、あごの側は写しの番号
    def edges(fs):
        e = np.sort(np.concatenate([fs[:, [0, 1]], fs[:, [1, 2]], fs[:, [2, 0]]]), 1)
        return {tuple(x) for x in e.tolist()}
    cut = np.array(sorted(edges(sub) & edges(F[np.flatnonzero(headface)])), np.int64).reshape(-1, 2)
    rims = (cut, dup[cut])
    P = np.concatenate([P, P[both]])
    UV = np.concatenate([UV, UV[both]])
    W = np.concatenate([W, W[both]])
    hj = [ix['head'], ix['jaw'], ix['snout']]
    tot = W[:, hj].sum(1)
    jaw_v = np.zeros(len(P), bool)
    jaw_v[F[fj].ravel()] = True
    head_v = np.zeros(len(P), bool)
    head_v[F[np.flatnonzero(headface)].ravel()] = True
    only_j = jaw_v & ~head_v
    only_h = head_v & ~jaw_v
    W[only_j, ix['jaw']] = tot[only_j]
    W[np.ix_(only_j, [ix['head'], ix['snout']])] = 0
    hs = W[only_h][:, [ix['head'], ix['snout']]].sum(1)
    mv = W[only_h, ix['jaw']]
    W[only_h, ix['head']] += mv * np.where(hs > 0, W[only_h, ix['head']] / np.maximum(hs, 1e-9), 1)
    W[only_h, ix['snout']] += mv * np.where(hs > 0, W[only_h, ix['snout']] / np.maximum(hs, 1e-9), 0)
    W[only_h, ix['jaw']] = 0
    return P, F, UV, W, both, rims


def top4(W):
    idx = np.argsort(-W, axis=1)[:, :4]
    val = np.take_along_axis(W, idx, 1).astype(np.float64)
    val = np.maximum(val, 0)
    val /= np.maximum(val.sum(1, keepdims=True), 1e-9)
    q = np.round(val * 255).astype(np.int64)
    q[:, 0] += 255 - q.sum(1)  # 合計をちょうど 255 に
    return idx.astype(np.uint8), q.astype(np.uint8)


# ---------------------------------------------------------------- 4. 口の中
def mouth_mesh(P, J, Wq, rims, ix):
    """口の中（v0.99.1。利用者の指示 2026-12-01「口を開いた時の口の隙間が不自然」）。
    上あごの丸天井（頭）・舌の床と舌（あご）・のどの奥（頭とあごの間で伸びる）。
    ふちは、くちびるの切り口の辺そのもの（同じ位置・同じ重みの頂点）へ付ける = 皮との間に隙間が無い。色は頂点の色。"""
    head_rim, jaw_rim = rims
    V, C, JW = [], [], []

    def add(p, color, w):
        V.append(np.asarray(p, float))
        C.append(color)
        JW.append(w)
        return len(V) - 1

    def wsrc(k):
        return {int(J[k, m]): float(Wq[k, m]) / 255 for m in range(4) if Wq[k, m] > 0}

    def mix(a, b, t):
        out = {}
        for d, f in ((a, 1 - t), (b, t)):
            for kk, vv in d.items():
                out[kk] = out.get(kk, 0) + vv * f
        return out

    cutv = np.unique(head_rim)
    cp = P[cutv]
    zs = np.linspace(MOUTH_BACK + 0.02, MOUTH_FRONT - 0.13, 16)
    half, ys = [], []
    for z in zs:
        m = cp[np.abs(cp[:, 2] - z) < 0.035]
        half.append(np.percentile(np.abs(m[:, 0]), 85) if len(m) > 4 else np.nan)
        ys.append(np.median(m[:, 1]) if len(m) > 4 else lip_y(z))
    half = np.array(half)
    ok = ~np.isnan(half)
    half = np.interp(zs, zs[ok], half[ok]) * 0.97
    half *= np.sqrt(np.clip((zs[-1] + 0.03 - zs) / 0.16, 0.25, 1))  # 口先へ向かって、丸くすぼまる
    ys = np.array(ys)
    us = np.linspace(-1, 1, 11)
    # 重み: 上は、そのあたりの切り口の頭の側、下はあごの側（くちびるの皮と同じ動き）
    def rim_w(side_rim, z):
        k = np.unique(side_rim)
        q = k[np.argmin(np.abs(P[k, 2] - z) + 0.3 * np.abs(np.abs(P[k, 0]) - 0.0))]
        return wsrc(q)
    GUM, ROOF, DEEP, FLOOR, TONGUE, THROAT = (0.012, 0.006, 0.007), (0.042, 0.010, 0.013), (0.016, 0.006, 0.008), (0.050, 0.012, 0.015), (0.11, 0.038, 0.042), (0.004, 0.0015, 0.0015)
    grid = {}
    for side, sign, rim in (('h', 1, head_rim), ('j', -1, jaw_rim)):
        rows = []
        for i, z in enumerate(zs):
            w = rim_w(rim, z)
            taper = min(1.0, (MOUTH_FRONT - z) / 0.30)
            row = []
            for u in us:
                depth = (1 - u * u) * (0.12 if side == 'h' else 0.07) * (0.35 + 0.65 * taper)
                p = (u * half[i], ys[i] + sign * (0.008 + depth), z)
                col = GUM if abs(u) > 0.8 else (ROOF if side == 'h' else FLOOR)
                shade = 0.45 + 0.55 * i / (len(zs) - 1)  # 奥ほど暗い
                row.append(add(p, tuple(c * shade for c in col), w))
            rows.append(row)
        grid[side] = rows
    T = []
    for side in ('h', 'j'):
        g = grid[side]
        for r0, r1 in zip(g[:-1], g[1:]):
            for a in range(len(us) - 1):
                T += [(r0[a], r1[a], r1[a + 1]), (r0[a], r1[a + 1], r0[a + 1])]
    # 切り口の辺 → いちばん近い列のふち（左右の端）。並べた辺の間で受け持ちの列が変わる所は、三角形で埋める
    for side, rim in (('h', head_rim), ('j', jaw_rim)):
        g = grid[side]
        for sx in (1, -1):
            es = [e for e in rim.tolist() if np.sign(P[e[0], 0] + P[e[1], 0]) == sx]
            es.sort(key=lambda e: P[e[0], 2] + P[e[1], 2])
            col = len(us) - 1 if sx > 0 else 0
            last = None
            for a, b in es:
                zm = (P[a, 2] + P[b, 2]) / 2
                r = int(np.clip(np.argmin(np.abs(zs - zm)), 0, len(zs) - 1))
                gv = g[r][col]
                ia = add(P[a], GUM, wsrc(a))
                ib = add(P[b], GUM, wsrc(b))
                T.append((ia, ib, gv))
                if last is not None and last[1] != gv:
                    T.append((last[0], last[1], gv))
                last = (ib, gv)
        # 口の先: 左右の端の列の間（前のふち）は、切り口の前の辺へ
    # 頬の膜は付けない（v0.99.1 で試した: 口の角に、縦の帯や壁が立って見えた。口の角の後ろは、のどの奥が埋める）
    # のどの奥: 口の角の後ろへ、細くなって暗く沈む
    back = []
    for t in (0.0, 0.5, 1.0):
        row = []
        for k, u in enumerate(us):
            h, j = grid['h'][0][k], grid['j'][0][k]
            hp, jp = V[h], V[j]
            p = (u * half[0] * (0.85 - 0.25 * t), (hp[1] * (1 - t * 0.5) + jp[1] * t * 0.5) if t < 1 else (hp[1] + jp[1]) / 2, zs[0] - 0.08 - 0.14 * t)
            row.append(add(p, THROAT if t > 0 else DEEP, mix(JW[h], JW[j], 0.5 * t + (0 if t < 1 else 0))))
        back.append(row)
    first = [grid['h'][0], back[0], back[1], back[2]]
    for r0, r1 in zip(first[:-1], first[1:]):
        for a in range(len(us) - 1):
            T += [(r0[a], r1[a], r1[a + 1]), (r0[a], r1[a + 1], r0[a + 1])]
    low = []
    for k, u in enumerate(us):
        h, j = grid['h'][0][k], grid['j'][0][k]
        low.append(add((u * half[0] * 0.6, (V[h][1] + V[j][1]) / 2 - 0.02, zs[0] - 0.22), THROAT, mix(JW[h], JW[j], 0.5)))
    for r0, r1 in ((grid['j'][0], low), (back[2], low)):
        for a in range(len(us) - 1):
            T += [(r0[a], r1[a], r1[a + 1]), (r0[a], r1[a + 1], r0[a + 1])]
    # 舌: 床の上に寝た、平たい楕円体（あごに付く）
    jw = {ix['jaw']: 1.0}
    nz, nu = 14, 10
    zc0, zc1 = MOUTH_BACK + 0.04, MOUTH_FRONT - 0.20
    ring = []
    for a in range(nz + 1):
        t = a / nz
        z = zc0 + (zc1 - zc0) * t
        i = int(np.argmin(np.abs(zs - z)))
        floor_y = V[grid['j'][i][len(us) // 2]][1]
        r = (min(1.0, t / 0.15) ** 0.5) * (1 - t) ** 0.45 if t < 1 else 0.0  # 根元は丸く、先は細くとがる
        row = []
        for b in range(nu):
            th = 2 * np.pi * b / nu
            row.append(add((np.cos(th) * 0.15 * r * min(1, half[i] / 0.25), floor_y + 0.03 + np.sin(th) * 0.035 * r, z), TONGUE, jw))
        ring.append(row)
    for r0, r1 in zip(ring[:-1], ring[1:]):
        for b in range(nu):
            c = (b + 1) % nu
            T += [(r0[b], r1[b], r1[c]), (r0[b], r1[c], r0[c])]
    Jm = np.zeros((len(V), 4), np.uint8)
    Wm = np.zeros((len(V), 4), np.uint8)
    for k, w in enumerate(JW):
        items = sorted(w.items(), key=lambda x: -x[1])[:4]
        tot = sum(v for _, v in items) or 1
        q = [int(round(v / tot * 255)) for _, v in items]
        q[0] += 255 - sum(q)
        for m, ((jj, _), qq) in enumerate(zip(items, q)):
            Jm[k, m] = jj
            Wm[k, m] = qq
    return np.array(V), np.array(C, np.float32), Jm, Wm, np.array(T, np.int64)


# ---------------------------------------------------------------- 書き出し
def jpeg(img: Image.Image, size, q=88):
    buf = io.BytesIO()
    img.resize((size, size), Image.LANCZOS).save(buf, 'JPEG', quality=q, optimize=True)
    return buf.getvalue()


def write(path, rig: Glb, body, mouth, base_jpg, mr_jpg, stats):
    doc_in = rig.doc
    w = Writer()
    # 骨の節（名前・親子・基準の位置）は、これまでの GLB のまま写す。体の節だけ入れ替える
    nodes = [dict(n) for n in doc_in['nodes']]
    mesh_node = next(i for i, n in enumerate(nodes) if 'mesh' in n)
    nodes[mesh_node] = {'name': 'Frostald_hi3d', 'mesh': 0, 'skin': 0}
    sk = doc_in['skins'][0]
    skin = {'joints': sk['joints'], 'inverseBindMatrices': w.acc(rig.acc(sk['inverseBindMatrices']).astype('<f4'), 'MAT4', 5126)}
    if 'skeleton' in sk:
        skin['skeleton'] = sk['skeleton']
    prims = []
    P, N, UV, F, J, Wt = body
    prims.append({'attributes': {
        'POSITION': w.acc(P.astype('<f4'), 'VEC3', 5126, 34962, minmax=True),
        'NORMAL': w.acc(N.astype('<f4'), 'VEC3', 5126, 34962),
        'TEXCOORD_0': w.acc(UV.astype('<f4'), 'VEC2', 5126, 34962),
        'JOINTS_0': w.acc(J, 'VEC4', 5121, 34962),
        'WEIGHTS_0': w.acc(Wt, 'VEC4', 5121, 34962, normalized=True)},
        'indices': w.acc(F.astype('<u4').reshape(-1, 1), 'SCALAR', 5125, 34963), 'material': 0})
    mP, mC, jj, ww, mF = mouth
    mN = normals(mP, mF)
    prims.append({'attributes': {
        'POSITION': w.acc(mP.astype('<f4'), 'VEC3', 5126, 34962, minmax=True),
        'NORMAL': w.acc(mN.astype('<f4'), 'VEC3', 5126, 34962),
        'COLOR_0': w.acc(mC.astype('<f4'), 'VEC3', 5126, 34962),
        'JOINTS_0': w.acc(jj, 'VEC4', 5121, 34962),
        'WEIGHTS_0': w.acc(ww, 'VEC4', 5121, 34962, normalized=True)},
        'indices': w.acc(mF.astype('<u4').reshape(-1, 1), 'SCALAR', 5125, 34963), 'material': 1})
    # 動き 56 は、そのまま写す
    anims = []
    for a in doc_in['animations']:
        samplers = []
        for s in a['samplers']:
            ia = rig.doc['accessors'][s['input']]
            inp = rig.acc(s['input']).astype('<f4')
            e = w.acc(inp, 'SCALAR', 5126)
            w.accs[e]['min'], w.accs[e]['max'] = ia.get('min', [float(inp.min())]), ia.get('max', [float(inp.max())])
            oa = rig.doc['accessors'][s['output']]
            out = rig.acc(s['output']).astype('<f4')
            samplers.append({'input': e, 'output': w.acc(out, oa['type'], 5126), 'interpolation': s.get('interpolation', 'LINEAR')})
        anims.append({'name': a['name'], 'channels': a['channels'], 'samplers': samplers})
    img0 = w.view(base_jpg)
    img1 = w.view(mr_jpg)
    doc = {
        'asset': {'version': '2.0', 'generator': 'Kari tools/frostald/hi3d_build.py'},
        'scene': 0, 'scenes': doc_in['scenes'], 'nodes': nodes, 'skins': [skin],
        'meshes': [{'name': 'Frostald_hi3d', 'primitives': prims}],
        'materials': [
            {'name': 'frostald_hi3d', 'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicRoughnessTexture': {'index': 1},
                                                               'metallicFactor': 0.25, 'roughnessFactor': 1.0}},
            {'name': 'frostald_mouth', 'doubleSided': True, 'pbrMetallicRoughness': {'baseColorFactor': [1, 1, 1, 1], 'metallicFactor': 0, 'roughnessFactor': 0.62}}],
        'samplers': [{'magFilter': 9729, 'minFilter': 9987, 'wrapS': 33071, 'wrapT': 33071}],
        'textures': [{'source': 0, 'sampler': 0}, {'source': 1, 'sampler': 0}],
        'images': [{'bufferView': img0, 'mimeType': 'image/jpeg'}, {'bufferView': img1, 'mimeType': 'image/jpeg'}],
        'animations': anims,
        'extras': {'monsterId': 'monster.frostald', 'coordinate': 'Y up +Z forward metres', 'body': 'hi3d-v1', 'source': SRC.name, **stats},
    }
    w.save(path, doc)


def build(kind, src: Glb, rig, names, pos, rigP, rigJ, rigW, images):
    path, tex, mr_tex = OUTS[kind]
    pr = src.doc['meshes'][0]['primitives'][0]
    full = src.acc(pr['attributes']['POSITION']).astype(np.float64)
    _, s = place(full)
    if kind == 'hd':
        P0 = full
        UV = src.acc(pr['attributes']['TEXCOORD_0']).astype(np.float64)
        F = src.acc(pr['indices']).reshape(-1, 3).astype(np.int64)
    else:
        d = np.load(GAME_MESH)
        P0, UV, F = d['pos'].astype(np.float64), d['uv'].astype(np.float64), d['faces'].astype(np.int64)
    # 大きさは、元のモデル（全部の頂点）で決めた倍率と位置で、どちらの版も同じにする
    off = np.array([(full[:, 0].max() + full[:, 0].min()) / 2, full[:, 1].min(), full[:, 2].min()])
    P = (P0 - off) * s + np.array([0, 0, TARGET_Z[0]])
    segs = segments(pos)
    Pb, shift = repose(P, segs)
    first, inv = weld(Pb)
    A, deg = graph(len(first), inv[F])
    Wd, jm = transfer_weights(Pb[first], shift[first], rigP, rigJ, rigW, names, A, deg)
    Wd = Wd[inv]
    ix = {n: k for k, n in enumerate(names)}
    N = normals(Pb, F)
    Pb, F, UV, Wd, both, rims = split_lips(Pb, F, UV, Wd, ix)
    N = np.concatenate([N, N[both]])
    J, Wq = top4(Wd)
    mouth = mouth_mesh(Pb, J, Wq, rims, ix)
    stats = {'triangles': int(len(F)), 'vertices': int(len(Pb)), 'joints': len(names), 'animationClips': len(rig.doc['animations']),
             'mouthTriangles': int(len(mouth[4])), 'lipSplitVertices': int(len(both)), 'scale': round(float(s), 5),
             'bounds': [Pb.min(0).round(3).tolist(), Pb.max(0).round(3).tolist()]}
    base, mr = images
    write(path, rig, (Pb, N, UV, F, J, Wq), mouth, jpeg(base, tex), jpeg(mr, mr_tex, 90), stats)
    print(f'FROSTALD_HI3D_{kind.upper()}_OK', json.dumps({**stats, 'bytes': path.stat().st_size}, ensure_ascii=False))


def reduce(target=400_000):
    """軽い版の形を作る（pymeshlab が要る。art-source の npz を作り直す時だけ。頂点は動かさず、絵の継ぎ目は残す）。"""
    import pymeshlab  # noqa: PLC0415
    src = Glb(SRC)
    pr = src.doc['meshes'][0]['primitives'][0]
    P = src.acc(pr['attributes']['POSITION']).astype(np.float64)
    UV = src.acc(pr['attributes']['TEXCOORD_0']).astype(np.float64)
    F = src.acc(pr['indices']).reshape(-1, 3).astype(np.int32)
    ms = pymeshlab.MeshSet()
    ms.add_mesh(pymeshlab.Mesh(vertex_matrix=P, face_matrix=F, v_tex_coords_matrix=UV))
    ms.meshing_decimation_quadric_edge_collapse(targetfacenum=target, qualitythr=0.4, preserveboundary=True, boundaryweight=2.0,
                                                optimalplacement=False, preservenormal=True, preservetopology=False, planarquadric=False)
    m = ms.current_mesh()
    V, Fn, T = m.vertex_matrix(), m.face_matrix(), m.vertex_tex_coord_matrix()
    used = np.unique(Fn)
    remap = np.full(len(V), -1)
    remap[used] = np.arange(len(used))
    np.savez_compressed(GAME_MESH, pos=V[used].astype(np.float32), uv=T[used].astype(np.float32), faces=remap[Fn].astype(np.uint32))
    print('reduced', len(Fn), 'faces', len(used), 'vertices')


def main():
    if '--reduce' in sys.argv:
        reduce()
        return
    sha = hashlib.sha256(SRC.read_bytes()).hexdigest()
    if '--sha' in sys.argv:
        print(sha)
        return
    if sha != SRC_SHA:
        raise SystemExit(f'元のモデルのハッシュが違う: {sha}')
    src = Glb(SRC)
    rig, names, pos, rigP, rigJ, rigW = load_rig()
    images = [Image.open(io.BytesIO(src.image(i))).convert('RGB') for i in range(2)]
    kinds = [k for k in ('hd', 'game') if f'--{k}' in sys.argv] or ['hd', 'game']
    for kind in kinds:
        build(kind, src, rig, names, pos, rigP, rigJ, rigW, images)


if __name__ == '__main__':
    main()
