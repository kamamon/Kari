#!/usr/bin/env python3
"""スパインゲイルの Hi3D モデル（利用者が Hi3D で作った、骨の無い静止モデル）を、いまの骨 77 本と 53 の動きへ付けて、ゲームが読む GLB を作る。

  入力: art-source/monster/spinegale/hi3d/spinegale_hi3d_source.glb（利用者の Hi3D-2.glb を、18 万三角形・絵 2K へ減らしたもの。SHA-256 を照合する）
        public/assets/models/monsters/spinegale_v3_game.glb（これまでの体。骨・基準の姿勢・逆バインド・53 の動きを、そのまま写す。npm run spinegale:build が作る）
  出力: public/assets/models/monsters/spinegale_hi3d.glb（リポジトリに入れない。npm run spinegale:build の後半。docs/spec.md の 41 章）

やること（numpy・scipy・Pillow だけ。Blender は要らない）:
  1. モデルの関節（下の表。モデルの座標。体の中の線 = 中身のボクセルの中心線から測った）と、骨ごとの太さから、頂点の重みを決める
     （体の中を通る近さ = ボクセルの中の最短の道のり。腹の皮が、近くの脚の骨に付かないように。ガルドロスの道具と同じ考え方）
     尾は、背の線へ下ろした所で、節の重みを決める（尾扇は、最後の節だけ）
     腕の翼の膜（脇腹へ付く薄い膜）は、腕と胴の骨だけ（脚の骨に引かれると、歩く時に裂ける）
  2. モデルは、脚を横へ開き、尾の先を上げ、頭を低くした姿なので、骨の基準の姿勢へ合わせる
     （骨ごとの動き = 向きを骨へ合わせ、骨の長さへ伸び縮み（上限あり）。重みで混ぜる。尾は 1.6 倍ほど伸びる）
     腕は、翼の膜が脇腹へ付いているので、骨の姿勢へ折りたたまず、モデルの姿のまま胸と一緒に動かす（腕の骨の動きは小さい）
     尾扇は、伸ばさずに回して、2 枚が上と下になるように立てる（少し大きくする）
  3. 口: 開いている下あごを、あごの付け根の周りで閉じる（少し開けたまま）。下あごは、あごの骨で動く
  4. 尾を切る節（tail_05）の前と後ろで、重みを分ける（描画が、その節を縮めると、先が 1 点へ消える）

骨の名前・数・並び・基準の位置・動きは変えない（戦闘の追従の表は、これまでの体から作ったもののまま）。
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
SRC = ROOT / 'art-source/monster/spinegale/hi3d/spinegale_hi3d_source.glb'
SRC_SHA = 'e6ba73fb6ff72d96c5934412332db99c297c50a41e1595a856d29ebb6496f498'
RIG = ROOT / 'public/assets/models/monsters/spinegale_v3_game.glb'
OUT = ROOT / 'public/assets/models/monsters/spinegale_hi3d.glb'
DEBUG = ROOT / 'tools/out/spinegale_hi3d'

# モデルの 1 = 5.0m（地面 = モデルのいちばん低い所）。脚・胴・首の長さが、骨の長さと 1 割の内で合う倍率（尾は 1.3 倍ほど伸ばす）
S0 = 5.0

# ---------------------------------------------------------------- モデルの関節（モデルの座標。2026-12-01 に、中身のボクセルの中心線から測った）
# 背の線: (x, y, z, 太さ)。鼻先 → 尾扇の付け根（尾は左へ曲がり、先が上がっている）
SPINE = [
    (0.0060, 0.1027, 0.4809, 0.011), (0.0060, 0.1046, 0.4755, 0.011), (0.0060, 0.1068, 0.4679, 0.011), (0.0060, 0.1087, 0.4584, 0.012),
    (0.0060, 0.1103, 0.4479, 0.014), (0.0060, 0.1111, 0.4372, 0.016), (0.0060, 0.1104, 0.4268, 0.019), (0.0060, 0.1084, 0.4169, 0.022),
    (0.0060, 0.1062, 0.4071, 0.025), (0.0060, 0.1052, 0.3971, 0.027), (0.0060, 0.1053, 0.3869, 0.028), (0.0060, 0.1057, 0.3764, 0.029),
    (0.0060, 0.1055, 0.3659, 0.030), (0.0060, 0.1044, 0.3553, 0.031), (0.0060, 0.1022, 0.3449, 0.032), (0.0061, 0.0989, 0.3346, 0.033),
    (0.0062, 0.0949, 0.3246, 0.033), (0.0064, 0.0904, 0.3150, 0.033), (0.0067, 0.0854, 0.3061, 0.032), (0.0072, 0.0800, 0.2979, 0.031),
    (0.0076, 0.0740, 0.2900, 0.030), (0.0077, 0.0675, 0.2820, 0.030), (0.0074, 0.0607, 0.2737, 0.031), (0.0068, 0.0542, 0.2649, 0.033),
    (0.0063, 0.0483, 0.2556, 0.037), (0.0058, 0.0431, 0.2461, 0.041), (0.0054, 0.0386, 0.2364, 0.045), (0.0050, 0.0352, 0.2268, 0.048),
    (0.0049, 0.0327, 0.2171, 0.050), (0.0052, 0.0309, 0.2072, 0.052), (0.0055, 0.0297, 0.1971, 0.054), (0.0057, 0.0289, 0.1870, 0.055),
    (0.0056, 0.0289, 0.1771, 0.056), (0.0054, 0.0299, 0.1677, 0.056), (0.0048, 0.0320, 0.1585, 0.056), (0.0041, 0.0349, 0.1490, 0.055),
    (0.0035, 0.0379, 0.1389, 0.053), (0.0031, 0.0405, 0.1283, 0.052), (0.0030, 0.0424, 0.1174, 0.051), (0.0030, 0.0439, 0.1066, 0.052),
    (0.0029, 0.0451, 0.0959, 0.053), (0.0026, 0.0460, 0.0853, 0.056), (0.0023, 0.0468, 0.0751, 0.058), (0.0017, 0.0477, 0.0653, 0.058),
    (0.0010, 0.0488, 0.0558, 0.058), (0.0003, 0.0496, 0.0460, 0.056), (-0.0002, 0.0499, 0.0357, 0.053), (-0.0006, 0.0499, 0.0252, 0.050),
    (-0.0011, 0.0501, 0.0148, 0.047), (-0.0016, 0.0504, 0.0048, 0.044), (-0.0022, 0.0503, -0.0050, 0.042), (-0.0027, 0.0496, -0.0150, 0.040),
    (-0.0032, 0.0485, -0.0252, 0.039), (-0.0037, 0.0475, -0.0356, 0.037), (-0.0043, 0.0468, -0.0463, 0.036), (-0.0047, 0.0463, -0.0571, 0.035),
    (-0.0053, 0.0459, -0.0682, 0.034), (-0.0058, 0.0452, -0.0794, 0.033), (-0.0063, 0.0443, -0.0907, 0.032), (-0.0071, 0.0433, -0.1020, 0.030),
    (-0.0079, 0.0423, -0.1132, 0.029), (-0.0085, 0.0413, -0.1244, 0.028), (-0.0089, 0.0402, -0.1355, 0.027), (-0.0093, 0.0392, -0.1464, 0.027),
    (-0.0097, 0.0380, -0.1569, 0.026), (-0.0100, 0.0369, -0.1671, 0.025), (-0.0102, 0.0363, -0.1773, 0.024), (-0.0104, 0.0362, -0.1875, 0.024),
    (-0.0106, 0.0364, -0.1978, 0.023), (-0.0109, 0.0367, -0.2081, 0.022), (-0.0110, 0.0371, -0.2184, 0.022), (-0.0109, 0.0380, -0.2287, 0.021),
    (-0.0104, 0.0394, -0.2390, 0.020), (-0.0094, 0.0409, -0.2495, 0.020), (-0.0078, 0.0423, -0.2598, 0.020), (-0.0058, 0.0437, -0.2699, 0.020),
    (-0.0038, 0.0455, -0.2794, 0.019), (-0.0022, 0.0483, -0.2887, 0.018), (-0.0008, 0.0521, -0.2977, 0.018), (0.0010, 0.0566, -0.3066, 0.018),
    (0.0036, 0.0613, -0.3153, 0.018), (0.0068, 0.0659, -0.3236, 0.018), (0.0100, 0.0697, -0.3309, 0.017), (0.0126, 0.0725, -0.3364, 0.017),
]
# 胴の関節の前後（モデルの z）。骨の胴の関節の並び（腰 → 胸）の割合で決めた
TRUNK_Z = {'pelvis': 0.050, 'body': 0.097, 'lumbar': 0.1375, 'chest': 0.225}
# 頭: 頭の付け根（首とつながる所）・あごの付け根・鼻の骨の所・口の先
HEAD_Z = 0.395
HINGE = (0.0, 0.088, 0.423)
SNOUT_Z = 0.470
# 尾扇（上と下の 2 枚）の先。尾扇は、尾の最後の節（tail_10）で動かす（伸ばさない。2 枚の間の向きを、骨の尾の向きへ。全長が設定図の 6.3m になる）
FAN_TIPS = [(0.114, 0.232, -0.472), (0.147, 0.085, -0.475)]
# 脚: 付け根・ひざ・かかと・足の付け根（指の付け根）・前の指の先（3 本）・後ろの指の先。左右で姿が違う（右足が前）
LEGS = {
    'l': dict(hip=(0.052, 0.030, 0.068), knee=(0.119, -0.040, 0.103), hock=(0.113, -0.131, 0.045), ball=(0.146, -0.205, 0.057),
              toes=[(0.240, -0.230, 0.083), (0.201, -0.218, 0.116), (0.150, -0.221, 0.131)], rear=(0.099, -0.206, 0.056)),
    'r': dict(hip=(-0.050, 0.031, 0.071), knee=(-0.117, -0.052, 0.136), hock=(-0.163, -0.137, 0.090), ball=(-0.184, -0.200, 0.128),
              toes=[(-0.243, -0.224, 0.206), (-0.177, -0.224, 0.227), (-0.123, -0.221, 0.194)], rear=(-0.156, -0.206, 0.098)),
}
# 腕（翼の膜が付く）: 肩・ひじ・手首・爪の先
ARMS = {
    'l': dict(shoulder=(0.050, 0.028, 0.234), elbow=(0.130, 0.000, 0.236), wrist=(0.148, -0.070, 0.290), tip=(0.135, -0.125, 0.350)),
    'r': dict(shoulder=(-0.045, 0.026, 0.228), elbow=(-0.115, 0.005, 0.232), wrist=(-0.142, -0.065, 0.280), tip=(-0.140, -0.130, 0.317)),
}
# のど袋（首の下に垂れる膜）: 真ん中の線の、付け根 → 下の縁（モデルの座標）
DEWLAP = [(0.0, 0.055, 0.370), (0.0, 0.037, 0.370), (0.0, 0.018, 0.370), (0.0, 0.0, 0.370)]

# 口（モデルは口を大きく開けている）: 下あご = あごの付け根より前で、くちびるの線より下。閉じる角度（少し開けたまま）
LIP_SLOPE = -0.25       # くちびるの線: y = HINGE.y + LIP_SLOPE × (z − HINGE.z)
JAW_BACK = 0.25         # 下あごの後ろの縁: z > HINGE.z + JAW_BACK × (HINGE.y − y)
JAW_CLOSE_DEG = 30.0

# 骨ごとの太さ（m。重みを決める近さを、これで割る）
RADIUS = {
    'pelvis': 0.27, 'body': 0.28, 'lumbar': 0.28, 'chest': 0.26, 'neck_01': 0.17, 'neck_02': 0.15, 'head': 0.13, 'jaw': 0.08,
    'tail': (0.22, 0.08), 'hind_upper': 0.17, 'hind_lower': 0.11, 'hock': 0.08, 'metatarsus': 0.07,
    'fore_upper': 0.09, 'fore_lower': 0.07, 'wrist': 0.06, 'dewlap': 0.06,
}
POWER = 6.0
VOXEL = 0.03
CUT_BONE = 'tail_05'
# 伸び縮みの上限（骨の長さへ合わせる時。尾は、骨の節の間がモデルの 1.62 倍）
STRETCH = {'trunk': (0.75, 1.25), 'neck': (0.75, 1.2), 'head': (0.9, 1.1), 'tail': (0.8, 1.7), 'leg': (0.8, 1.3)}
# 腕の翼の膜: 腕の骨が主の頂点から、この厚さ（m）より薄い所だけを通って届く頂点。重みは、腕と胴の骨だけ
MEMBRANE_THIN = 0.08
MEMBRANE_BONES = ('fore_upper', 'fore_lower', 'wrist')
MEMBRANE_TRUNK = ('chest', 'lumbar', 'body')
LEG_BONES = ('hind_upper', 'hind_lower', 'hock', 'metatarsus')


# ---------------------------------------------------------------- 読み書き
def read_glb(path: pathlib.Path):
    b = path.read_bytes()
    assert b[:4] == b'glTF', path
    jl = struct.unpack_from('<I', b, 12)[0]
    doc = json.loads(b[20:20 + jl])
    bl = struct.unpack_from('<I', b, 20 + jl)[0]
    return doc, b[28 + jl:28 + jl + bl], b


CT = {5120: 'i1', 5121: 'u1', 5122: '<i2', 5123: '<u2', 5125: '<u4', 5126: '<f4'}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


def accessor(doc, blob, i):
    a = doc['accessors'][i]
    v = doc['bufferViews'][a['bufferView']]
    n, c = a['count'], NC[a['type']]
    dt = np.dtype(CT[a['componentType']])
    stride = v.get('byteStride', 0)
    off = v.get('byteOffset', 0) + a.get('byteOffset', 0)
    if stride and stride != dt.itemsize * c:
        raw = np.frombuffer(blob, dtype=np.uint8, count=stride * (n - 1) + dt.itemsize * c, offset=off)
        out = np.stack([np.frombuffer(raw[k * stride:k * stride + dt.itemsize * c].tobytes(), dtype=dt) for k in range(n)])
    else:
        out = np.frombuffer(blob, dtype=dt, count=n * c, offset=off).reshape(n, c)
    return out if c > 1 else out.reshape(-1)


def load_source():
    raw = SRC.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    if sha != SRC_SHA:
        sys.exit(f'元のモデルのハッシュが違う: {sha}（{SRC}）')
    doc, blob, _ = read_glb(SRC)
    pr = doc['meshes'][0]['primitives'][0]
    P = accessor(doc, blob, pr['attributes']['POSITION']).astype(np.float64)
    UV = accessor(doc, blob, pr['attributes']['TEXCOORD_0']).astype(np.float64)
    F = accessor(doc, blob, pr['indices']).astype(np.int64).reshape(-1, 3)
    images = []
    for im in doc['images']:
        v = doc['bufferViews'][im['bufferView']]
        images.append(blob[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']])
    return P, UV, F, images


def quat_mat(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def load_rig():
    """これまでの体の GLB から、骨（名前・親・基準の姿勢のワールドの位置）と、写すための文書と中身。"""
    if not RIG.exists():
        sys.exit(f'{RIG} が無い（npm run spinegale:build で作る）')
    doc, blob, _ = read_glb(RIG)
    nodes = doc['nodes']
    parent = {}
    for i, n in enumerate(nodes):
        for c in n.get('children', []):
            parent[c] = i
    W: dict[int, np.ndarray] = {}

    def world(i):
        if i not in W:
            n = nodes[i]
            M = np.eye(4)
            if 'matrix' in n:
                M = np.array(n['matrix']).reshape(4, 4).T
            else:
                M[:3, :3] = quat_mat(n.get('rotation', [0, 0, 0, 1])) @ np.diag(n.get('scale', [1, 1, 1]))
                M[:3, 3] = n.get('translation', [0, 0, 0])
            W[i] = (world(parent[i]) @ M) if i in parent else M
        return W[i]

    joints = doc['skins'][0]['joints']
    names = [nodes[j]['name'] for j in joints]
    assert len(names) == 77 and len(set(names)) == 77, len(names)
    pos = np.array([world(j)[:3, 3] for j in joints])
    par = [nodes[parent[j]]['name'] if j in parent and parent[j] in joints else None for j in joints]
    return doc, blob, names, par, pos


# ---------------------------------------------------------------- 形の道具（ガルドロスの道具と同じ）
def weld(P):
    key = np.round(P / 1e-6).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    return P[first], inv.reshape(-1)


def vertex_normals(P, F):
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    N = np.zeros_like(P)
    for k in range(3):
        np.add.at(N, F[:, k], n)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


def graph_of(nv, F):
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    e = np.unique(np.sort(e, axis=1), axis=0)
    A = sparse.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(nv, nv))
    A = (A + A.T).tocsr()
    return A, np.asarray(A.sum(axis=1)).ravel()


def smooth(values, A, deg, rounds, keep=0.5):
    D = sparse.diags(1.0 / np.maximum(deg, 1))
    for _ in range(rounds):
        values = keep * values + (1 - keep) * (D @ (A @ values))
    return values


def rot_between(a, b):
    a = a / np.linalg.norm(a)
    b = b / np.linalg.norm(b)
    v = np.cross(a, b)
    c = float(a @ b)
    if np.linalg.norm(v) < 1e-9:
        return np.eye(3) if c > 0 else np.diag([1.0, -1.0, -1.0])
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k / (1 + c)


def along(u_from, u_to, lo, hi):
    """向き u_from を u_to へ回し、その向きにだけ伸び縮みさせる（3×3）。伸び縮みは lo〜hi に収める。"""
    a = u_from / np.linalg.norm(u_from)
    s = float(np.clip(np.linalg.norm(u_to) / np.linalg.norm(u_from), lo, hi))
    return rot_between(u_from, u_to) @ (np.eye(3) + (s - 1) * np.outer(a, a)), s


def frame_rotation(a1, n1, a2, n2):
    """向き a1 を a2 へ、a1 に直交する n1 の向きを、a2 に直交する n2 の向きへ回す（3×3）。"""
    def frame(a, n):
        e1 = a / np.linalg.norm(a)
        e2 = n - (n @ e1) * e1
        e2 /= np.linalg.norm(e2)
        return np.stack([e1, e2, np.cross(e1, e2)], axis=1)
    return frame(a2, n2) @ frame(a1, n1).T


def affine(M, pivot, to):
    T = np.eye(4)
    T[:3, :3] = M
    T[:3, 3] = np.asarray(to) - M @ np.asarray(pivot)
    return T


def rot_x(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def seg_dist(P, a, b):
    ab = b - a
    t = np.clip(((P - a) @ ab) / max(float(ab @ ab), 1e-12), 0, 1)
    return np.linalg.norm(P - (a + t[:, None] * ab), axis=1)


class Solid:
    """モデルの中身のボクセル。体の中を通る道のりを測る（ガルドロスの道具と同じ）。"""

    def __init__(self, P, F, h=VOXEL):
        self.h = h
        self.lo = P.min(0) - 3 * h
        dims = np.ceil((P.max(0) + 3 * h - self.lo) / h).astype(int) + 1
        shell = np.zeros(dims, dtype=bool)
        a, b, c = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]
        pts = np.concatenate([P, (a + b + c) / 3, (a + b) / 2, (b + c) / 2, (c + a) / 2])
        ix = self.index(pts)
        shell[ix[:, 0], ix[:, 1], ix[:, 2]] = True
        fat = ndimage.binary_dilation(shell, iterations=1)
        filled = ndimage.binary_fill_holes(fat)
        self.solid = ndimage.binary_erosion(filled, iterations=1) | shell
        self.dims = dims

    def index(self, p):
        return np.floor((np.asarray(p) - self.lo) / self.h).astype(int)

    def add_segment(self, a, b):
        n = max(2, int(np.linalg.norm(np.asarray(b) - np.asarray(a)) / (self.h * 0.5)) + 1)
        pts = np.asarray(a)[None] + (np.asarray(b) - np.asarray(a))[None] * np.linspace(0, 1, n)[:, None]
        ix = np.clip(np.unique(self.index(pts), axis=0), 0, self.dims - 1)
        self.solid[ix[:, 0], ix[:, 1], ix[:, 2]] = True
        return ix

    def build_graph(self):
        s = self.solid
        self.id = -np.ones(s.shape, dtype=np.int64)
        self.id[s] = np.arange(int(s.sum()))
        n = int(s.sum())
        rows, cols, vals = [], [], []
        X, Y, Z = s.shape
        for dx, dy, dz in [(dx, dy, dz) for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1) if (dx, dy, dz) > (0, 0, 0)]:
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
        return csgraph.dijkstra(self.G, directed=False, indices=ids[ids >= 0], min_only=True)

    def sample(self, field, P):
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
        return np.where(wsum <= 0, np.inf, out / np.maximum(wsum, 1e-12))


# ---------------------------------------------------------------- モデルの関節（m）
class Model:
    """モデルの座標 → m（地面 = 0）と、背の線の上の点。"""

    def __init__(self, P):
        self.ground = float(P[:, 1].min())
        sp = np.array(SPINE)
        self.spine = self.m(sp[:, :3])
        self.spine_r = sp[:, 3] * S0
        self.s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(self.spine, axis=0), axis=1))])

    def m(self, p):
        p = np.asarray(p, dtype=np.float64)
        return (p - np.array([0.0, self.ground, 0.0])) * S0

    def at_s(self, s):
        return np.array([np.interp(s, self.s, self.spine[:, k]) for k in range(3)])

    def s_at_z(self, z_model):
        """背の線の上で、モデルの z の所（線は前から後ろへ z が減る）。"""
        z = z_model * S0
        zs = self.spine[:, 2]
        return float(np.interp(-z, -zs, self.s))

    def at_z(self, z_model):
        return self.at_s(self.s_at_z(z_model))


def model_joints(md: Model, names, rest):
    """モデルでの関節（骨の名前 → 位置、m）と、重みを決める線（骨の名前 → [(a, b)]）。"""
    idx = {n: i for i, n in enumerate(names)}
    K = {n: rest[idx[n]] for n in names}
    J: dict[str, np.ndarray] = {}
    for n, z in TRUNK_Z.items():
        J[n] = md.at_z(z)
    # 首: 胸 → 頭の付け根を、骨の首の関節の間の長さの割合で分ける
    s_chest, s_head = md.s_at_z(TRUNK_Z['chest']), md.s_at_z(HEAD_Z)
    rig_neck = [np.linalg.norm(K['neck_01'] - K['chest']), np.linalg.norm(K['neck_02'] - K['neck_01']), np.linalg.norm(K['head'] - K['neck_02'])]
    cum = np.cumsum(rig_neck) / sum(rig_neck)
    J['neck_01'] = md.at_s(s_chest + (s_head - s_chest) * cum[0])
    J['neck_02'] = md.at_s(s_chest + (s_head - s_chest) * cum[1])
    J['head'] = md.at_s(s_head)
    J['jaw'] = md.m(HINGE)
    J['snout'] = md.at_z(SNOUT_Z)
    J['tip'] = md.spine[0].copy()
    # 尾: 腰 → 尾扇の付け根（背の線の終わり）を、骨の尾の節の間の長さの割合で分ける
    tail = [f'tail_{i:02d}' for i in range(1, 11)]
    chain = [K['pelvis']] + [K[t] for t in tail]
    seg = np.linalg.norm(np.diff(np.array(chain), axis=0), axis=1)
    cum = np.cumsum(seg) / seg.sum()
    s_pelvis = md.s_at_z(TRUNK_Z['pelvis'])
    tail_s = {'pelvis': s_pelvis}
    for t, f in zip(tail, cum):
        tail_s[t] = s_pelvis + (md.s[-1] - s_pelvis) * f
        J[t] = md.at_s(tail_s[t])
    fan_mid = md.m(np.mean(FAN_TIPS, axis=0))
    # 脚と腕
    for side, L in LEGS.items():
        J[f'hind_upper_{side}'] = md.m(L['hip'])
        J[f'hind_lower_{side}'] = md.m(L['knee'])
        J[f'hock_{side}'] = md.m(L['hock'])
        J[f'metatarsus_{side}'] = md.m(L['ball'])
        J[f'toes_{side}'] = md.m(np.mean(L['toes'], axis=0))
    for side, A in ARMS.items():
        J[f'fore_upper_{side}'] = md.m(A['shoulder'])
        J[f'fore_lower_{side}'] = md.m(A['elbow'])
        J[f'wrist_{side}'] = md.m(A['wrist'])
        J[f'hand_{side}'] = md.m(A['tip'])
    dw = [md.m(p) for p in DEWLAP]

    r = RADIUS
    segs: dict[str, tuple[list[tuple[np.ndarray, np.ndarray]], float]] = {}
    segs['pelvis'] = ([(J['pelvis'], J['body']), (J['pelvis'], J['tail_01'])], r['pelvis'])
    segs['body'] = ([(J['body'], J['lumbar'])], r['body'])
    segs['lumbar'] = ([(J['lumbar'], J['chest'])], r['lumbar'])
    segs['chest'] = ([(J['chest'], J['neck_01'])], r['chest'])
    segs['neck_01'] = ([(J['neck_01'], J['neck_02'])], r['neck_01'])
    segs['neck_02'] = ([(J['neck_02'], J['head'])], r['neck_02'])
    up = np.array([0, 0.02 * S0, 0])
    segs['head'] = ([(J['head'] + up, J['tip'] + up * 0.5)], r['head'])
    jaw_tip = md.m((0.0, 0.045, 0.465))
    segs['jaw'] = ([(J['jaw'] + (jaw_tip - J['jaw']) * 0.3, jaw_tip)], r['jaw'])
    for i, t in enumerate(tail):
        nxt = J[tail[i + 1]] if i < 9 else fan_mid
        f = i / 9
        segs[t] = ([(J[t], nxt)], r['tail'][0] + (r['tail'][1] - r['tail'][0]) * f)
    for side in ('l', 'r'):
        hip, knee, hock, ball, toes = (J[f'{k}_{side}'] for k in ('hind_upper', 'hind_lower', 'hock', 'metatarsus', 'toes'))
        segs[f'hind_upper_{side}'] = ([(hip + (knee - hip) * 0.3, knee)], r['hind_upper'])
        segs[f'hind_lower_{side}'] = ([(knee, hock)], r['hind_lower'])
        segs[f'hock_{side}'] = ([(hock, ball)], r['hock'])
        L = LEGS[side]
        segs[f'metatarsus_{side}'] = ([(ball, md.m(t)) for t in L['toes']] + [(ball, md.m(L['rear']))], r['metatarsus'])
        sh, el, wr, tip = (J[f'{k}_{side}'] for k in ('fore_upper', 'fore_lower', 'wrist', 'hand'))
        segs[f'fore_upper_{side}'] = ([(sh + (el - sh) * 0.3, el)], r['fore_upper'])
        segs[f'fore_lower_{side}'] = ([(el, wr)], r['fore_lower'])
        segs[f'wrist_{side}'] = ([(wr, tip)], r['wrist'])
    for k, n in enumerate(('dewlap_01', 'dewlap_02', 'dewlap_03')):
        segs[n] = ([(dw[k], dw[k + 1])], r['dewlap'])
    return J, segs, tail_s


# ---------------------------------------------------------------- 重み
def local_thickness(solid: Solid, P, radius_vox=3):
    """頂点のまわり（3 ボクセルの球）の、中身の深さのいちばん大きい値（m）。薄い膜・とげで小さい。"""
    edt = ndimage.distance_transform_edt(solid.solid) * solid.h
    r = radius_vox
    zz, yy, xx = np.mgrid[-r:r + 1, -r:r + 1, -r:r + 1]
    lt = ndimage.maximum_filter(edt, footprint=(xx * xx + yy * yy + zz * zz) <= r * r)
    ix = np.clip(solid.index(P), 0, solid.dims - 1)
    return lt[ix[:, 0], ix[:, 1], ix[:, 2]]


def bind_weights(Pw, Fw, segs, names, solid: Solid):
    order = list(segs.keys())
    seeds = []
    for n in order:
        seeds.append(np.concatenate([solid.add_segment(a, b) for a, b in segs[n][0]]))
    nv = solid.build_graph()
    print(f'  ボクセル {nv}（{VOXEL * 100:.0f}cm）', flush=True)
    D = np.zeros((len(Pw), len(order)))
    for k, s in enumerate(seeds):
        D[:, k] = solid.sample(solid.distance_from(s), Pw)
        bad = ~np.isfinite(D[:, k])
        if bad.any():
            D[bad, k] = np.min([seg_dist(Pw[bad], a, b) for a, b in segs[order[k]][0]], axis=0)
    rad = np.array([segs[n][1] for n in order])
    rel = np.maximum(D, 0.01) / rad[None]
    W = (rel.min(axis=1, keepdims=True) / rel) ** POWER
    W /= W.sum(axis=1, keepdims=True)
    idx = {nm: i for i, nm in enumerate(names)}
    full = np.zeros((len(Pw), len(names)))
    for k, nm in enumerate(order):
        full[:, idx[nm]] = W[:, k]
    return full, D, order, rad


def spine_param(md: Model, P, chunk=20000):
    """頂点を背の線へ下ろした所の、線の上の道のり（m）。線の端より先は、端。"""
    a, b = md.spine[:-1], md.spine[1:]
    ab = b - a
    L2 = np.maximum((ab * ab).sum(1), 1e-12)
    out = np.empty(len(P))
    for i in range(0, len(P), chunk):
        p = P[i:i + chunk]
        t = np.clip(((p[:, None, :] - a[None]) * ab[None]).sum(2) / L2[None], 0, 1)
        d = np.linalg.norm(p[:, None, :] - (a[None] + t[:, :, None] * ab[None]), axis=2)
        k = d.argmin(1)
        out[i:i + chunk] = md.s[k] + t[np.arange(len(p)), k] * np.sqrt(L2[k])
    return out


def tail_weights(md: Model, P, W, tail_s, names):
    """尾: 背の線へ下ろした所で、節の重み（節の真ん中で 1、隣の節の真ん中で 0）。尾扇（線の端より先）は、最後の節だけ。
    尾の付け根（1 つ目と 2 つ目の節の間）で、体の中の近さの重みから移る。脚の頂点（尾と腰の重みが少ない）は変えない。"""
    idx = {n: i for i, n in enumerate(names)}
    bones = ['pelvis'] + [f'tail_{i:02d}' for i in range(1, 11)]
    sj = np.array([tail_s[b] for b in bones])
    nodes = np.concatenate([(sj[:-1] + sj[1:]) / 2, sj[-1:]])
    s = spine_param(md, P)
    k = np.clip(np.searchsorted(nodes, s, side='right') - 1, 0, len(nodes) - 2)
    f = np.clip((s - nodes[k]) / (nodes[k + 1] - nodes[k]), 0, 1)
    f = np.where(s <= nodes[0], 0.0, f)
    H = np.zeros_like(W)
    cols = np.array([idx[b] for b in bones])
    H[np.arange(len(P)), cols[k]] += 1 - f
    H[np.arange(len(P)), cols[k + 1]] += f
    u = np.clip((s - sj[1]) / (sj[2] - sj[1]), 0, 1)
    blend = u * u * (3 - 2 * u) * np.clip(W[:, cols].sum(1), 0, 1)
    out = W * (1 - blend)[:, None] + H * blend[:, None]
    return out / out.sum(1, keepdims=True), s


def membrane_regions(W, LT, A, names):
    """腕（翼の膜を含む）の頂点: 腕の骨が主の頂点から、薄い所（膜）だけを通って届く頂点。左右ごと。"""
    idx = {n: i for i, n in enumerate(names)}
    Ac = A.tocoo()
    out = {}
    for side in ('l', 'r'):
        arm = [idx[f'{b}_{side}'] for b in MEMBRANE_BONES]
        seed = W[:, arm].sum(1) > 0.5
        ok = seed | (LT < MEMBRANE_THIN)
        m = ok[Ac.row] & ok[Ac.col]
        G = sparse.coo_matrix((np.ones(int(m.sum())), (Ac.row[m], Ac.col[m])), shape=A.shape)
        _, lab = csgraph.connected_components(G, directed=False)
        out[side] = np.isin(lab, np.unique(lab[seed])) & ok
    return out


def membrane_weights(W, regions, D, order, rad, names):
    """腕の頂点の重みを、腕と胴の骨だけで決め直す（体の中の近さから。脚の骨を使わない）。"""
    idx = {n: i for i, n in enumerate(names)}
    for side, reg in regions.items():
        keep = [f'{b}_{side}' for b in MEMBRANE_BONES] + list(MEMBRANE_TRUNK)
        cols = [order.index(b) for b in keep]
        rel = np.maximum(D[np.ix_(reg, cols)], 0.01) / rad[cols][None]
        w = (rel.min(1, keepdims=True) / rel) ** POWER
        W[reg] = 0
        W[np.ix_(reg, [idx[b] for b in keep])] = w / w.sum(1, keepdims=True)
    return W


def keep_only(W, regions, names):
    """腕の頂点から、腕と胴のほかの骨の重みを外す（ならした後に、もう一度）。"""
    idx = {n: i for i, n in enumerate(names)}
    for side, reg in regions.items():
        keep = [idx[f'{b}_{side}'] for b in MEMBRANE_BONES] + [idx[b] for b in MEMBRANE_TRUNK]
        mask = np.zeros(W.shape[1], dtype=bool)
        mask[keep] = True
        W[np.ix_(reg, ~mask)] = 0
        W[reg] /= W[reg].sum(1, keepdims=True)
    return W


def prune(W, keep=4):
    order = np.argsort(-W, axis=1)[:, :keep]
    w = np.take_along_axis(W, order, axis=1)
    w[w < 0.004] = 0
    w /= np.maximum(w.sum(axis=1, keepdims=True), 1e-12)
    out = np.zeros_like(W)
    np.put_along_axis(out, order, w, axis=1)
    return out


# ---------------------------------------------------------------- 骨の基準の姿勢へ合わせる
def fit_transforms(J, names, parent, rest, md: Model, quiet=False):
    """骨ごとの、モデル（m）→ 骨の基準の姿勢の動き（4×4）。無い骨は、親と同じ。"""
    idx = {n: i for i, n in enumerate(names)}
    K = {n: rest[idx[n]] for n in names}
    T: dict[str, np.ndarray] = {}
    log = []

    def chain(bone, child_model, child_rig, kind):
        M, s = along(child_model - J[bone], child_rig - K[bone], *STRETCH[kind])
        T[bone] = affine(M, J[bone], K[bone])
        log.append(f'{bone} ×{s:.2f}')

    chain('pelvis', J['body'], K['body'], 'trunk')
    chain('body', J['lumbar'], K['lumbar'], 'trunk')
    chain('lumbar', J['chest'], K['chest'], 'trunk')
    chain('chest', J['neck_01'], K['neck_01'], 'trunk')
    chain('neck_01', J['neck_02'], K['neck_02'], 'neck')
    chain('neck_02', J['head'], K['head'], 'neck')
    chain('head', J['snout'], K['snout'], 'head')
    # 下あご: 頭と同じ動きに、付け根の周りで閉じる回り（モデルの座標の x 軸の周り）を先に掛ける
    close = affine(rot_x(-np.radians(JAW_CLOSE_DEG)), J['jaw'], J['jaw'])
    T['jaw'] = T['head'] @ close
    tail = [f'tail_{i:02d}' for i in range(1, 11)]
    for i, t in enumerate(tail[:-1]):
        chain(t, J[tail[i + 1]], K[tail[i + 1]], 'tail')
    # 最後の節（尾扇が付く）: 2 枚の尾扇の間の向きを骨の尾の向きへ、尾扇の面を縦に立てる（上の 1 枚が上）。伸ばさない
    B = J['tail_10']
    up_lobe, low_lobe = md.m(FAN_TIPS[0]) - B, md.m(FAN_TIPS[1]) - B
    mid = up_lobe / np.linalg.norm(up_lobe) + low_lobe / np.linalg.norm(low_lobe)
    n_m = np.cross(up_lobe, low_lobe)
    a_r = K['tail_10'] - K['tail_09']
    R = frame_rotation(mid, n_m, a_r, np.array([1.0, 0, 0]))
    if (R @ up_lobe)[1] < (R @ low_lobe)[1]:
        R = frame_rotation(mid, n_m, a_r, np.array([-1.0, 0, 0]))
    T['tail_10'] = affine(R, B, K['tail_10'])
    log.append(f'tail_10（尾扇）回り {np.degrees(np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1))):.0f}°')
    for side in ('l', 'r'):
        chain(f'hind_upper_{side}', J[f'hind_lower_{side}'], K[f'hind_lower_{side}'], 'leg')
        chain(f'hind_lower_{side}', J[f'hock_{side}'], K[f'hock_{side}'], 'leg')
        chain(f'hock_{side}', J[f'metatarsus_{side}'], K[f'metatarsus_{side}'], 'leg')
        # 足: 前の指の向きを、骨の真ん中の指の向きへ（水平の向きだけを合わせ、足の裏は地面へ）
        fwd_m = J[f'toes_{side}'] - J[f'metatarsus_{side}']
        fwd_r = K[f'toe_middle_tip_{side}'] - K[f'metatarsus_{side}']
        fm, fr = fwd_m * [1, 0, 1], fwd_r * [1, 0, 1]
        R = rot_between(fm, fr)
        sole = J[f'metatarsus_{side}'] * [1, 0, 1]                       # モデルの足の付け根の、真下の地面
        T[f'metatarsus_{side}'] = affine(R, sole, K[f'metatarsus_{side}'] * [1, 0, 1])
        # 腕: 翼の膜が脇腹へ付いているので、骨の姿勢へ折りたたまない（モデルの姿のまま、胸と一緒に動かす）
        for b in MEMBRANE_BONES:
            T[f'{b}_{side}'] = T['chest'].copy()
    for n in ('dewlap_01', 'dewlap_02', 'dewlap_03'):
        T[n] = T['neck_02'].copy()
    # 無い骨は、親と同じ
    for n in names:
        p = n
        while p not in T and p is not None:
            p = parent[idx[p]]
        T[n] = T[p] if p is not None else np.eye(4)
    if not quiet:
        print('  伸び縮み: ' + '・'.join(log))
    return T


def deform(P, W, T, names):
    out = np.zeros_like(P)
    Ph = np.concatenate([P, np.ones((len(P), 1))], axis=1)
    for i, n in enumerate(names):
        w = W[:, i]
        if not w.any():
            continue
        m = w > 0
        out[m] += w[m, None] * (Ph[m] @ T[n].T)[:, :3]
    return out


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

    def acc(self, a, typ, comp, target=None, minmax=False):
        a = np.ascontiguousarray(a)
        e = {'bufferView': self.view(a.tobytes(), target), 'componentType': comp, 'count': len(a), 'type': typ}
        if minmax:
            e['min'] = np.atleast_1d(a.min(0)).tolist()
            e['max'] = np.atleast_1d(a.max(0)).tolist()
        self.accs.append(e)
        return len(self.accs) - 1

    def copy_acc(self, doc, blob, i):
        """元の GLB の値を、そのまま写す（動きの時刻と値・逆バインド）。"""
        a = dict(doc['accessors'][i])
        data = accessor(doc, blob, i)
        e = {k: v for k, v in a.items() if k not in ('bufferView', 'byteOffset')}
        e['bufferView'] = self.view(np.ascontiguousarray(data).tobytes())
        self.accs.append(e)
        return len(self.accs) - 1

    def save(self, path, doc):
        doc = {**doc, 'buffers': [{'byteLength': len(self.buf) + (-len(self.buf)) % 4}], 'bufferViews': self.views, 'accessors': self.accs}
        js = json.dumps(doc, separators=(',', ':'), ensure_ascii=False).encode()
        js += b' ' * ((-len(js)) % 4)
        while len(self.buf) % 4:
            self.buf.append(0)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix('.tmp')
        with tmp.open('wb') as o:
            o.write(struct.pack('<4sII', b'glTF', 2, 28 + len(js) + len(self.buf)))
            o.write(struct.pack('<I4s', len(js), b'JSON'))
            o.write(js)
            o.write(struct.pack('<I4s', len(self.buf), b'BIN\0'))
            o.write(self.buf)
        tmp.replace(path)


def skin_arrays(W):
    order = np.argsort(-W, axis=1)[:, :4]
    w = np.take_along_axis(W, order, axis=1)
    order = np.where(w > 0, order, 0)
    w = w / w.sum(axis=1, keepdims=True)
    return order.astype('u1'), w.astype('<f4')


def write_game(path, rig_doc, rig_blob, body, images):
    """これまでの体の GLB の、節（骨）・皮の骨・動きはそのまま。形と材質だけを、Hi3D のものにする。"""
    g = GlbWriter()
    jo, wt = skin_arrays(body['W'])
    attrs = {
        'POSITION': g.acc(body['P'].astype('<f4'), 'VEC3', 5126, 34962, True),
        'NORMAL': g.acc(body['N'].astype('<f4'), 'VEC3', 5126, 34962),
        'TEXCOORD_0': g.acc(body['UV'].astype('<f4'), 'VEC2', 5126, 34962),
        'JOINTS_0': g.acc(jo, 'VEC4', 5121, 34962),
        'WEIGHTS_0': g.acc(wt, 'VEC4', 5126, 34962),
    }
    prim = {'attributes': attrs, 'indices': g.acc(body['F'].astype('<u4').reshape(-1), 'SCALAR', 5125, 34963), 'material': 0}
    skin = dict(rig_doc['skins'][0])
    skin['inverseBindMatrices'] = g.copy_acc(rig_doc, rig_blob, skin['inverseBindMatrices'])
    anims = []
    for an in rig_doc['animations']:
        samplers = [{**s, 'input': g.copy_acc(rig_doc, rig_blob, s['input']), 'output': g.copy_acc(rig_doc, rig_blob, s['output'])} for s in an['samplers']]
        anims.append({**an, 'samplers': samplers})
    nodes = [dict(n) for n in rig_doc['nodes']]
    mesh_nodes = [i for i, n in enumerate(nodes) if 'mesh' in n]
    assert len(mesh_nodes) == 1, mesh_nodes
    nodes[mesh_nodes[0]] = {**nodes[mesh_nodes[0]], 'name': 'Spinegale_hi3d', 'mesh': 0, 'skin': 0}
    imgs = [{'bufferView': g.view(d), 'mimeType': 'image/jpeg'} for d in images]
    g.save(path, {
        'asset': {'version': '2.0', 'generator': 'Kari tools/spinegale/hi3d_build.py'},
        'scene': rig_doc.get('scene', 0), 'scenes': rig_doc['scenes'], 'nodes': nodes,
        'meshes': [{'name': 'Spinegale_hi3d', 'primitives': [prim]}], 'skins': [skin], 'animations': anims,
        'materials': [{'name': 'spinegale_hi3d', 'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicRoughnessTexture': {'index': 1}}}],
        'textures': [{'source': 0}, {'source': 1}], 'images': imgs,
    })


def write_static(path, P, N, UV, F, images):
    g = GlbWriter()
    pa = g.acc(P.astype('<f4'), 'VEC3', 5126, 34962, True)
    na = g.acc(N.astype('<f4'), 'VEC3', 5126, 34962)
    ua = g.acc(UV.astype('<f4'), 'VEC2', 5126, 34962)
    ia = g.acc(F.astype('<u4').reshape(-1), 'SCALAR', 5125, 34963)
    imgs = [{'bufferView': g.view(d), 'mimeType': 'image/jpeg'} for d in images]
    g.save(path, {
        'asset': {'version': '2.0', 'generator': 'Kari tools/spinegale/hi3d_build.py'}, 'scene': 0, 'scenes': [{'nodes': [0]}],
        'nodes': [{'name': 'spinegale_hi3d_fit', 'mesh': 0}],
        'meshes': [{'primitives': [{'attributes': {'POSITION': pa, 'NORMAL': na, 'TEXCOORD_0': ua}, 'indices': ia, 'material': 0}]}],
        'materials': [{'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicRoughnessTexture': {'index': 1}}}],
        'textures': [{'source': 0}, {'source': 1}], 'images': imgs,
    })


# ---------------------------------------------------------------- 本体
def main():
    debug = '--debug' in sys.argv
    P0, UV, F, images = load_source()
    rig_doc, rig_blob, names, parent, rest = load_rig()
    idx = {n: i for i, n in enumerate(names)}
    md = Model(P0)
    P = md.m(P0)
    Pw, inv = weld(P)
    Fw = inv[F]
    Fw = Fw[(Fw[:, 0] != Fw[:, 1]) & (Fw[:, 1] != Fw[:, 2]) & (Fw[:, 2] != Fw[:, 0])]
    print(f'元のモデル: 頂点 {len(P)}（まとめて {len(Pw)}）・三角形 {len(F)}・倍率 {S0}', flush=True)
    A, deg = graph_of(len(Pw), Fw)
    J, segs, tail_s = model_joints(md, names, rest)
    print('重み', flush=True)
    solid = Solid(Pw, Fw)
    LT = local_thickness(solid, Pw)
    W, D, order, rad = bind_weights(Pw, Fw, segs, names, solid)
    W = smooth(W, A, deg, 6)
    # 尾: 背の線へ下ろした所で決める（尾扇は最後の節だけ）
    legs = [idx[f'{b}_{s}'] for b in LEG_BONES for s in 'lr']
    W0 = W.copy()
    W, s_v = tail_weights(md, Pw, W, tail_s, names)
    moved = np.abs(W - W0).sum(1) > 0.05
    print(f'  尾: 背の線から決めた頂点 {int(moved.sum())}（そのうち脚の重みが 2 割を超える頂点 {int((moved & (W0[:, legs].sum(1) > 0.2)).sum())}）')
    # 腕の翼の膜: 腕と胴の骨だけ
    regions = membrane_regions(W, LT, A, names)
    W = membrane_weights(W, regions, D, order, rad, names)
    W = smooth(W, A, deg, 2)
    W = keep_only(W, regions, names)
    print('  腕（翼の膜を含む）: ' + '・'.join(f'{s} {int(r.sum())}' for s, r in regions.items()))

    # 口: 下あご（あごの付け根より前で、くちびるの線より下）は、頭とあごだけで動かす
    Pm = Pw / S0 + np.array([0.0, md.ground, 0.0])          # モデルの座標
    hz, hy = HINGE[2], HINGE[1]
    lower = (Pm[:, 2] > hz + JAW_BACK * (hy - Pm[:, 1])) & (Pm[:, 1] < hy + LIP_SLOPE * (Pm[:, 2] - hz)) & (np.abs(Pm[:, 0]) < 0.045)
    ramp = np.clip((Pm[:, 2] - hz) / 0.012, 0, 1) * lower
    ramp = smooth(ramp, A, deg, 2) * (Pm[:, 2] > hz - 0.01)
    ramp = ramp * ramp * (3 - 2 * ramp)
    # 口のまわり（付け根より前）は、首やのど袋の骨に引かれないように、頭とあごだけで動かす（face = その割合）
    face = np.clip((Pm[:, 2] - (hz - 0.02)) / 0.03, 0, 1) * (np.abs(Pm[:, 0]) < 0.06) * (Pm[:, 1] > 0.03)
    hj = W[:, idx['head']] + W[:, idx['jaw']]
    hj_new = hj + (1 - hj) * face
    W = W * (1 - face)[:, None]
    W[:, idx['jaw']] = hj_new * ramp
    W[:, idx['head']] = hj_new * (1 - ramp)
    W /= W.sum(axis=1, keepdims=True)
    print(f'  下あご: 頂点 {int((ramp > 0.5).sum())}')
    W = prune(W)

    print('骨の基準の姿勢へ合わせる', flush=True)
    T = fit_transforms(J, names, parent, rest, md)
    Q = deform(Pw, W, T, names)

    # 尾: 切る節より後ろの頂点は、その節から先の骨だけ。前の頂点は、その節から先の骨を使わない（描画が節を縮めると、先が 1 点へ消える）
    tail_bones = [idx[f'tail_{i:02d}'] for i in range(1, 11)] + [idx['fan_l'], idx['fan_r']]
    tip_bones = [idx[f'tail_{i:02d}'] for i in range(5, 11)] + [idx['fan_l'], idx['fan_r']]
    root_bones = [b for b in range(len(names)) if b not in tip_bones]
    cut = rest[idx[CUT_BONE]]
    axis = rest[idx['tail_05']] - rest[idx['tail_04']]
    axis /= np.linalg.norm(axis)
    behind = (Q - cut) @ axis > 0
    for vs, drop, fallback in ((behind, root_bones, idx[CUT_BONE]), (~behind, tip_bones, idx['tail_04'])):
        W[np.ix_(vs, drop)] = 0
        empty = vs & (W.sum(1) < 1e-6)
        W[empty, fallback] = 1
        W[vs] /= W[vs].sum(1, keepdims=True)
    print(f'  尾: 切る節より後ろの頂点 {int(behind.sum())}')

    N = vertex_normals(Q, Fw)
    body = dict(P=Q[inv], N=N[inv], UV=UV, F=F, W=W[inv])
    write_game(OUT, rig_doc, rig_blob, body, images)
    lo, hi = body['P'].min(0), body['P'].max(0)
    print(f'{OUT.relative_to(ROOT)}: {OUT.stat().st_size / 1e6:.1f} MB・頂点 {len(body["P"])}・三角形 {len(F)}・'
          f'範囲 {lo.round(2).tolist()} 〜 {hi.round(2).tolist()}（全長 {hi[2] - lo[2]:.2f}m・高さ {hi[1]:.2f}m・幅 {hi[0] - lo[0]:.2f}m）')
    if debug:
        DEBUG.mkdir(parents=True, exist_ok=True)
        write_static(DEBUG / 'fit.glb', body['P'], body['N'], UV, F, images)
        write_static(DEBUG / 'model_m.glb', P, vertex_normals(Pw, Fw)[inv], UV, F, images)
        np.savez(DEBUG / 'stage.npz', Pw=Pw, Fw=Fw, inv=inv, W=W, Q=Q, names=np.array(names),
                 J=np.array([J.get(n, [np.nan] * 3) for n in names]), rest=rest, order=np.array(order),
                 LT=LT, s=s_v, arm_l=regions['l'], arm_r=regions['r'])


if __name__ == '__main__':
    main()
