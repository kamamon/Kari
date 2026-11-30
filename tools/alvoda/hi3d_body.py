"""アルヴォーダの体を、利用者が Hi3D で作ったモデルから作る（Kari（Claude。v0.100.0。D-210）。docs/spec.md の 40 章）。

元: art-source/monster/alvoda/hi3d/alvoda_hi3d.glb（利用者の Hi3D の出力 Hi3D-7.glb（200 万三角形・絵 8K）を、
gltfpack 0.25 の `-si 0.1 -noq` で 20 万三角形へ減らし、絵を 4096（色）・2048（金属と粗さ）の JPEG へ直したもの。骨なし・静止の姿）。
build_alvoda.py が、骨（hi3d_rig.py の位置）と動きを付けて、GLB へ書き出す。numpy・scipy・Pillow だけ（Blender は要らない）。

重みの付け方（骨の名前は build_alvoda.py の J）:
  胴・首・頭・尾 = 背骨の線へ投げた位置で、となりの 2 節を混ぜる。脚 = 付け根・ひじ・手首・足・指の線のうち、いちばん近いもの。
  胴と脚のどちらに付けるかは、「線からの近さ ÷ その所の太さ」で比べ、境目の 0.25 の幅で混ぜる。
  口 = くちびるの線より下を、あご（jaw）へ。口の角より前は、面ごとに上下へ分け、頂点を分ける（口が開く）。
       開いた口の中は、分けた縁どうしをつなぐ帯（材質 mouth。暗い赤）で埋める。
  背鰭 = 背の線より上の、銅色の薄い膜（絵の色で見分ける）を、前後のとなりの条（fin_01〜11）へ。根元は胴のまま。
  尾鰭 = 尾鰭の付け根より後ろの、中心の線から離れた膜を、上から下への向きで、条（caudal_01〜07）へ。
  目の上の飾り = brow、首の脇の青い袋 = sac、爪の先 = claw（壊した時に縮む骨。alvodaRig.ts の BREAK_SCALE）。
  最後に、となりの頂点と 4 回ならす（口の分けた所は、ならした後で上下を付け直す）。4 本まで。
"""
from pathlib import Path
import io, json, struct
import numpy as np
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
import hi3d_rig

P = Path(__file__).resolve().parent
SOURCE = P.parent.parent / 'art-source/monster/alvoda/hi3d/alvoda_hi3d.glb'
DZ = hi3d_rig.DZ
LIP_FROM = 3.98          # 口の角（鼻先を 5.09 に置いた z）。これより前は、上下を分ける
# くちびるの線の高さ（z → y。鼻先を 5.09 に置いた座標）
LIP = [(3.55, 2.10), (3.75, 2.24), (3.98, 2.37), (4.20, 2.36), (4.60, 2.34), (5.00, 2.37), (5.20, 2.38)]
# 胴の太さ（z → 背骨から皮までの、おおよその距離。鼻先を 5.09 に置いた座標）
GIRTH = [(-6.8, 0.35), (-4.4, 0.35), (-3.0, 0.40), (-2.0, 0.48), (-1.0, 0.62), (0.0, 0.70), (1.5, 0.80), (2.6, 0.95), (3.2, 0.90), (3.8, 0.70), (4.5, 0.45), (5.1, 0.30)]
LEG_R = {'upper': 0.55, 'elbow': 0.42, 'wrist': 0.34, 'palm': 0.30, 'digit': 0.22}


def read_glb(path):
    b = path.read_bytes()
    n = struct.unpack_from('<I', b, 12)[0]
    g = json.loads(b[20:20 + n])
    buf = memoryview(b)[28 + n:]

    def acc(k):
        a = g['accessors'][k]
        w = g['bufferViews'][a['bufferView']]
        c = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
        x = np.frombuffer(buf, dtype={5126: '<f4', 5123: '<u2', 5125: '<u4'}[a['componentType']], offset=w.get('byteOffset', 0) + a.get('byteOffset', 0), count=a['count'] * c)
        return x.reshape(-1, c) if c > 1 else x

    def image(i):
        w = g['bufferViews'][g['images'][i]['bufferView']]
        o = w.get('byteOffset', 0)
        return bytes(buf[o:o + w['byteLength']])
    pr = g['meshes'][0]['primitives'][0]
    mat = g['materials'][pr['material']]['pbrMetallicRoughness']
    return (acc(pr['attributes']['POSITION']).astype(np.float64), acc(pr['indices']).reshape(-1, 3).astype(np.int64),
            acc(pr['attributes']['TEXCOORD_0']).astype(np.float64), image(mat['baseColorTexture']['index']), image(mat['metallicRoughnessTexture']['index']))


def place(p):
    """届いたモデル（長さ 1）→ ゲームのモデルの座標（m）。足の裏を y = 0、鼻先を z = NOSE_Z"""
    q = p * hi3d_rig.SCALE
    q[:, 1] -= q[:, 1].min()
    q[:, 2] += hi3d_rig.NOSE_Z - q[:, 2].max()
    return q


def seg_dist(p, a, b):
    v = b - a
    t = np.clip((p - a) @ v / max(v @ v, 1e-12), 0, 1)
    return np.linalg.norm(p - a - t[:, None] * v, axis=1), t


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def build(J, rest):
    """返す: dict（材質の名前 → (位置, 面, uv, 骨, 重み)）、色の絵（JPEG のバイト）、金属と粗さの絵、測った値"""
    src_p, faces, uv, color_jpg, mr_jpg = read_glb(SOURCE)
    p = place(src_p)
    zs = p[:, 2] - DZ                      # 表を読んだ座標（鼻先 5.09）の z
    n = len(p)
    B = len(J)
    W = np.zeros((n, B))
    at = lambda name: rest[J[name]]

    # 絵の色（膜の見分け）: 銅色 = 赤が緑・青より強い
    tex = np.asarray(Image.open(io.BytesIO(color_jpg)).convert('RGB').resize((1024, 1024)), np.float64) / 255
    px = np.clip((uv[:, 0] % 1) * 1023, 0, 1023).astype(int)
    py = np.clip((uv[:, 1] % 1) * 1023, 0, 1023).astype(int)
    col = tex[py, px]
    copper = (col[:, 0] - 0.5 * (col[:, 1] + col[:, 2])) > 0.08

    # --- 背骨 ---
    chain = ['nose', 'head', 'neck', 'chest', 'body', 'pelvis'] + [f'tail_{i:02}' for i in range(1, 18)]
    best = np.full(n, np.inf)
    spine_t = np.zeros(n)
    for a, b in zip(chain[:-1], chain[1:]):
        d, t = seg_dist(p, at(a), at(b))
        m = d < best
        best[m] = d[m]
        u = smooth(t[m])
        rows = np.where(m)[0]
        W[rows] = 0
        W[rows, J[a]] = 1 - u
        W[rows, J[b]] = u
    # 頭の先: 鼻の骨は動かない（頭と同じ）。頭の中は、頭へ
    W[:, J['head']] += W[:, J['nose']]
    W[:, J['nose']] = 0
    d_spine = best
    girth = np.interp(zs, *zip(*GIRTH))

    # --- 脚 ---
    leg_w = {}
    leg_score = np.full(n, np.inf)
    leg_of = np.full(n, -1)
    legs = [(k, s) for k in ('fore', 'hind') for s in ('l', 'r')]
    for li, (k, s) in enumerate(legs):
        segs = [(f'{k}_upper_{s}', f'{k}_elbow_{s}', 'upper'), (f'{k}_elbow_{s}', f'{k}_wrist_{s}', 'elbow'), (f'{k}_wrist_{s}', f'{k}_palm_{s}', 'wrist')]
        segs += [(f'{k}_palm_{s}', f'{k}_digit_{i}_{s}', 'palm') for i in range(1, 5)] + [(f'{k}_digit_{i}_{s}', f'{k}_claw_{i}_{s}', 'digit') for i in range(1, 5)]
        lw = np.zeros((n, B))
        lb = np.full(n, np.inf)
        for a, b, kind in segs:
            d, t = seg_dist(p, at(a), at(b))
            d = d / LEG_R[kind]
            m = d < lb
            lb[m] = d[m]
            u = smooth(t[m])
            rows = np.where(m)[0]
            lw[rows] = 0
            if kind == 'digit':        # 指の先は、爪の骨へ（壊すと縮む）
                lw[rows, J[a]] = 1 - smooth((t[m] - 0.55) / 0.3)
                lw[rows, J[b]] = smooth((t[m] - 0.55) / 0.3)
            else:
                lw[rows, J[a]] = 1 - u
                lw[rows, J[b]] = u
        # 付け根: 肩（胴の中の骨）へ少し
        side = np.sign(p[:, 0]) == (1 if s == 'l' else -1)
        lb[~side] = np.inf
        m = lb < leg_score
        leg_score[m] = lb[m]
        leg_of[m] = li
        leg_w[li] = lw
    trunk_score = d_spine / girth
    # 胴か脚か: はっきりした所（まっすぐな近さ ÷ 太さで、片方が他方の半分より近い）から、皮の上を通る道のりで広げて決める。
    # まっすぐな近さだけで決めると、前脚のひじの飾り鰭（後ろへ 1m 伸びる）が後脚に、前足の内側の爪が胴に付く
    key = np.unique(np.round(p, 5), axis=0, return_inverse=True)[1].ravel()
    nw = key.max() + 1
    ed = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    a_, b_ = key[ed[:, 0]], key[ed[:, 1]]
    ok = a_ != b_
    ln = np.linalg.norm(p[ed[ok, 0]] - p[ed[ok, 1]], axis=1) + 1e-6
    G = coo_matrix((np.r_[ln, ln], (np.r_[a_[ok], b_[ok]], np.r_[b_[ok], a_[ok]])), shape=(nw, nw)).tocsr()
    first = np.zeros(nw, np.int64)
    first[key] = np.arange(n)
    ts_k, ls_k, lo_k = trunk_score[first], leg_score[first], leg_of[first]
    geo = []
    for g in range(5):
        seed = (ts_k < 0.5 * ls_k) if g == 0 else ((lo_k == g - 1) & (ls_k < 0.5 * ts_k) & (ls_k < 1.3))
        d = dijkstra(G, indices=np.where(seed)[0], min_only=True) if seed.any() else np.full(nw, np.inf)
        geo.append(d[key])
    geo = np.array(geo)                      # (5, n)
    reach = np.isfinite(geo).any(0)
    lg = np.argmin(geo[1:], 0)
    d_leg = geo[1:][lg, np.arange(n)]
    leg_of = np.where(reach & np.isfinite(d_leg), lg, leg_of)
    # 道のりで、胴の側からの遠さと、脚の側からの遠さの差（m）。0.3m の幅で混ぜる。届かない（離れた部品）は、まっすぐな近さで
    k_leg = np.where(reach, smooth((geo[0] - d_leg) / 0.3 + 0.5), smooth((trunk_score - leg_score) / 0.5 + 0.5))
    k_leg = np.nan_to_num(k_leg, nan=0.0)
    k_leg[(zs > 4.0) | (zs < -1.4) | (p[:, 1] > 2.3)] = 0
    for li in range(4):
        m = leg_of == li
        W[m] = W[m] * (1 - k_leg[m, None]) + leg_w[li][m] * k_leg[m, None]
    # 脚の付け根の近くの胴は、肩（shoulder）の骨へ少し分ける（脚を振った時に、付け根の皮が付いてくる）
    for k, s in [(k, s) for k in ('fore', 'hind') for s in ('l', 'r')]:
        d = np.linalg.norm(p - at(f'{k}_upper_{s}'), axis=1)
        f = 0.5 * (1 - smooth((d - 0.25) / 0.5)) * (1 - k_leg)
        f[np.sign(p[:, 0]) != (1 if s == 'l' else -1)] = 0
        W = W * (1 - f[:, None])
        W[:, J[f'{k}_shoulder_{s}']] += f

    def assign(mask, bone, k=1.0):
        nonlocal W
        k = np.where(mask, np.broadcast_to(k, (n,)), 0.0)
        W = W * (1 - k[:, None])
        W[:, J[bone]] += k

    # --- 背鰭 ---
    fin_z = np.array([at(f'fin_{i:02}')[2] for i in range(1, 12)])
    fin_y = np.array([at(f'fin_{i:02}')[1] for i in range(1, 12)])
    zz = p[:, 2]
    back = np.interp(zz, fin_z[::-1], fin_y[::-1])
    in_fin = (zz <= fin_z[0] + 0.2) & (zz >= fin_z[-1] - 0.35) & (np.abs(p[:, 0]) < 0.3) & (p[:, 1] > back - 0.05) & (copper | (p[:, 1] > back + 0.3))
    lift = smooth((p[:, 1] - back) / 0.35)
    ix = np.clip(np.searchsorted(-fin_z, -zz) - 1, 0, 9)
    tz = np.clip((zz - fin_z[ix]) / (fin_z[ix + 1] - fin_z[ix]), 0, 1)
    kfin = np.where(in_fin, lift, 0)
    W *= (1 - kfin[:, None])
    for i in range(11):
        W[:, J[f'fin_{i + 1:02}']] += kfin * (np.where(ix == i, 1 - tz, 0) + np.where(ix + 1 == i, tz, 0))

    # --- 尾鰭 ---
    root = at('caudal_01')
    tail_axis_y = np.interp(zz, [at(f'tail_{i:02}')[2] for i in range(17, 12, -1)], [at(f'tail_{i:02}')[1] for i in range(17, 12, -1)])
    off = p[:, 1] - tail_axis_y
    in_caudal = (zz < root[2] + 0.3) & ((np.abs(off) > 0.18) | (zz < at('tail_17')[2]))
    k_c = np.where(in_caudal, smooth((np.abs(off) - 0.15) / 0.45) * smooth((root[2] + 0.3 - zz) / 0.5), 0)
    ang = np.degrees(np.arctan2(off, -(zz - root[2]) + 1e-9))      # +90 = 真上、−90 = 真下
    ray = np.clip(((90 - ang) / 180 * 7).astype(int), 0, 6)
    W *= (1 - k_c[:, None])
    for i in range(7):
        W[:, J[f'caudal_{i + 1:02}']] += np.where(ray == i, k_c, 0)

    # --- 目の上の飾り・袋 ---
    for s, d in (('l', 1), ('r', -1)):
        side = np.sign(p[:, 0]) == d
        brow = side & copper & (zs > 3.35) & (zs < 4.4) & (p[:, 1] > 2.45) & (np.abs(p[:, 0]) > 0.2)
        assign(brow, f'brow_{s}', smooth((p[:, 1] - 2.45) / 0.2))
        c = at(f'sac_{s}')
        e = np.sqrt(((p[:, 0] - c[0]) / 0.42) ** 2 + ((p[:, 1] - c[1]) / 0.5) ** 2 + ((p[:, 2] - c[2]) / 0.34) ** 2)
        assign(side & (e < 1.25), f'sac_{s}', 1 - smooth((e - 0.85) / 0.4))

    # --- あご ---
    lip = np.interp(zs, *zip(*LIP))
    below = (p[:, 1] < lip) & (p[:, 1] > 1.45) & (np.abs(p[:, 0]) < 0.8)   # 頭の下だけ（前足の爪は、あごの前後の範囲にも入る）
    jaw_k = np.where(below, smooth((zs - 3.55) / (LIP_FROM - 3.55)), 0)
    jaw_k[~below | (zs < 3.55)] = 0
    W *= (1 - jaw_k[:, None])
    W[:, J['jaw']] += jaw_k

    # --- ならす（となりの頂点の平均へ、半分ずつ。4 回） ---
    e = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    # uv の継ぎ目で分かれた頂点も、同じ位置なら 1 つとして扱う
    key = np.unique(np.round(p, 5), axis=0, return_inverse=True)[1].ravel()
    nw = key.max() + 1
    deg = np.bincount(key[e[:, 0]], minlength=nw) + np.bincount(key[e[:, 1]], minlength=nw)
    for _ in range(4):
        Wk = np.zeros((nw, B))
        np.add.at(Wk, key, W)
        cnt = np.bincount(key, minlength=nw)[:, None]
        Wk /= np.maximum(cnt, 1)
        acc = np.zeros((nw, B))
        np.add.at(acc, key[e[:, 0]], Wk[key[e[:, 1]]])
        np.add.at(acc, key[e[:, 1]], Wk[key[e[:, 0]]])
        avg = acc / np.maximum(deg, 1)[:, None]
        Wk = 0.5 * Wk + 0.5 * avg
        W = Wk[key]

    # --- 口: 口の角より前の、くちびるの線をまたぐ面を、上下に分ける ---
    fz = zs[faces].mean(1)
    fy = p[faces][:, :, 1].mean(1)
    f_lip = np.interp(fz, *zip(*LIP))
    mouth_zone = (fz > LIP_FROM) & (np.abs(p[faces][:, :, 0]).max(1) < 0.75)
    f_jaw = mouth_zone & (fy < f_lip)
    f_head = mouth_zone & ~f_jaw
    v_jaw = np.zeros(n, bool)
    v_jaw[faces[f_jaw].ravel()] = True
    v_head = np.zeros(n, bool)
    v_head[faces[f_head].ravel()] = True
    shared = v_jaw & v_head
    # 前の頭の側: 頭だけ、あごの側: あごだけ（ならす前の境目の混ざりを消す）
    def pure(rows, bone):
        W[rows] = 0
        W[rows, J[bone]] = 1
    pure(v_head & ~shared & (zs > LIP_FROM), 'head')
    pure(v_jaw & ~shared & (zs > LIP_FROM), 'jaw')
    dup = np.where(shared)[0]
    new_index = np.full(n, -1)
    new_index[dup] = n + np.arange(len(dup))
    p2 = np.concatenate([p, p[dup]])
    uv2 = np.concatenate([uv, uv[dup]])
    W2 = np.concatenate([W, W[dup]])
    pure(dup, 'head')
    W2[:n] = W
    W2[n:] = 0
    W2[n:, J['jaw']] = 1
    faces2 = faces.copy()
    jf = faces2[f_jaw]
    jf = np.where(shared[jf], new_index[jf], jf)
    faces2[f_jaw] = jf
    # 開いた口の中の帯: 上下の境目の辺（頭の面とあごの面に挟まれた辺）ごとに、上の 2 点と下の 2 点で 2 枚
    he = np.sort(np.concatenate([faces[f_head][:, [0, 1]], faces[f_head][:, [1, 2]], faces[f_head][:, [2, 0]]]), axis=1)
    je = np.sort(np.concatenate([faces[f_jaw][:, [0, 1]], faces[f_jaw][:, [1, 2]], faces[f_jaw][:, [2, 0]]]), axis=1)
    hs = set(map(tuple, he.tolist()))
    seam = np.array([x for x in set(map(tuple, je.tolist())) if x in hs], np.int64).reshape(-1, 2)
    a, b = seam[:, 0], seam[:, 1]
    aj, bj = new_index[a], new_index[b]
    ok = (aj >= 0) & (bj >= 0)
    a, b, aj, bj = a[ok], b[ok], aj[ok], bj[ok]
    seam_h = np.stack([a, b], 1)
    seam_j = np.stack([aj, bj], 1)
    # 口の中（上あご・舌の床と舌・のどの奥・歯）。ふちは、分けた切り口の頂点そのものへ付ける（皮との間に隙間が無い）
    mp, mf, mw, mc = mouth_interior(p2, W2, seam_h, seam_j, J)
    base = len(p2)
    p2 = np.concatenate([p2, mp])
    uv2 = np.concatenate([uv2, np.zeros((len(mp), 2))])
    W2 = np.concatenate([W2, mw])
    col2 = np.ones((len(p2), 3))
    col2[base:] = mc
    strip = np.where(mf < 0, -mf - 1, mf + base)       # 負の番号 = 切り口の頂点（p2 の番号）

    # --- 4 本まで ---
    order = np.argsort(-W2, axis=1)[:, :4]
    ww = np.take_along_axis(W2, order, 1)
    ww = np.clip(ww, 0, None)
    ww /= np.maximum(ww.sum(1, keepdims=True), 1e-9)
    jj = order.astype(np.uint16)

    # --- 材質ごとに分ける ---
    fin_v = np.zeros(len(p2), bool)
    fin_v[:n] = kfin > 0.3
    cau_v = np.zeros(len(p2), bool)
    cau_v[:n] = k_c > 0.3
    face_fin = fin_v[faces2].sum(1) >= 2
    face_cau = cau_v[faces2].sum(1) >= 2
    groups = {'plate': faces2[~face_fin & ~face_cau], 'fin': faces2[face_fin], 'finblue': faces2[face_cau & ~face_fin], 'mouth': strip}
    out = {}
    for mat, f in groups.items():
        used = np.unique(f)
        remap = np.full(len(p2), -1)
        remap[used] = np.arange(len(used))
        out[mat] = (p2[used], remap[f], uv2[used], jj[used], ww[used], col2[used] if mat == 'mouth' else None)
    stats = {'triangles': int(sum(len(f) for f in groups.values())), 'vertices': int(sum(len(v[0]) for v in out.values())),
             'mouth': int(len(strip)), 'fin': int(face_fin.sum()), 'caudal': int((face_cau & ~face_fin).sum()),
             'size': np.round(p.max(0) - p.min(0), 3).tolist()}
    return out, color_jpg, mr_jpg, stats


# 口の中の色（頂点の色。線形）
FLESH = np.array([0.19, 0.040, 0.038])       # 上あご・頬の奥
GUM = np.array([0.28, 0.075, 0.068])          # ふち（歯ぐき）
FLOOR = np.array([0.24, 0.055, 0.050])       # 舌の床
TONGUE = np.array([0.38, 0.11, 0.10])       # 舌
THROAT = np.array([0.05, 0.012, 0.012])     # のどの奥
TOOTH = np.array([0.66, 0.60, 0.47])        # 歯


def mouth_interior(p2, W2, seam_h, seam_j, J):
    """開いた口の中（v0.102.0。利用者の指示 2026-12-01「口の間が黒いの不自然」）。
    上あごの丸天井（頭）・舌の床と舌（あご・舌の骨）・のどの奥（頭とあごの間で伸びる）・上下の歯（円錐）。
    閉じている時は、頭とあごの中へ隠れる（上あごは上へ、床は下へくぼむ）。ふちは、くちびるの切り口の頂点へ付ける。
    返す: 位置・面（負の番号 = 切り口の頂点 −1−i）・重み・色"""
    B = W2.shape[1]
    V, C, Wl = [], [], []

    def add(pt, col, w):
        V.append(np.asarray(pt, float))
        C.append(col)
        Wl.append(w)
        return len(V) - 1

    def wbone(name, k=1.0, other=None):
        w = np.zeros(B)
        w[J[name]] = k
        if other:
            w[J[other]] += 1 - k
        return w
    hv = np.unique(seam_h)
    hp = p2[hv]
    z0, z1 = hp[:, 2].min(), hp[:, 2].max()
    zs = np.linspace(z0 + 0.03, z1 - 0.06, 14)
    half, ys = [], []
    for z in zs:
        m = hp[np.abs(hp[:, 2] - z) < 0.05]
        half.append(np.abs(m[:, 0]).max() * 0.92 if len(m) >= 2 else np.nan)
        ys.append(np.median(m[:, 1]) if len(m) else np.nan)
    half, ys = np.array(half), np.array(ys)
    ok = ~np.isnan(half)
    half = np.interp(zs, zs[ok], half[ok])
    ys = np.interp(zs, zs[ok], ys[ok])
    us = np.linspace(-1, 1, 13)
    grid = {}
    for side in ('h', 'j'):
        rows = []
        for i, z in enumerate(zs):
            front = np.clip((z1 - z) / 0.35, 0.3, 1)            # 口先は浅い
            back = 0.45 + 0.55 * i / (len(zs) - 1)               # 奥ほど暗い
            row = []
            for u in us:
                if side == 'h':
                    d = (1 - u * u) * 0.16 * front
                    pt = (u * half[i], ys[i] + 0.012 + d, z)
                    col = (GUM if abs(u) > 0.82 else FLESH) * back
                    w = wbone('head')
                else:
                    d = (1 - u * u) * 0.10 * front
                    tongue = max(0, 1 - (u / 0.55) ** 2) * front
                    pt = (u * half[i] * 0.97, ys[i] - 0.012 - d + 0.075 * tongue, z)
                    col = (GUM if abs(u) > 0.82 else FLOOR * (1 - tongue) + TONGUE * tongue) * back
                    w = wbone('tongue', 0.7, 'jaw') if tongue > 0.3 and z < z1 - 0.15 else wbone('jaw')
                row.append(add(pt, col, w))
            rows.append(row)
        grid[side] = rows
    T = []
    for side in ('h', 'j'):
        g = grid[side]
        for r0, r1 in zip(g[:-1], g[1:]):
            for k in range(len(us) - 1):
                T += [(r0[k], r1[k], r1[k + 1]), (r0[k], r1[k + 1], r0[k + 1])]
    # のどの奥: 上あごの最後の列と、床の最後の列（口の角の側）を、後ろへ下がりながら暗くなる 3 列でつなぐ（頭とあごの間で伸びる）
    rows = [grid['h'][0]]
    for t in (0.33, 0.66):
        row = []
        for k, u in enumerate(us):
            a_, b_ = V[grid['h'][0][k]], V[grid['j'][0][k]]
            pt = a_ * (1 - t) + b_ * t
            pt = pt + np.array([0, 0, -0.18 * (1 - u * u)])
            row.append(add(pt, THROAT, wbone('head', 1 - t, 'jaw')))
        rows.append(row)
    rows.append(grid['j'][0])
    for r0, r1 in zip(rows[:-1], rows[1:]):
        for k in range(len(us) - 1):
            T += [(r0[k], r1[k], r1[k + 1]), (r0[k], r1[k + 1], r0[k + 1])]
    # ふち: 切り口の辺ごとに、その z に近い列の、同じ側の端の点へ三角形（並べた辺の間で受け持ちが変わる所も埋める）
    for side, seam in (('h', seam_h), ('j', seam_j)):
        g = grid[side]
        for sx in (1, -1):
            es = [e for e in seam.tolist() if np.sign(p2[e[0], 0] + p2[e[1], 0]) == sx]
            es.sort(key=lambda e: p2[e[0], 2] + p2[e[1], 2])
            col = len(us) - 1 if sx > 0 else 0
            last = None
            for a, b in es:
                zm = (p2[a, 2] + p2[b, 2]) / 2
                gv = g[int(np.argmin(np.abs(zs - zm)))][col]
                T.append((-1 - a, -1 - b, gv))
                if last is not None and last[1] != gv:
                    T.append((last[0], last[1], gv))
                last = (-1 - b, gv)
        # 口の先: 前の列の左右の端の間は、真ん中の切り口の点へ扇
        tip = [e for e in seam.tolist() if abs(p2[e[0], 0] + p2[e[1], 0]) < 0.12 and (p2[e[0], 2] + p2[e[1], 2]) / 2 > zs[-1]]
        front = g[-1]
        for a, b in tip:
            ka = int(np.argmin(np.abs(us * half[-1] - p2[a, 0])))
            kb = int(np.argmin(np.abs(us * half[-1] - p2[b, 0])))
            T.append((-1 - a, -1 - b, front[kb]))
            if ka != kb:
                T.append((-1 - a, front[kb], front[ka]))
        # 前の列そのものを、真ん中の点でふさぐ
        mid = add(((V[front[0]] + V[front[-1]]) / 2) + np.array([0, 0, 0.03]), GUM, wbone('head' if side == 'h' else 'jaw'))
        for k in range(len(us) - 1):
            T.append((front[k], front[k + 1], mid))
    # 歯: 上は頭、下はあご。ふちから少し内側に、向かい合って生える円錐
    for side, sgn, bone in (('h', -1, 'head'), ('j', 1, 'jaw')):
        for sx in (1, -1):
            for i, z in enumerate(np.arange(zs[1], zs[-1] - 0.02, 0.12)):
                r = int(np.argmin(np.abs(zs - z)))
                x = sx * (half[r] - 0.05)
                y = ys[r] + (0.02 if side == 'h' else -0.02)
                ln = (0.10 + 0.07 * np.sin(i * 1.7 + (0.5 if side == 'j' else 0)) ** 2) * (0.8 + 0.2 * (z - zs[0]) / (zs[-1] - zs[0]))
                rad = 0.032
                base_i = [add((x + rad * np.cos(t), y, z + rad * np.sin(t)), TOOTH * 0.8, wbone(bone)) for t in np.linspace(0, 2 * np.pi, 7)[:-1]]
                tipv = add((x - sx * 0.015, y + sgn * ln, z + 0.01), TOOTH, wbone(bone))
                for k in range(6):
                    T.append((base_i[k], base_i[(k + 1) % 6], tipv))
    return np.array(V), np.array(T, np.int64), np.array(Wl), np.array(C)


def welded_normals(p, f):
    """位置が同じ頂点（uv の継ぎ目で分かれたもの）を 1 つとして、なめらかな法線を作る"""
    key = np.unique(np.round(p, 5), axis=0, return_inverse=True)[1].ravel()
    tri = p[f]
    cr = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    acc = np.zeros((key.max() + 1, 3))
    for k in range(3):
        np.add.at(acc, key[f[:, k]], cr)
    nrm = acc[key]
    return nrm / np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
