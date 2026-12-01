"""沼呑蛙グラボッグ（monster.grabog）の体・骨・動きを作り、GLB へ書き出す（Kari（Claude）。v0.109.0）。

体は、利用者が Hi3D で作ったモデル（art-source/monster/grabog/hi3d/grabog_hi3d.glb。骨なし・静止の姿。長さ 1 の大きさ）。
ここで、骨（下の BONES）を置き、皮の重み（weights）を付け、舌の形を足し、動き（pose）を 60Hz の鍵で書く。
numpy・scipy・Pillow だけ（Blender は要らない）。座標は Y 上・+Z 前・m。+X が体の左。

  python3 tools/grabog/build_grabog.py --out tools/out/grabog     → grabog_game.glb と manifest_game.json

骨・動きの名前と長さを変えたら、戦闘データを作り直す（npm run grabog:bake）。
"""
from pathlib import Path
import argparse, hashlib, io, json, math, struct
import numpy as np
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial.transform import Rotation as R

P = Path(__file__).resolve().parent
import sys  # noqa: E402
sys.path.insert(0, str(P.parent))
import gaitkit  # noqa: E402
ROOT = P.parent.parent
SOURCE = ROOT / 'art-source/monster/grabog/hi3d/grabog_hi3d.glb'
S = 5.5            # 届いたモデルの長さ 1 → 全長 5.5m（全幅 5.2m・全高 3.3m）
GROUND = -0.300    # 届いたモデルの、足の裏の高さ（これより下は、腹の下の小さなかけら。地面へ 0.15m 沈む）
PI = math.pi
ID = np.array([0., 0., 0., 1.])


def mp(x, y, z):
    """届いたモデルの座標（長さ 1）→ ゲームの座標（m）"""
    return np.array([x * S, (y - GROUND) * S, z * S])


# ---------------------------------------------------------------- 骨（名前, 親, 届いたモデルの座標での位置）
# 値は、モデルを横・正面・上から 0.1 の格子で撮った絵と、高さ・横の断面から読んだもの（手で決めた値）
BONES = [('root', None, (0, GROUND, 0)), ('body', 'root', (0, -.06, -.05)), ('pelvis', 'body', (0, -.06, -.27)),
         ('chest', 'body', (0, .03, .15)), ('head', 'chest', (0, .18, .24)), ('snout', 'head', (0, .22, .40)),
         ('jaw', 'head', (0, .16, .22)), ('lip', 'jaw', (0, .11, .42)),
         ('tongue_1', 'jaw', (0, .165, .28)), ('tongue_2', 'tongue_1', (0, .165, .315)), ('tongue_3', 'tongue_2', (0, .165, .35)), ('tongue_4', 'tongue_3', (0, .165, .385)),
         ('throat', 'chest', (0, -.02, .30))]
for s, d in (('l', 1), ('r', -1)):
    BONES += [(f'fore_shoulder_{s}', 'chest', (d * .17, -.02, .20)), (f'fore_elbow_{s}', f'fore_shoulder_{s}', (d * .27, -.10, .25)),
              (f'fore_wrist_{s}', f'fore_elbow_{s}', (d * .27, -.23, .31)), (f'fore_hand_{s}', f'fore_wrist_{s}', (d * .27, -.285, .37)),
              (f'fore_tip_{s}', f'fore_hand_{s}', (d * .27, -.29, .46)),
              (f'hind_hip_{s}', 'pelvis', (d * .15, -.06, -.25)), (f'hind_knee_{s}', f'hind_hip_{s}', (d * .42, -.05, -.03)),
              (f'hind_ankle_{s}', f'hind_knee_{s}', (d * .37, -.22, -.19)), (f'hind_foot_{s}', f'hind_ankle_{s}', (d * .40, -.285, -.03)),
              (f'hind_tip_{s}', f'hind_foot_{s}', (d * .44, -.29, .12))]
NAMES = [b[0] for b in BONES]
J = {n: i for i, n in enumerate(NAMES)}
PARENT = [J[b[1]] if b[1] else -1 for b in BONES]
rest = np.array([mp(*b[2]) for b in BONES])
rest[0] = 0
TONGUE = ['tongue_1', 'tongue_2', 'tongue_3', 'tongue_4']


def digest():
    h = hashlib.sha256()
    for f in (P / 'build_grabog.py', P.parent / 'gaitkit.py', SOURCE):
        h.update(f.name.encode()); h.update(f.read_bytes())
    return h.hexdigest()


# ---------------------------------------------------------------- 届いたモデルを読む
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
        w = g['bufferViews'][g['images'][g['textures'][i]['source']]['bufferView']]
        o = w.get('byteOffset', 0)
        return bytes(buf[o:o + w['byteLength']])
    pr = g['meshes'][0]['primitives'][0]
    mat = g['materials'][pr['material']]['pbrMetallicRoughness']
    return (acc(pr['attributes']['POSITION']).astype(np.float64), acc(pr['indices']).reshape(-1, 3).astype(np.int64),
            acc(pr['attributes']['TEXCOORD_0']).astype(np.float64), image(mat['baseColorTexture']['index']), image(mat['metallicRoughnessTexture']['index']))


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def seg_dist(p, a, b):
    v = b - a
    t = np.clip((p - a) @ v / max(v @ v, 1e-12), 0, 1)
    return np.linalg.norm(p - a - t[:, None] * v, axis=1), t


# 胴の太さ（届いたモデルの z → 背骨の線から皮までの、おおよその距離。長さ 1 の大きさ）
GIRTH = [(-.50, .12), (-.40, .22), (-.25, .30), (0, .34), (.15, .32), (.30, .26), (.40, .16), (.46, .10)]
# 脚の線の太さ（長さ 1 の大きさ）
LEG_SEGS = {'fore': [('shoulder', 'elbow', .075), ('elbow', 'wrist', .06), ('wrist', 'hand', .055), ('hand', 'tip', .06)],
            'hind': [('hip', 'knee', .12), ('knee', 'ankle', .085), ('ankle', 'foot', .065), ('foot', 'tip', .07)]}


def weights(p, faces):
    """皮の重み（4 本まで）。p は届いたモデルの座標（長さ 1）"""
    n = len(p)
    B = len(BONES)
    W = np.zeros((n, B))
    x, y, z = p.T
    at = lambda name: np.array(BONES[J[name]][2], float)
    # --- 胴: 前後の位置で、腰・胴・胸を混ぜる ---
    zs = [-.27, -.05, .15]
    bones = ['pelvis', 'body', 'chest']
    for i, b in enumerate(bones):
        lo = zs[i - 1] if i else -9
        hi = zs[i + 1] if i < 2 else 9
        w = np.where(z < zs[i], smooth((z - lo) / (zs[i] - lo)) if i else 1, 1 - smooth((z - zs[i]) / (hi - zs[i])) if i < 2 else 1)
        W[:, J[b]] = w
    W /= W.sum(1, keepdims=True)
    # --- 頭: 口の後ろより前で、目の高さより上 ---
    kh = smooth((z - .17) / .09) * smooth((y - .08) / .07) * (1 - smooth((np.abs(x) - .26) / .06))
    W *= (1 - kh[:, None]); W[:, J['head']] += kh
    # --- 鳴き袋（のどの前の、白い大きなふくらみ） ---
    e = np.sqrt((x / .24) ** 2 + ((y + .03) / .16) ** 2 + ((z - .36) / .12) ** 2)
    kt = (1 - smooth((e - .85) / .45)) * smooth((z - .2) / .06)
    W *= (1 - kt[:, None]); W[:, J['throat']] += kt
    # --- 下あご: 口の前の、くちびるの線より下（のどの上） ---
    kj = smooth((z - .21) / .05) * (1 - smooth((y - .17) / .025)) * smooth((y - .045) / .05) * (1 - smooth((np.abs(x) - .2) / .06))
    W *= (1 - kj[:, None]); W[:, J['jaw']] += kj
    # --- 脚 ---
    trunk_line = [at(n_) for n_ in ('pelvis', 'body', 'chest', 'head', 'snout')]
    d_trunk = np.full(n, np.inf)
    for a, b in zip(trunk_line[:-1], trunk_line[1:]):
        d_trunk = np.minimum(d_trunk, seg_dist(p, a, b)[0])
    d_trunk = np.minimum(d_trunk, seg_dist(p, np.array([0, -.06, -.48]), at('pelvis'))[0])
    trunk_score = d_trunk / np.interp(z, *zip(*GIRTH))
    leg_score = np.full(n, np.inf)
    leg_of = np.full(n, -1)
    leg_w = {}
    legs = [(k, s) for k in ('fore', 'hind') for s in ('l', 'r')]
    for li, (k, s) in enumerate(legs):
        lw = np.zeros((n, B))
        lb = np.full(n, np.inf)
        for a, b, r in LEG_SEGS[k]:
            na, nb = f'{k}_{a}_{s}', f'{k}_{b}_{s}'
            d, t = seg_dist(p, at(na), at(nb))
            d = d / r
            m = d < lb
            lb[m] = d[m]
            u = smooth(t[m])
            rows = np.where(m)[0]
            lw[rows] = 0
            # 指の先の骨（tip）は動かさない = 手・足の骨へ
            tgt = J[nb] if not nb.endswith(('tip_l', 'tip_r')) else J[na]
            lw[rows, J[na]] = 1 - u
            lw[rows, tgt] += u
        side = np.sign(x) == (1 if s == 'l' else -1)
        lb[~side] = np.inf
        m = lb < leg_score
        leg_score[m] = lb[m]
        leg_of[m] = li
        leg_w[li] = lw
    # 胴か脚か: はっきりした所から、皮の上を通る道のりで広げて決める（アルヴォーダの hi3d_body.py と同じ考え方）
    key = np.unique(np.round(p, 6), axis=0, return_inverse=True)[1].ravel()
    nw = key.max() + 1
    ed = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    a_, b_ = key[ed[:, 0]], key[ed[:, 1]]
    ok = a_ != b_
    ln = np.linalg.norm(p[ed[ok, 0]] - p[ed[ok, 1]], axis=1) + 1e-7
    G = coo_matrix((np.r_[ln, ln], (np.r_[a_[ok], b_[ok]], np.r_[b_[ok], a_[ok]])), shape=(nw, nw)).tocsr()
    first = np.zeros(nw, np.int64)
    first[key] = np.arange(n)
    ts_k, ls_k, lo_k = trunk_score[first], leg_score[first], leg_of[first]
    geo = []
    for g_ in range(5):
        seed = (ts_k < .45 * ls_k) & (ts_k < .9) if g_ == 0 else ((lo_k == g_ - 1) & (ls_k < .45 * ts_k) & (ls_k < 1.2))
        dd = dijkstra(G, indices=np.where(seed)[0], min_only=True) if seed.any() else np.full(nw, np.inf)
        geo.append(dd[key])
    geo = np.array(geo)
    reach = np.isfinite(geo).any(0)
    lg = np.argmin(geo[1:], 0)
    d_leg = geo[1:][lg, np.arange(n)]
    leg_of = np.where(reach & np.isfinite(d_leg), lg, leg_of)
    k_leg = np.where(reach, smooth((geo[0] - d_leg) / .05 + .5), smooth((trunk_score - leg_score) / .5 + .5))
    k_leg = np.nan_to_num(k_leg, nan=0.0)
    k_leg[(y > .12) | (leg_of < 0)] = 0
    for li in range(4):
        m = leg_of == li
        W[m] = W[m] * (1 - k_leg[m, None]) + leg_w[li][m] * k_leg[m, None]
    # --- ならす（となりの頂点の平均へ半分ずつ。4 回） ---
    e = ed
    deg = np.bincount(key[e[:, 0]], minlength=nw) + np.bincount(key[e[:, 1]], minlength=nw)
    for _ in range(4):
        Wk = np.zeros((nw, B))
        np.add.at(Wk, key, W)
        Wk /= np.maximum(np.bincount(key, minlength=nw), 1)[:, None]
        acc = np.zeros((nw, B))
        np.add.at(acc, key[e[:, 0]], Wk[key[e[:, 1]]])
        np.add.at(acc, key[e[:, 1]], Wk[key[e[:, 0]]])
        W = (.5 * Wk + .5 * acc / np.maximum(deg, 1)[:, None])[key]
    order = np.argsort(-W, axis=1)[:, :4]
    ww = np.clip(np.take_along_axis(W, order, 1), 0, None)
    ww /= np.maximum(ww.sum(1, keepdims=True), 1e-9)
    return order.astype(np.uint16), ww.astype(np.float32), {'legVertices': int((k_leg > .5).sum()), 'jawVertices': int((kj > .5).sum()), 'throatVertices': int((kt > .5).sum())}


def welded_normals(p, f):
    key = np.unique(np.round(p, 6), axis=0, return_inverse=True)[1].ravel()
    tri = p[f]
    cr = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    acc = np.zeros((key.max() + 1, 3))
    for k in range(3):
        np.add.at(acc, key[f[:, k]], cr)
    nrm = acc[key]
    return nrm / np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)


def tongue_mesh():
    """舌: 舌の骨 4 本に沿った管と、先のふくらみ。伸ばすと、骨の間が伸びる"""
    pts = [rest[J[t]] for t in TONGUE]
    nu, rings = 20, []
    radius = [.20, .19, .18, .20]
    out_p, out_j, out_w = [], [], []
    segs = 6
    for i in range(3):
        for k in range(segs + (1 if i == 2 else 0)):
            u = k / segs
            c = pts[i] * (1 - u) + pts[i + 1] * u
            r = radius[i] * (1 - u) + radius[i + 1] * u
            rings.append((c, r, (J[TONGUE[i]], J[TONGUE[i + 1]]), u))
    # 先のふくらみ（半球を 4 段）
    tip = pts[3]
    for k in range(1, 5):
        a = k / 4 * PI / 2
        rings.append((tip + np.array([0, 0, .26 * math.sin(a)]), .26 * math.cos(a) + .001, (J['tongue_4'], J['tongue_4']), 0))
    ang = np.linspace(0, 2 * PI, nu, endpoint=False)
    for c, r, (ja, jb), u in rings:
        ring = c + np.stack([np.cos(ang) * r, np.sin(ang) * r * .55, np.zeros(nu)], 1)
        out_p.append(ring)
        out_j.append(np.tile([ja, jb, 0, 0], (nu, 1)))
        out_w.append(np.tile([1 - u, u, 0, 0], (nu, 1)))
    p = np.concatenate(out_p)
    f = []
    for i in range(len(rings) - 1):
        for k in range(nu):
            a, b = i * nu + k, i * nu + (k + 1) % nu
            f += [[a, b, a + nu], [b, b + nu, a + nu]]
    f = np.array(f)
    # 根元をふさぐ
    c0 = len(p)
    p = np.concatenate([p, [pts[0]]])
    f = np.concatenate([f, [[c0, (k + 1) % nu, k] for k in range(nu)]])
    j = np.concatenate([np.concatenate(out_j), [[J['tongue_1'], 0, 0, 0]]]).astype(np.uint16)
    w = np.concatenate([np.concatenate(out_w), [[1, 0, 0, 0]]]).astype(np.float32)
    n = welded_normals(p, f)
    # 外向きにそろえる
    cen = p[f].mean(1)
    fn = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])
    axis_pt = np.clip(cen[:, 2:3], pts[0][2], tip[2])
    flip = (fn * (cen - np.concatenate([np.zeros((len(f), 1)), np.full((len(f), 1), pts[0][1]), axis_pt], 1))).sum(1) < 0
    f[flip] = f[flip][:, [0, 2, 1]]
    n = welded_normals(p, f)
    uv = np.zeros((len(p), 2))
    return p.astype(np.float32), f.astype(np.uint32), uv.astype(np.float32), j, w, n.astype(np.float32)


# ---------------------------------------------------------------- 動き
# 攻撃: 名前 → (長さ tick, 判定の区間)。区間は戦闘データ（bake_grabog.py）と同じ
ATT = {
    'bite': (136, [(40, 54)]), 'tongue': (140, [(44, 58)]), 'tongue_l': (170, [(56, 76)]), 'tongue_r': (170, [(56, 76)]),
    'slap_l': (130, [(38, 50)]), 'slap_r': (130, [(38, 50)]), 'kick': (150, [(48, 60)]),
    'hop_crush': (170, [(80, 92)]), 'leap': (240, [(126, 140)]), 'belly_flop': (200, [(94, 108)]),
    'spin': (184, [(58, 98)]), 'spit': (170, [(70, 78)]), 'croak_blast': (210, [(100, 112)]),
    'hop_rush': (266, [(52, 64), (112, 124), (172, 184)]),
}
CLIPS = {'idle': 180, 'walk': 96, 'trot': 60, 'sprint': 48, 'limp': 120, 'turn_l': 84, 'turn_r': 84, 'pivot_l': 108, 'pivot_r': 108,
         'roar': 150, 'threat': 130, 'retreat': 100, **{k: v[0] for k, v in ATT.items()},
         'flinch_body': 56, 'topple': 196, 'stun': 144, 'sleep': 180, 'trap': 180, 'paralysis': 144, 'capture': 140, 'death': 198}
# 技の移動: 名前 → (距離 m, 向き °, 動き始める tick, 止まる tick)。戦闘データ（bake_grabog.py）はここから読む（v0.116.0 から。足の運びにも使う）
MOVES = {
    'bite': (1.4, 0, 30, 46), 'slap_l': (.4, 0, 32, 44), 'slap_r': (.4, 0, 32, 44),
    'hop_crush': (8.0, 0, 56, 84), 'leap': (11.0, 0, 88, 128), 'hop_rush': (13.5, 0, 34, 176),
    'retreat': (5.0, 180, 14, 58),
}
# 技で体が進む間の足の運び（tools/gaitkit.py の travel_steps）: 名前 → (1 周の tick, 歩み方, 足を上げる高さ m)。跳ぶ間（air）は足さない
TRAVEL = {'bite': (26, 'walk', .3), 'hop_rush': (30, 'trot', .3), 'retreat': (24, 'trot', .35), 'hop_crush': (28, 'trot', .3), 'leap': (28, 'trot', .3)}
LOOP = {'idle', 'walk', 'trot', 'sprint', 'limp', 'stun', 'sleep', 'trap', 'paralysis'}
# 歩き・跳ねの 1 周で進む距離（m）。描画（src/render/grabogRig.ts の STRIDE）と同じ値
# v0.116.0（D-225）: 歩きの足の運びは tools/gaitkit.py（支えの間は足が地面で止まる）。跳ね（trot・sprint）は、地面に着いている間（着いて
# から次の踏み切りまで = 周期の 4 割）に、足が体に対して前から後ろへ下がる（地面では止まる）
HALF = {'walk': .6, 'limp': .42}
STRIDE = {**{k: round(gaitkit.stride(h, gaitkit.QUAD['walk'][1]), 3) for k, h in HALF.items()}, 'trot': 3.4, 'sprint': 4.8}
HOP_GROUND = .4
# 胴を下げてよい量（m。これより下げると、腹が地面へ沈む）
BELLY = .18
LEGS = [('fore', 'l'), ('fore', 'r'), ('hind', 'l'), ('hind', 'r')]
# 後隙の構え（低くかがんで、頭を下げる）
REC = dict(dy=-.62, pitch=.14, head=.12, jaw=.02)


def env(t, a, b, c, d):
    return float(smooth((t - a) / max(b - a, 1e-9)) * (1 - smooth((t - c) / max(d - c, 1e-9))))


def up(t, a, b):
    return float(smooth((t - a) / max(b - a, 1e-9)))


def params(name, t, D):
    """動き name の、時刻 t（tick）の構え。値は m とラジアン"""
    ph = 2 * PI * t / D
    k = dict(dy=0., dz=0., pitch=0., yaw=0., roll=0., head=0., hyaw=0., jaw=0., tongue=0., tyaw=0., tpitch=0., throat=1.)
    legs = {lg: dict(off=np.zeros(3), air=0., flat=0.) for lg in LEGS}
    breath = math.sin(2 * PI * t / 90)
    k['throat'] = 1 + .05 * breath
    k['dy'] = .02 * breath

    def gait(half, lift=.32):
        """足の運び（tools/gaitkit.py の四足の歩き）"""
        for lg, (y, z) in gaitkit.quad_offsets('walk', t / D, half, lift).items():
            legs[lg]['off'] = legs[lg]['off'] + np.array([0, y, z])

    def hop(t0, t1, height, crouch=.5, back=1.0, slam=0.):
        """t0 で跳び、t1 で着く。足は空中で体に付いていく（後脚は後ろへ伸びる）"""
        pre = env(t, t0 - 22, t0 - 6, t0 - 2, t0 + 4)
        air = up(t, t0 - 2, t0 + 4) * (1 - up(t, t1 - 3, t1 + 1))
        u = np.clip((t - t0) / max(t1 - t0, 1), 0, 1)
        land = env(t, t1 - 2, t1 + 2, t1 + 6, t1 + 22)
        k['dy'] += -crouch * pre + height * 4 * u * (1 - u) * (1 if t0 <= t <= t1 else 0) - (.35 + slam) * land
        k['pitch'] += -.18 * pre + (-.2 + .4 * u) * air * .8 + .1 * land
        for lg in LEGS:
            hind = lg[0] == 'hind'
            legs[lg]['air'] = max(legs[lg]['air'], air)
            legs[lg]['off'] = legs[lg]['off'] + air * np.array([0, -.15 if hind else -.1, -.3 * back if hind else .5])  # 後脚は畳んだまま少し後ろへ（皮が体とつながっていて、伸ばすと伸び切る）
            legs[lg]['flat'] = max(legs[lg]['flat'], air * (1 if hind else .4))
        return air

    if name in ('walk', 'limp', 'turn_l', 'turn_r', 'pivot_l', 'pivot_r'):
        amt = {'walk': 1., 'limp': .7, 'turn_l': .7, 'turn_r': .7, 'pivot_l': .8, 'pivot_r': .8}[name]
        gait(HALF.get(name, .4), .32 * amt)
        k['roll'] = .05 * math.sin(ph) * amt
        k['yaw'] = .06 * math.sin(ph) * amt
        k['dy'] += .06 * abs(math.sin(ph * 2)) * amt
        if name == 'limp':
            dip = max(0., math.sin(ph + PI * .7))
            k['dy'] -= .18 + .12 * dip
            k['roll'] -= .08 * dip
            k['head'] = .12 + .05 * dip
    if name in ('trot', 'sprint'):
        hop(D * .25, D * .85, 1.0 if name == 'trot' else 1.5, crouch=.3, back=.9 if name == 'trot' else 1.3)
        # 足は、地面に着いている間（.85 → 1 → .25）は前の端から後ろの端へ下がり（地面では止まる）、跳んでいる間に前へ戻る（v0.116.0）
        L = STRIDE[name] * HOP_GROUND
        u = (t / D - .85) % 1
        z = L / 2 - L * u / HOP_GROUND if u < HOP_GROUND else -L / 2 + L * smooth((u - HOP_GROUND) / (1 - HOP_GROUND))
        for lg in LEGS:
            legs[lg]['off'] = legs[lg]['off'] + np.array([0, 0, z])
        # 跳ねの周期の端（着いた後）は、次の踏み切りへつながる
        k['dy'] -= .25 * env(t, 0, 2, 4, D * .2)
    if name == 'roar':
        v = env(t, 0, 30, 118, 146)
        k['dy'] += .45 * v; k['pitch'] -= .26 * v; k['head'] -= .2 * v; k['jaw'] = .75 * v
        k['throat'] = 1 + .7 * v * (.75 + .25 * math.sin(t * .55))
        legs[('fore', 'l')]['off'] = legs[('fore', 'l')]['off'] + np.array([0, .3, .1]) * env(t, 10, 24, 34, 46)
        legs[('fore', 'r')]['off'] = legs[('fore', 'r')]['off'] + np.array([0, .3, .1]) * env(t, 10, 24, 34, 46)
    if name == 'threat':
        v = env(t, 0, 24, 100, 126)
        k['dy'] += .3 * v; k['throat'] = 1 + .45 * v; k['jaw'] = .3 * v
        for i, s in enumerate('lr'):
            st = env(t, 20 + 30 * i, 30 + 30 * i, 38 + 30 * i, 46 + 30 * i)
            legs[('fore', s)]['off'] = legs[('fore', s)]['off'] + np.array([0, .55, .25]) * st
            k['roll'] += (.08 if s == 'r' else -.08) * st
    if name == 'retreat':
        hop(14, 58, 1.3, crouch=.4, back=.6)
        k['pitch'] -= .12 * env(t, 10, 20, 50, 62)
    if name in ATT:
        wins = ATT[name][1]
        s0, e1 = wins[0][0], wins[-1][1]
        if name == 'bite':
            prep = env(t, 0, 16, 28, 38)
            k['dz'] += -.35 * prep; k['head'] -= .25 * prep; k['dy'] += .15 * prep
            v = env(t, 30, 40, 54, 70)
            k['dz'] += 1.1 * v; k['dy'] -= .2 * v; k['pitch'] += .16 * v; k['head'] += .1 * v
            k['jaw'] = .9 * env(t, 20, 34, 40, 46) - .1 * env(t, 44, 48, 60, 72)
            for lg in LEGS:
                if lg[0] == 'fore': legs[lg]['off'] = legs[lg]['off'] + np.array([0, .25, .7]) * env(t, 34, 42, 50, 62)
        elif name == 'tongue' or name.startswith('tongue_'):
            side = 0 if name == 'tongue' else (1 if name.endswith('_l') else -1)
            prep = env(t, 0, 18, s0 - 10, s0)
            k['head'] -= .18 * prep; k['throat'] = 1 + .25 * prep; k['jaw'] = .35 * prep
            if side == 0:
                ext = up(t, 36, 44) * (1 - up(t, 58, 72))
                k['tongue'] = 9.0 * ext
                k['jaw'] = max(k['jaw'], .7 * ext)
                k['dz'] += .3 * ext
            else:
                ext = up(t, 46, 56) * (1 - up(t, 76, 92))
                k['tongue'] = 7.6 * ext
                k['jaw'] = max(k['jaw'], .7 * ext)
                sweep = up(t, 56, 76)
                k['tyaw'] = side * (-.45 + 1.85 * sweep)
                k['yaw'] = side * (-.15 + .35 * sweep) * ext
                k['hyaw'] = side * (-.1 + .25 * sweep) * ext
        elif name.startswith('slap_'):
            s = name[-1]
            d = 1 if s == 'l' else -1
            raise_ = env(t, 6, 26, 32, 40)
            sw = env(t, 32, 42, 50, 70)
            k['roll'] += -d * .24 * raise_ + d * .2 * sw
            k['yaw'] += d * .3 * sw
            k['dy'] += .25 * raise_
            legs[('fore', s)]['air'] = max(raise_, sw)
            legs[('fore', s)]['off'] = legs[('fore', s)]['off'] + np.array([d * .6, 1.5, .5]) * raise_ + np.array([d * 1.1, .4, .5]) * sw
        elif name == 'kick':
            prep = env(t, 0, 24, 40, 48)
            v = env(t, 42, 50, 60, 76)
            k['pitch'] += .22 * prep + .34 * v; k['dy'] += -.2 * prep + .5 * v; k['dz'] += .3 * prep - .7 * v; k['head'] += .25 * v
            for s in 'lr':
                lg = ('hind', s)
                legs[lg]['air'] = v
                legs[lg]['flat'] = v
                legs[lg]['off'] = legs[lg]['off'] + np.array([0, .2, .3]) * prep + np.array([0, .25, -.45]) * v
        elif name == 'hop_crush':
            hop(58, 84, 2.2, crouch=.6, back=1.1, slam=.15)
            k['jaw'] = .4 * env(t, 56, 66, 82, 90)
        elif name == 'leap':
            hop(88, 128, 4.4, crouch=.8, back=1.5, slam=.25)
            k['throat'] = 1 + .2 * env(t, 30, 60, 80, 90)
        elif name == 'belly_flop':
            air = hop(62, 94, 3.0, crouch=.7, back=.3, slam=.3)
            k['pitch'] -= .3 * air * .5
            for lg in LEGS:
                legs[lg]['off'] = legs[lg]['off'] + air * np.array([(.7 if lg[1] == 'l' else -.7), .1, 0])
        elif name == 'spin':
            v = env(t, 40, 56, 98, 116)
            k['dy'] -= .3 * v; k['roll'] += .05 * math.sin(t * .4) * v
            for s, d in (('l', 1), ('r', -1)):
                lg = ('hind', s)
                legs[lg]['air'] = v
                legs[lg]['flat'] = v
                legs[lg]['off'] = legs[lg]['off'] + np.array([d * .8, .2, .4]) * v
        elif name == 'spit':
            prep = env(t, 16, 50, 64, 70)
            k['throat'] = 1 + .45 * prep; k['head'] -= .22 * prep; k['dy'] += .18 * prep
            v = env(t, 64, 70, 80, 96)
            k['jaw'] = max(.2 * prep, .85 * v); k['head'] += .1 * v; k['dz'] += .35 * v; k['pitch'] += .08 * v
            k['throat'] = k['throat'] * (1 - .25 * v)
        elif name == 'croak_blast':
            fill = up(t, 24, 92)
            blast = env(t, 96, 100, 112, 132)
            k['throat'] = 1 + .95 * fill * (1 - up(t, 98, 108)) + .1 * blast
            k['dy'] += .3 * env(t, 20, 60, 100, 120); k['pitch'] -= .18 * env(t, 20, 60, 98, 110)
            k['jaw'] = .25 * env(t, 30, 60, 90, 98) + 1.0 * blast
            k['head'] -= .2 * blast
        elif name == 'hop_rush':
            for i in range(3):
                hop(34 + 60 * i, 56 + 60 * i, 1.6, crouch=.4, back=1.0, slam=.05)
        # 後隙: 低くかがんで止まる（後隙の反撃の区間。bake_grabog.py が測る）
        rec = up(t, e1 + 8, e1 + 26) * (1 - up(t, D - 11, D - 1))
        for key_ in ('dy', 'dz', 'pitch', 'yaw', 'roll', 'head', 'hyaw', 'jaw', 'tongue', 'tyaw'):
            k[key_] = k[key_] * (1 - rec) + REC.get(key_, 0.) * rec
        k['throat'] = k['throat'] * (1 - rec) + rec
        for lg in LEGS:
            legs[lg]['off'] = legs[lg]['off'] * (1 - rec)
            legs[lg]['air'] *= 1 - rec
            legs[lg]['flat'] *= 1 - rec
    if name in TRAVEL:
        # 技で体が進む間、地面の足をワールドで止め、振りで次の着く所へ運ぶ（v0.116.0。D-225）。跳んでいる脚（air）には足さない
        dist, ang, m0, m1 = MOVES[name]
        sgn = -1 if ang == 180 else 1
        s_ = lambda tt: sgn * gaitkit.curve_at([[0, 0], [m0, 0], [m1, dist]], tt)
        cyc, kind, lft = TRAVEL[name]
        table, duty = gaitkit.QUAD[kind]
        for lg, (y, z) in gaitkit.travel_steps(t, s_, cyc, table, duty, lft).items():
            legs[lg]['off'] = legs[lg]['off'] + (1 - legs[lg]['air']) * np.array([0, y, z])
    if name == 'flinch_body':
        v = math.sin(PI * t / D)
        k['head'] -= .2 * v; k['roll'] += .1 * v * math.sin(ph * 2); k['dy'] -= .2 * v; k['jaw'] = .4 * v
    if name in ('topple', 'death', 'capture', 'sleep', 'stun'):
        if name == 'topple':
            v = env(t, 0, D * .2, D * .72, D * .96)
        elif name in ('sleep', 'stun'):
            v = 1.
        else:
            v = up(t, 0, D * .45)
        roll = {'topple': 1.05, 'death': .95, 'capture': .0, 'sleep': 0., 'stun': .12}[name]
        k['roll'] += roll * v
        k['dy'] -= (.55 if name in ('sleep', 'capture') else .35) * v + (.4 if name in ('topple', 'death') else 0) * v
        k['head'] += .25 * v
        k['jaw'] = (.35 if name in ('death', 'topple') else .05) * v
        if name in ('topple', 'death'):
            for lg in LEGS:
                legs[lg]['air'] = v
                kick = .25 * math.sin(t * .5 + hash(lg) % 5) * (1 if name == 'topple' else 0)
                legs[lg]['off'] = legs[lg]['off'] + v * np.array([0, .5 + kick, 0])
        if name == 'sleep':
            k['throat'] = 1 + .12 * math.sin(2 * PI * t / D)
        if name == 'stun':
            k['hyaw'] = .25 * math.sin(2 * PI * t / D * 2); k['roll'] += .06 * math.sin(2 * PI * t / D * 2)
    if name in ('trap', 'paralysis'):
        f = 8 if name == 'paralysis' else 3
        k['roll'] += .05 * math.sin(ph * f); k['head'] += .05 * math.sin(ph * f * 1.3); k['jaw'] = .2; k['dy'] -= .2
    # 腹は地面より下へ沈めない（v0.116.0。D-225。かがむ・着地・後隙の構えで、腹が地面へめり込んでいた）: 下げる量の上限。
    # 下げ切れない分は、前へ傾けて頭を下げる（後隙に頭が低く来るように）
    if name not in ('sleep', 'capture', 'death', 'topple') and k['dy'] < -BELLY:
        k['pitch'] += .35 * (-BELLY - k['dy'])
        k['dy'] = -BELLY
    return k, legs


def rot(x=0., y=0., z=0.):
    return R.from_euler('xyz', [x, y, z]).as_quat()


def mul(a, b):
    return (R.from_quat(a) * R.from_quat(b)).as_quat()


def inv(a):
    return R.from_quat(a).inv().as_quat()


def unit(v):
    return v / max(np.linalg.norm(v), 1e-12)


def align(a, b):
    a, b = unit(a), unit(b)
    v = np.cross(a, b)
    c = float(np.clip(a @ b, -1, 1))
    if np.linalg.norm(v) < 1e-9:
        return ID.copy() if c > 0 else R.from_rotvec(unit(np.cross(a, [1., 0, 0])) * PI).as_quat()
    return R.from_rotvec(unit(v) * math.acos(c)).as_quat()


LOCAL = np.array([rest[i] - (rest[PARENT[i]] if PARENT[i] >= 0 else 0) for i in range(len(BONES))])
LIMB = {'fore': ('shoulder', 'elbow', 'wrist'), 'hind': ('hip', 'knee', 'ankle')}


def pose(name, t, D):
    k, legs = params(name, t, D)
    q = np.tile(ID, (len(BONES), 1))
    tr = LOCAL.copy()

    def put(n, x=0., y=0., z=0.):
        q[J[n]] = rot(x, y, z)
    tr[J['body']] += [0, k['dy'], k['dz']]
    put('body', k['pitch'], k['yaw'], k['roll'])
    put('chest', -k['pitch'] * .15, k['yaw'] * .3)
    put('pelvis', k['pitch'] * .1)
    put('head', k['head'], k['hyaw'])
    put('jaw', k['jaw'])
    # 舌: 骨の間を伸ばす（3 つの間に等しく）。向きは根元の骨で
    ext = k['tongue']
    for i, tn in enumerate(TONGUE[1:]):
        tr[J[tn]] = LOCAL[J[tn]] + np.array([0, 0, ext / 3 / float(np.clip(.04 + ext / .6, .04, 1.))])
    q[J['tongue_1']] = rot(k['tpitch'] - k['jaw'] * (1 if ext > .1 else 0) * .8, k['tyaw'])
    sc = np.ones((len(BONES), 3))
    sc[J['throat']] = [k['throat'], k['throat'] ** 1.1, k['throat'] ** 1.2]
    # 舌は、伸ばしていない時は口の奥へ縮める（見えない）。伸ばし始めに大きくなる
    sc[J['tongue_1']] = float(np.clip(.04 + ext / .6, .04, 1.))

    def worlds():
        out = []
        for i in range(len(BONES)):
            m = np.eye(4)
            m[:3, :3] = R.from_quat(q[i]).as_matrix()
            m[:3, 3] = tr[i]
            out.append(out[PARENT[i]] @ m if PARENT[i] >= 0 else m)
        return out
    W0 = worlds()
    body_w = W0[J['body']]
    for (limb, s) in LEGS:
        a, kk, e = [J[f'{limb}_{n}_{s}'] for n in LIMB[limb]]
        lg = legs[(limb, s)]
        planted = rest[e] + lg['off']
        attached = body_w[:3, :3] @ (rest[e] - rest[J['body']] + lg['off']) + body_w[:3, 3]
        target = planted * (1 - lg['air']) + attached * lg['air']
        target[1] = max(target[1], rest[e][1] - .05)   # 足は地面より下へ行かない（v0.116.0。体に付いて空にある時も）
        pa = PARENT[a]
        wp = worlds()[pa]
        tgt = rest[pa] + wp[:3, :3].T @ (target - wp[:3, 3])   # 親の基準の座標へ
        hip, knee, end = rest[a], rest[kk], rest[e]
        v = tgt - hip
        L1, L2 = np.linalg.norm(knee - hip), np.linalg.norm(end - knee)
        length = float(np.clip(np.linalg.norm(v), abs(L1 - L2) + .01, L1 + L2 - .01))
        axis = unit(v)
        pole = unit(knee - hip - axis * ((knee - hip) @ axis))
        X = (L1 * L1 - L2 * L2 + length * length) / (2 * length)
        K = hip + axis * X + pole * math.sqrt(max(0., L1 * L1 - X * X))
        E = hip + axis * length
        q[a] = align(knee - hip, K - hip)
        wr = align(end - knee, E - K)
        q[kk] = mul(inv(q[a]), wr)
        # 手・足: 地面に付いている間は平らに（世界の向きを基準のまま）。空中では体の向きに付いていく
        wrot = R.from_matrix(wp[:3, :3]).as_quat()
        flat = R.from_quat(inv(mul(wrot, wr)))
        body_rel = R.from_quat(inv(wr))
        f = float(np.clip(lg['flat'], 0, 1))
        q[e] = flat.as_quat() if f < 1e-6 else (flat * R.from_rotvec((flat.inv() * body_rel).as_rotvec() * f)).as_quat()
    return q, tr, sc


# ---------------------------------------------------------------- GLB
class GLB:
    def __init__(self):
        self.buf = bytearray(); self.views = []; self.accs = []

    def view(self, x, target=None):
        self.buf.extend(b'\0' * ((-len(self.buf)) % 4))
        x = x if isinstance(x, bytes) else np.ascontiguousarray(x).tobytes()
        v = {'buffer': 0, 'byteOffset': len(self.buf), 'byteLength': len(x)}
        self.buf.extend(x)
        if target: v['target'] = target
        self.views.append(v)
        return len(self.views) - 1

    def acc(self, x, typ, ctype=5126, target=None, bounds=False):
        x = np.asarray(x, dtype={5126: '<f4', 5123: '<u2', 5125: '<u4'}[ctype])
        a = {'bufferView': self.view(x, target), 'componentType': ctype, 'count': len(x), 'type': typ}
        if bounds: a.update(min=np.min(x, axis=0).reshape(-1).tolist(), max=np.max(x, axis=0).reshape(-1).tolist())
        self.accs.append(a)
        return len(self.accs) - 1


def build(out):
    src_p, faces, uv, color_jpg, mr_jpg = read_glb(SOURCE)
    jj, ww, wstats = weights(src_p, faces)
    p = np.stack([src_p[:, 0] * S, (src_p[:, 1] - GROUND) * S, src_p[:, 2] * S], 1)
    nrm = welded_normals(p, faces)
    g = GLB()
    images, textures, mats, prims = [], [], [], []

    def tex(b):
        images.append({'bufferView': g.view(b), 'mimeType': 'image/jpeg'})
        textures.append({'source': len(images) - 1, 'sampler': 0})
        return len(textures) - 1
    ct, mt = tex(color_jpg), tex(mr_jpg)
    mats.append({'name': 'skin', 'pbrMetallicRoughness': {'baseColorFactor': [1, 1, 1, 1], 'baseColorTexture': {'index': ct}, 'metallicRoughnessTexture': {'index': mt}, 'metallicFactor': 1., 'roughnessFactor': 1.}})
    mats.append({'name': 'tongue', 'pbrMetallicRoughness': {'baseColorFactor': [.78, .36, .40, 1], 'metallicFactor': 0., 'roughnessFactor': .35}})

    def prim(pp, ff, uu, j, w, n, mi):
        at = {'POSITION': g.acc(pp, 'VEC3', target=34962, bounds=True), 'NORMAL': g.acc(n, 'VEC3', target=34962), 'TEXCOORD_0': g.acc(uu, 'VEC2', target=34962),
              'JOINTS_0': g.acc(j, 'VEC4', 5123, target=34962), 'WEIGHTS_0': g.acc(w, 'VEC4', target=34962)}
        prims.append({'attributes': at, 'indices': g.acc(np.asarray(ff).ravel(), 'SCALAR', 5125, target=34963), 'material': mi})
    prim(p, faces, uv, jj, ww, nrm, 0)
    tp, tf, tuv, tj, tw, tn = tongue_mesh()
    prim(tp, tf, tuv, tj, tw, tn, 1)
    nodes = []
    ib = []
    for i, (n, pa, _) in enumerate(BONES):
        node = {'name': n, 'translation': LOCAL[i].tolist()}
        ch = [k for k in range(len(BONES)) if PARENT[k] == i]
        if ch: node['children'] = ch
        nodes.append(node)
        m = np.eye(4)
        m[:3, 3] = -rest[i]
        ib.append(m.T.ravel())
    nodes.append({'name': 'Grabog_mesh', 'mesh': 0, 'skin': 0})
    skin = {'name': 'Grabog_rig', 'joints': list(range(len(BONES))), 'skeleton': 0, 'inverseBindMatrices': g.acc(ib, 'MAT4')}
    animations = []
    for name, D in CLIPS.items():
        wins = ATT.get(name, (0, []))[1]
        ts = np.unique(np.r_[np.arange(0, D, 3), D, [v for w in wins for v in w]])
        pp = [pose(name, t, D) for t in ts]
        q = np.array([x[0] for x in pp]); tr = np.array([x[1] for x in pp]); sc = np.array([x[2] for x in pp])
        if name in LOOP:
            q[-1] = q[0]; tr[-1] = tr[0]; sc[-1] = sc[0]
        ti = g.acc(ts / 60, 'SCALAR', bounds=True)
        sam, ch = [], []

        def channel(i, path, a, typ):
            sam.append({'input': ti, 'output': g.acc(a, typ), 'interpolation': 'LINEAR'})
            ch.append({'sampler': len(sam) - 1, 'target': {'node': i, 'path': path}})
        for i in range(len(BONES)):
            a = q[:, i].copy()
            if np.max(abs(a - ID)) > 1e-7:
                for kk in range(1, len(a)):
                    if a[kk] @ a[kk - 1] < 0: a[kk] *= -1
                channel(i, 'rotation', a, 'VEC4')
            if np.max(abs(tr[:, i] - LOCAL[i])) > 1e-7: channel(i, 'translation', tr[:, i], 'VEC3')
            if np.max(abs(sc[:, i] - 1)) > 1e-7: channel(i, 'scale', sc[:, i], 'VEC3')
        animations.append({'name': 'gb_' + name, 'samplers': sam, 'channels': ch, 'extras': {'durationTicks': D, 'loop': name in LOOP, 'hitWindows': wins}})
    tris = len(faces) + len(tf)
    doc = {'asset': {'version': '2.0', 'generator': 'Kari Grabog (user Hi3D body + Claude rig and motion)'}, 'scene': 0, 'scenes': [{'nodes': [0, len(BONES)]}],
           'nodes': nodes, 'skins': [skin], 'meshes': [{'name': 'Grabog', 'primitives': prims}], 'materials': mats, 'textures': textures, 'images': images,
           'samplers': [{'magFilter': 9729, 'minFilter': 9987, 'wrapS': 10497, 'wrapT': 10497}], 'animations': animations,
           'bufferViews': g.views, 'accessors': g.accs, 'buffers': [{'byteLength': len(g.buf)}],
           'extras': {'monsterId': 'monster.grabog', 'quality': 'game', 'sourceSha256': digest(), 'triangles': tris, 'weights': wstats,
                      'size': np.round(p.max(0) - p.min(0), 3).tolist(), 'coordinates': 'Y up, +Z forward, metres', 'stride': STRIDE}}
    j = json.dumps(doc, separators=(',', ':')).encode()
    j += b' ' * ((-len(j)) % 4)
    g.buf.extend(b'\0' * ((-len(g.buf)) % 4))
    out.mkdir(parents=True, exist_ok=True)
    f = out / 'grabog_game.glb'
    with f.open('wb') as h:
        h.write(struct.pack('<4sII', b'glTF', 2, 28 + len(j) + len(g.buf)))
        h.write(struct.pack('<I4s', len(j), b'JSON')); h.write(j)
        h.write(struct.pack('<I4s', len(g.buf), b'BIN\0')); h.write(g.buf)
    result = {'quality': 'game', 'triangles': tris, 'joints': len(BONES), 'clips': len(animations), 'bytes': f.stat().st_size, 'weights': wstats, 'size': doc['extras']['size']}
    (out / 'manifest_game.json').write_text(json.dumps(result, indent=2, ensure_ascii=False))
    print(json.dumps(result, ensure_ascii=False), flush=True)
    return f


if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('--out', type=Path, default=ROOT / 'tools/out/grabog')
    build(a.parse_args().out)
