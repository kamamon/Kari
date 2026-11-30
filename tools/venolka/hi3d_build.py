#!/usr/bin/env python3
"""ヴェノルカの Hi3D モデル（利用者が Hi3D で作った、骨の無い静止モデル）を、これまでの体の骨 111 本・56 の動きへ付けて、ゲームが読む GLB を作る。

  入力: art-source/monster/venolka/hi3d/venolka_hi3d_review.glb（利用者がチャットへ添付した Hi3D-4.glb を 24 万三角形・絵 2048 px へ減らしたもの。SHA-256 を照合する）
        tools/venolka/hi3d_fit.json（これまでの体を、Hi3D のモデルの姿勢へ動かす骨ごとの回転と大きさ。tools/venolka/hi3d_fit.py の出力）
        public/assets/models/monsters/venolka_game.glb（これまでの体の軽い版。骨・逆バインド・動き・皮の重みを写す元。npm run venolka:build の前半が作る）
  出力: public/assets/models/monsters/venolka_hi3d.glb（リポジトリに入れない。npm run venolka:build の後半 = tools/venolka/ensure.mjs）

やること（numpy・scipy・Pillow だけ）:
  1. これまでの体を、hi3d_fit.json の姿勢へ動かす（骨ごとの回転と、骨の組ごとの大きさ）。Hi3D のモデルと重なる
  2. Hi3D の頂点ごとに、重なった、これまでの体の近い頂点 16 個の重みを写す（向きの合う面を重く）。
     左右の翼・尾・それ以外の 4 つに分け、同じ組の中からだけ写す（尾の羽が、すぐ横の翼に付かない）。
     尾は、写さずに、尾の骨の線へ下ろした所の節の重みにする（Hi3D の尾羽は、これまでの尾扇より長い）。尾 10〜12 節の外側の羽は、その側の尾扇の骨
  3. 皮の上で 4 回ならし、重い 4 つの骨に絞る
  4. 重なった姿勢 → 骨の基準の姿勢へ戻す（重みで混ぜた骨の動きの逆。混ぜる重みは 3 乗で鋭くして、曲がった尾の付け根が潰れないように）
  5. これまでの体の GLB の節・骨・逆バインド・56 の動きを、そのまま写し、体の形だけを差し替えて書き出す

骨の名前・数・並び・基準の位置・動きは変えない（技・当たり・追従の表は、これまでの体のまま）。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import struct
import sys

import numpy as np
from scipy import sparse
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / 'art-source/monster/venolka/hi3d/venolka_hi3d_review.glb'
SRC_SHA = 'ba484d6658a270981095708bfe0b73ec4eb08b65e406b3a9416d4c262522ae16'
FIT = ROOT / 'tools/venolka/hi3d_fit.json'
BASE = ROOT / 'public/assets/models/monsters/venolka_game.glb'
OUT = ROOT / 'public/assets/models/monsters/venolka_hi3d.glb'

K = 16                 # 写す近い頂点の数
SMOOTH = 4             # 皮の上でならす回数
SHARP = 3.0            # 基準の姿勢へ戻す時の、重みの鋭さ
GROUP_RADIUS = {1: 0.35, 2: 0.35, 3: 0.7}  # 翼（左・右）・尾の骨の太さ（Hi3D の頂点を組に分ける時の目安。m）
BODY_RADIUS = 0.9
SKIP_MATERIALS = ('mouth', 'eye', 'pupil')  # 写す元にしない、これまでの体の材質（口の中・目）


# ---------------------------------------------------------------- GLB の読み書き
def read_glb(path: pathlib.Path):
    raw = path.read_bytes()
    magic, version, total = struct.unpack_from('<4sII', raw)
    assert (magic, version, total) == (b'glTF', 2, len(raw)), f'GLB ではない: {path}'
    n = struct.unpack_from('<I', raw, 12)[0]
    return raw, json.loads(raw[20:20 + n]), memoryview(raw)[28 + n:]


def accessor(doc, blob, i):
    a = doc['accessors'][i]
    v = doc['bufferViews'][a['bufferView']]
    dt = {5126: '<f4', 5125: '<u4', 5123: '<u2', 5121: 'u1'}[a['componentType']]
    k = {'MAT4': 16, 'VEC4': 4, 'VEC3': 3, 'VEC2': 2, 'SCALAR': 1}[a['type']]
    x = np.frombuffer(blob, dt, a['count'] * k, v.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, k).copy()
    if a.get('normalized') and a['componentType'] == 5121:
        x = x.astype(np.float64) / 255
    return x


def image_bytes(doc, blob, i):
    v = doc['bufferViews'][doc['images'][i]['bufferView']]
    o = v.get('byteOffset', 0)
    return bytes(blob[o:o + v['byteLength']])


def vertex_normals(P, F):
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    N = np.zeros_like(P)
    for k in range(3):
        np.add.at(N, F[:, k], n)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


# ---------------------------------------------------------------- これまでの体（骨と皮）
class Rig:
    def __init__(self, path: pathlib.Path):
        _, doc, blob = read_glb(path)
        self.doc, self.blob = doc, blob
        skin = doc['skins'][0]
        self.joints = skin['joints']
        self.names = [doc['nodes'][k]['name'] for k in self.joints]
        self.idx = {n: i for i, n in enumerate(self.names)}
        node2j = {nd: i for i, nd in enumerate(self.joints)}
        self.parent = [-1] * len(self.joints)
        for nd, x in enumerate(doc['nodes']):
            for ch in x.get('children', []):
                if ch in node2j and nd in node2j:
                    self.parent[node2j[ch]] = node2j[nd]
        for k in self.joints:  # 基準の姿勢は、移動だけ（回転・大きさなし）
            assert 'rotation' not in doc['nodes'][k] and 'scale' not in doc['nodes'][k]
        self.local = np.array([doc['nodes'][k].get('translation', [0, 0, 0]) for k in self.joints], float)
        self.order, seen = [], set()

        def visit(i):
            if i in seen:
                return
            if self.parent[i] >= 0:
                visit(self.parent[i])
            seen.add(i)
            self.order.append(i)
        for i in range(len(self.joints)):
            visit(i)
        self.rest = np.zeros((len(self.joints), 3))
        for i in self.order:
            self.rest[i] = self.local[i] + (self.rest[self.parent[i]] if self.parent[i] >= 0 else 0)
        P, N, W, J, M = [], [], [], [], []
        for pr in doc['meshes'][0]['primitives']:
            a = pr['attributes']
            p = accessor(doc, blob, a['POSITION']).astype(float)
            P.append(p)
            N.append(accessor(doc, blob, a['NORMAL']).astype(float))
            W.append(accessor(doc, blob, a['WEIGHTS_0']).astype(float))
            J.append(accessor(doc, blob, a['JOINTS_0']).astype(int))
            M.append(np.full(len(p), doc['materials'][pr['material']]['name'], dtype=object))
        self.P, self.N, self.W, self.J, self.mat = map(np.concatenate, (P, N, W, J, M))

    def pose(self, fit):
        """hi3d_fit.json の姿勢: 骨ごとに x_姿勢 = A (x_基準 − 骨の基準の位置) + T"""
        n = len(self.names)
        rv = np.zeros((n, 3))
        rv[0] = fit['root']
        for name, v in fit['joints'].items():
            rv[self.idx[name]] = v
        k = np.ones(n)
        for group, v in fit['scales'].items():
            for name in group.split(','):
                k[self.idx[name]] = v
        R = Rotation.from_rotvec(rv).as_matrix() * k[:, None, None]
        A, T = np.zeros((n, 3, 3)), np.zeros((n, 3))
        for i in self.order:
            p = self.parent[i]
            if p < 0:
                A[i], T[i] = R[i], self.local[i]
            else:
                A[i], T[i] = A[p] @ R[i], T[p] + A[p] @ self.local[i]
        return A, T

    def skin(self, A, T, P, W, J):
        out = np.zeros_like(P)
        for c in range(4):
            j = J[:, c]
            out += W[:, c:c + 1] * (np.einsum('nij,nj->ni', A[j], P - self.rest[j]) + T[j])
        return out


def group_of(name: str) -> int:
    """0 = 胴・頭・脚、1 = 左の翼、2 = 右の翼、3 = 尾、4 = 小さな腕（Hi3D のモデルには無い）"""
    if name.startswith('wing_'):
        return 1 if name.endswith('_l') else 2
    if name.startswith('tail'):
        return 3
    if name.startswith(('arm_', 'hand')):
        return 4
    return 0


def seg_dist(X, a, b):
    ab = b - a
    t = np.clip(((X - a) @ ab) / max(float(ab @ ab), 1e-12), 0, 1)
    return np.linalg.norm(X - (a + t[:, None] * ab), axis=1), t


# ---------------------------------------------------------------- 本体
def build():
    raw, sdoc, sblob = read_glb(SRC)
    sha = hashlib.sha256(raw).hexdigest()
    if sha != SRC_SHA:
        raise SystemExit(f'元のモデルのハッシュが違う: {sha}')
    pr = sdoc['meshes'][0]['primitives'][0]
    P0 = accessor(sdoc, sblob, pr['attributes']['POSITION']).astype(np.float64)
    UV = accessor(sdoc, sblob, pr['attributes']['TEXCOORD_0']).astype(np.float64)
    F = accessor(sdoc, sblob, pr['indices']).reshape(-1, 3).astype(np.int64)
    color, mr = image_bytes(sdoc, sblob, 0), image_bytes(sdoc, sblob, 1)
    fit = json.loads(FIT.read_text())
    rig = Rig(BASE)
    names = rig.names
    nj = len(names)
    assert nj == 111
    A, T = rig.pose(fit)

    # Hi3D のモデル（絵の継ぎ目で分かれた頂点はまとめる）を、ゲームの座標へ
    key = np.round(P0 / 1e-7).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.reshape(-1)
    H = P0[first]
    V = H * fit['s'] + np.array(fit['t'])
    FW = inv[F]
    nv = len(V)
    VN = vertex_normals(V, FW)

    # 重なった、これまでの体
    src = ~np.isin(rig.mat, SKIP_MATERIALS)
    Q = rig.skin(A, T, rig.P[src], rig.W[src], rig.J[src])
    Jq, Wq = rig.J[src], rig.W[src]
    Nq = np.einsum('nij,nj->ni', A[Jq[:, 0]], rig.N[src])
    Nq /= np.linalg.norm(Nq, axis=1, keepdims=True)
    G = np.array([group_of(n) for n in names])
    qg = G[Jq[:, 0]]

    # Hi3D の頂点を組に分ける: 重なった骨（翼・尾）の線までの近さ ÷ 骨の太さ。胴・頭・脚の骨の方が近ければ 0
    best, lab = np.full(nv, np.inf), np.zeros(nv, int)
    for j in range(nj):
        p = rig.parent[j]
        if p > 0 and G[j] in GROUP_RADIUS:
            d, _ = seg_dist(V, T[p], T[j])
            d /= GROUP_RADIUS[G[j]]
            m = d < best
            best[m], lab[m] = d[m], G[j]
    body = np.full(nv, np.inf)
    for j in range(nj):
        p = rig.parent[j]
        if p > 0 and G[j] == 0:
            body = np.minimum(body, seg_dist(V, T[p], T[j])[0] / BODY_RADIUS)
    lab[body < best] = 0
    # 尾は、モデルの座標で腰より後ろ（翼の先は z −0.07 まで）。腰より前は尾にしない
    lab[(H[:, 2] < -0.10) & (np.abs(H[:, 0]) < 0.38)] = 3
    lab[(lab == 3) & (H[:, 2] > -0.02)] = 0

    # 重みを写す（同じ組の中から）
    ii, dist = np.zeros((nv, K), int), np.zeros((nv, K))
    for g in (0, 1, 2, 3):
        m = lab == g
        if not m.any():
            continue
        pool = np.where(qg == g)[0]
        d, i2 = cKDTree(Q[pool]).query(V[m], K)
        dist[m], ii[m] = d, pool[i2]
    facing = np.einsum('nkj,nj->nk', Nq[ii], VN)
    w = 1 / (dist + 0.03) ** 2 * np.clip(0.35 + 0.65 * facing, 0.05, 1)
    Wd = np.zeros((nv, nj))
    rows = np.repeat(np.arange(nv), K)
    for c in range(4):
        np.add.at(Wd, (rows, Jq[ii.ravel(), c]), (w * Wq[ii, c]).ravel())

    # 尾: 重なった尾の骨の線（腰 → 尾 1〜14 節 → 先）へ下ろした所の節
    chain = [rig.idx['pelvis']] + [rig.idx[f'tail_{i:02d}'] for i in range(1, 15)]
    pts = np.array([T[j] for j in chain] + [T[chain[-1]] + A[chain[-1]] @ np.array([0, 0, -0.45])])
    tm = np.where(lab == 3)[0]
    X = V[tm]
    bd, bu, off = np.full(len(tm), np.inf), np.zeros(len(tm)), np.zeros((len(tm), 3))
    for i in range(len(pts) - 1):
        d, t = seg_dist(X, pts[i], pts[i + 1])
        m = d < bd
        bd[m], bu[m] = d[m], i + t[m]
        off[m] = (X - (pts[i] + t[:, None] * (pts[i + 1] - pts[i])))[m]
    seg = np.minimum(np.floor(bu).astype(int), len(chain) - 1)
    frac = bu - np.floor(bu)
    own = np.array(chain)[seg]
    nxt = np.array(chain)[np.minimum(seg + 1, len(chain) - 1)]
    blend = np.clip(frac - 0.5, 0, 0.5)
    Wd[tm] = 0
    np.add.at(Wd, (tm, own), 1 - blend)
    np.add.at(Wd, (tm, nxt), blend)
    lat = np.einsum('nij,j->ni', A[own], np.array([1.0, 0, 0]))
    lat /= np.linalg.norm(lat, axis=1, keepdims=True)
    side = np.where((off * lat).sum(1) >= 0, 'l', 'r')
    radial = bd / np.mean([np.linalg.norm(A[j][:, 0]) for j in chain[1:]])
    for k, ti in ((1, 10), (2, 11), (3, 12)):  # 尾扇の骨（尾 10・11・12 節に付く）。壊すと縮む（src/render/venolkaRig.ts）
        m = (seg >= ti) & (radial > 0.30)
        if k < 3:
            m &= seg < ti + 1
        for sd in 'lr':
            mm = tm[m & (side == sd)]
            Wd[mm] = 0
            Wd[mm, rig.idx[f'tail_fan_{k}_{sd}']] = 1
    Wd /= Wd.sum(1, keepdims=True)

    # 皮の上でならす
    e = np.concatenate([FW[:, [0, 1]], FW[:, [1, 2]], FW[:, [2, 0]]])
    adj = sparse.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(nv, nv))
    adj = ((adj + adj.T) > 0).astype(float).tocsr()
    deg = np.asarray(adj.sum(1)).ravel()
    Dinv = sparse.diags(1 / np.maximum(deg, 1))
    Ws = sparse.csr_matrix(Wd)
    for _ in range(SMOOTH):
        Ws = 0.5 * Ws + 0.5 * (Dinv @ (adj @ Ws))
    Wd = np.asarray(Ws.todense())
    top = np.argsort(-Wd, 1, kind='stable')[:, :4]
    tw = np.take_along_axis(Wd, top, 1)
    tw /= tw.sum(1, keepdims=True)

    # 骨の基準の姿勢へ戻す: x_姿勢 = M x_基準 + c（M・c は、鋭くした重みで混ぜた骨の動き）
    sw = tw ** SHARP
    sw /= sw.sum(1, keepdims=True)
    M = np.einsum('nk,nkij->nij', sw, A[top])
    c = np.einsum('nk,nki->ni', sw, T[top] - np.einsum('nkij,nkj->nki', A[top], rig.rest[top]))
    XB = np.linalg.solve(M, (V - c)[..., None])[..., 0]

    # 1/255 の重みへ（合計 255）
    q = np.round(tw * 255).astype(np.int32)
    q[np.arange(nv), np.argmax(tw, 1)] += 255 - q.sum(1)
    n = write(XB[inv], F, UV, top[inv].astype(np.uint8), q[inv].astype(np.uint8), color, mr, rig)
    lo, hi = XB.min(0), XB.max(0)
    print(f'venolka_hi3d.glb: {len(F)} 三角形・頂点 {len(inv)}・骨 {nj}・動き {len(rig.doc["animations"])}・{n / 1e6:.1f}MB'
          f'・全長 {hi[2] - lo[2]:.2f}m（口先 {hi[2]:+.2f}）・全高 {hi[1]:.2f}m・全幅 {hi[0] - lo[0]:.2f}m', flush=True)


def write(XB, F, UV, J, W, color, mr, rig: Rig):
    g, bin_ = rig.doc, rig.blob
    blob, views, accs = bytearray(), [], []

    def pad():
        blob.extend(b'\0' * ((-len(blob)) % 4))

    def add_raw(raw, target=None):
        pad()
        v = {'buffer': 0, 'byteOffset': len(blob), 'byteLength': len(raw)}
        blob.extend(raw)
        if target:
            v['target'] = target
        views.append(v)
        return len(views) - 1

    def copy_acc(i):
        a = dict(g['accessors'][i])
        v = g['bufferViews'][a['bufferView']]
        o = v.get('byteOffset', 0)
        a.pop('byteOffset', None)
        a['bufferView'] = add_raw(bytes(bin_[o + g['accessors'][i].get('byteOffset', 0):o + v['byteLength']]))
        accs.append(a)
        return len(accs) - 1

    def add(arr, target, comp, typ, minmax=False, norm=False):
        a = np.ascontiguousarray(arr)
        acc = {'bufferView': add_raw(a.tobytes(), target), 'componentType': comp, 'count': len(a), 'type': typ}
        if minmax:
            acc['min'] = a.min(0).tolist()
            acc['max'] = a.max(0).tolist()
        if norm:
            acc['normalized'] = True
        accs.append(acc)
        return len(accs) - 1

    skin = dict(g['skins'][0])
    skin['inverseBindMatrices'] = copy_acc(skin['inverseBindMatrices'])
    anims = [dict(an, samplers=[dict(s, input=copy_acc(s['input']), output=copy_acc(s['output'])) for s in an['samplers']]) for an in g['animations']]
    N = vertex_normals(XB, F)
    ip = add(XB.astype(np.float32), 34962, 5126, 'VEC3', True)
    inn = add(N.astype(np.float32), 34962, 5126, 'VEC3')
    iu = add(UV.astype(np.float32), 34962, 5126, 'VEC2')
    ij = add(J, 34962, 5121, 'VEC4')
    iw = add(W, 34962, 5121, 'VEC4', norm=True)
    ii = add(F.astype(np.uint32).reshape(-1), 34963, 5125, 'SCALAR')
    imgs = [{'bufferView': add_raw(b), 'mimeType': 'image/jpeg'} for b in (color, mr)]
    nodes = [dict(x) for x in g['nodes']]
    mesh_node = [i for i, x in enumerate(nodes) if 'mesh' in x]
    assert len(mesh_node) == 1
    nodes[mesh_node[0]].update(mesh=0, name='venolka_hi3d')
    doc = {
        'asset': {'version': '2.0', 'generator': 'Kari tools/venolka/hi3d_build.py'},
        'scene': 0, 'scenes': g['scenes'], 'nodes': nodes,
        'meshes': [{'name': 'venolka_hi3d', 'primitives': [{'attributes': {'POSITION': ip, 'NORMAL': inn, 'TEXCOORD_0': iu, 'JOINTS_0': ij, 'WEIGHTS_0': iw}, 'indices': ii, 'material': 0}]}],
        'materials': [{'name': 'venolka_hi3d', 'doubleSided': True, 'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicRoughnessTexture': {'index': 1}, 'metallicFactor': 0.25, 'roughnessFactor': 1.0}}],
        'textures': [{'source': 0, 'sampler': 0}, {'source': 1, 'sampler': 0}],
        'samplers': [{'magFilter': 9729, 'minFilter': 9987, 'wrapS': 33071, 'wrapT': 33071}],
        'images': imgs, 'skins': [skin], 'animations': anims, 'accessors': accs, 'bufferViews': views,
        'buffers': [{'byteLength': 0}],
        'extras': {'monsterId': 'monster.venolka', 'body': 'hi3d', 'sourceSha256': SRC_SHA},
    }
    pad()
    doc['buffers'][0]['byteLength'] = len(blob)
    js = json.dumps(doc, separators=(',', ':'), ensure_ascii=False).encode()
    js += b' ' * ((-len(js)) % 4)
    out = struct.pack('<4sII', b'glTF', 2, 28 + len(js) + len(blob)) + struct.pack('<I4s', len(js), b'JSON') + js + struct.pack('<I4s', len(blob), b'BIN\0') + bytes(blob)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(out)
    return len(out)


if __name__ == '__main__':
    build()
