"""★3 の緊急の 2 種（翼と 4 本の脚を持つ竜）の体・骨・動きを作り、GLB へ書き出す（Kari（Claude）。v0.110.0）。

  python3 tools/wyvern/build_wyvern.py --species veilarn --out tools/out/veilarn    → veilarn_game.glb と manifest_game.json
  python3 tools/wyvern/build_wyvern.py --species ignavorg --out tools/out/ignavorg

体は、利用者が Hi3D で作ったモデル（tools/wyvern/species.py の source。骨なし・静止の姿・-X が前）。ここで前を +Z へ回し、
骨 49 本（下の bones）を置き、皮の重み（weights）を付け、動き（pose）を 60Hz の鍵で書く。作りは tools/grabog/build_grabog.py と同じ
（numpy・scipy・Pillow だけ。Blender は要らない）。座標は Y 上・+Z 前・m。+X が体の左。
骨・動きの名前と長さを変えたら、戦闘データを作り直す（npm run veilarn:bake・ignavorg:bake）。
"""
from pathlib import Path
import argparse, hashlib, json, math, struct, sys
import numpy as np
from scipy.spatial.transform import Rotation as R

P = Path(__file__).resolve().parent
sys.path.insert(0, str(P))
sys.path.insert(0, str(P.parent))
from species import SPECIES  # noqa: E402
import gaitkit  # noqa: E402

PI = math.pi
ID = np.array([0., 0., 0., 1.])
SIDES = (('l', 1), ('r', -1))


class Species:
    def __init__(self, key):
        self.key = key
        self.sp = sp = SPECIES[key]
        self.S, self.G = sp['S'], sp['ground']
        bones = [('root', None, (0, self.G, 0))]
        tr = sp['trunk']
        bones += [('body', 'root', tr['body']), ('pelvis', 'body', tr['pelvis']), ('chest', 'body', tr['chest']),
                  ('neck_1', 'chest', tr['neck_1']), ('neck_2', 'neck_1', tr['neck_2']), ('head', 'neck_2', tr['head']),
                  ('snout', 'head', tr['snout']), ('jaw', 'head', tr['jaw']), ('lip', 'jaw', tr['lip'])]
        for i, p in enumerate(sp['tail']):
            bones.append((f'tail_{i + 1}', 'pelvis' if i == 0 else f'tail_{i}', p))
        w = sp['wing']
        for s, d in SIDES:
            m = lambda p: (d * p[0], p[1], p[2])
            for limb, names, parent in (('fore', ('shoulder', 'elbow', 'wrist', 'hand', 'tip'), 'chest'), ('hind', ('hip', 'knee', 'ankle', 'foot', 'tip'), 'pelvis')):
                prev = parent
                for nm, p in zip(names, sp.get(f'{limb}_{s}', sp[limb])):
                    bones.append((f'{limb}_{nm}_{s}', prev, m(p)))
                    prev = f'{limb}_{nm}_{s}'
            bones += [(f'wing_root_{s}', 'chest', m(w['root'])), (f'wing_elbow_{s}', f'wing_root_{s}', m(w['elbow'])), (f'wing_wrist_{s}', f'wing_elbow_{s}', m(w['wrist']))]
            for k, tip in enumerate(w['tips']):
                mid = np.array(w['wrist']) * .5 + np.array(tip) * .5
                bones.append((f'wing_f{k + 1}_{s}', f'wing_wrist_{s}', m(mid)))
        self.BONES = bones
        self.NAMES = [b[0] for b in bones]
        self.J = {n: i for i, n in enumerate(self.NAMES)}
        self.PARENT = [self.J[b[1]] if b[1] else -1 for b in bones]
        self.rest = np.array([self.mp(*b[2]) for b in bones])
        self.rest[0] = 0
        self.LOCAL = np.array([self.rest[i] - (self.rest[self.PARENT[i]] if self.PARENT[i] >= 0 else 0) for i in range(len(bones))])

    def mp(self, x, y, z):
        """骨の表の座標（前へ回した後・長さは届いたまま）→ ゲームの座標（m）"""
        return np.array([x * self.S, (y - self.G) * self.S, z * self.S])

    def at(self, name):
        return np.array(self.BONES[self.J[name]][2], float)

    def digest(self):
        h = hashlib.sha256()
        for f in (P / 'build_wyvern.py', P / 'species.py', P.parent / 'gaitkit.py', self.sp['source']):
            h.update(f.name.encode()); h.update(f.read_bytes())
        return h.hexdigest()


def digest(key):
    return Species(key).digest()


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
    p = acc(pr['attributes']['POSITION']).astype(np.float64)
    p = np.stack([p[:, 2], p[:, 1], -p[:, 0]], 1)   # -X が前 → +Z が前（Y の回りに 90°）
    return (p, acc(pr['indices']).reshape(-1, 3).astype(np.int64), acc(pr['attributes']['TEXCOORD_0']).astype(np.float64),
            image(mat['baseColorTexture']['index']), image(mat['metallicRoughnessTexture']['index']))


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def seg_dist(p, a, b):
    v = b - a
    t = np.clip((p - a) @ v / max(v @ v, 1e-12), 0, 1)
    return np.linalg.norm(p - a - t[:, None] * v, axis=1), t


def weld_key(p):
    return np.unique(np.round(p, 6), axis=0, return_inverse=True)[1].ravel()


def weights(X, p, faces):
    """皮の重み（4 本まで）。p は骨の表の座標（前へ回した後・長さは届いたまま）。
    骨の線（区間）ごとに「線からの近さ ÷ その線の太さ」を測り、いちばん近い線の近くだけを混ぜ、皮の上で 4 回ならす。"""
    sp = X.sp
    n, B = len(p), len(X.BONES)
    gi = sp['girth']
    k = gi['body'] / .17
    J, at = X.J, X.at
    segs = []   # (骨 a, 骨 b か None（a だけ）, 端 a, 端 b, 太さ, 側)

    def seg(a, b, r, side=0, pa=None, pb=None):
        segs.append((a, b, at(a) if pa is None else np.array(pa, float), at(b) if pb is None else np.array(pb, float), r, side))
    seg('pelvis', 'body', (gi['pelvis'] + gi['body']) / 2)
    seg('body', 'chest', (gi['body'] + gi['chest']) / 2)
    seg('chest', 'neck_1', (gi['chest'] + gi['neck']) / 2)
    seg('neck_1', 'neck_2', gi['neck'])
    seg('neck_2', 'head', gi['neck'])
    segs.append(('head', None, at('head'), at('snout'), gi['head'], 0))
    seg('pelvis', 'tail_1', (gi['pelvis'] + gi['tail'][0]) / 2)
    for i in range(1, len(sp['tail'])):
        seg(f'tail_{i}', f'tail_{i + 1}', gi['tail'][i])
    for s, d in SIDES:
        for a, b, r in (('fore_shoulder', 'fore_elbow', .065), ('fore_elbow', 'fore_wrist', .05), ('fore_wrist', 'fore_hand', .045),
                        ('hind_hip', 'hind_knee', .085), ('hind_knee', 'hind_ankle', .06), ('hind_ankle', 'hind_foot', .045)):
            seg(f'{a}_{s}', f'{b}_{s}', r * k, d)
        for limb, a in (('fore', 'fore_hand'), ('hind', 'hind_foot')):
            segs.append((f'{a}_{s}', None, at(f'{a}_{s}'), at(f'{limb}_tip_{s}'), .05 * k, d))
        seg(f'wing_root_{s}', f'wing_elbow_{s}', .05 * k, d)
        seg(f'wing_elbow_{s}', f'wing_wrist_{s}', .045 * k, d)
        for i, tip in enumerate(sp['wing']['tips']):
            seg(f'wing_wrist_{s}', f'wing_f{i + 1}_{s}', .06 * k, d)
            segs.append((f'wing_f{i + 1}_{s}', None, at(f'wing_f{i + 1}_{s}'), np.array((d * tip[0], tip[1], tip[2])), .06 * k, d))
    S_ = np.full((len(segs), n), np.inf)
    T_ = np.zeros((len(segs), n))
    for i, (a, b, pa, pb, r, side) in enumerate(segs):
        v = pb - pa
        t = np.clip((p - pa) @ v / max(v @ v, 1e-12), 0, 1)
        dv = p - pa - t[:, None] * v
        if not side and a not in ('head',):
            dv[:, 1] *= np.where(dv[:, 1] < 0, 1.8, 1.0)   # 胴・首・尾は、下へは狭く（腹より下の足先を胴へ付けない）
        sc = np.linalg.norm(dv, axis=1) / r
        if side:
            sc[side * p[:, 0] < -.015] = np.inf
        S_[i], T_[i] = sc, t
    smin = S_.min(0)
    E = np.exp(-(S_ - smin) / .10) * (S_ < smin + .35)
    E /= E.sum(0, keepdims=True)
    W = np.zeros((n, B))
    for i, (a, b, pa, pb, r, side) in enumerate(segs):
        u = smooth(T_[i]) if b else np.zeros(n)
        W[:, J[a]] += E[i] * (1 - u)
        if b: W[:, J[b]] += E[i] * u
    # --- 下あご: 頭の前で、口の線より下 ---
    mo = sp['mouth']
    z, y, x = p[:, 2], p[:, 1], p[:, 0]
    lz, ly = zip(*mo['line'])
    line = np.interp(z, lz, ly)
    kj = smooth((z - mo['z0']) / .03) * (1 - smooth((y - line) / .012)) * smooth((y - (line - mo['below'])) / .02) * (1 - smooth((np.abs(x) - mo['width']) / .02))
    kj *= W[:, J['head']] + W[:, J['neck_2']] * .5
    W *= (1 - kj[:, None]); W[:, J['jaw']] += kj
    # --- ならす（となりの頂点の平均へ半分ずつ。4 回） ---
    key = weld_key(p)
    nw = key.max() + 1
    e = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    deg = np.bincount(key[e[:, 0]], minlength=nw) + np.bincount(key[e[:, 1]], minlength=nw)
    cnt = np.maximum(np.bincount(key, minlength=nw), 1)[:, None]
    for _ in range(4):
        Wk = np.zeros((nw, B))
        np.add.at(Wk, key, W)
        Wk /= cnt
        acc = np.zeros((nw, B))
        np.add.at(acc, key[e[:, 0]], Wk[key[e[:, 1]]])
        np.add.at(acc, key[e[:, 1]], Wk[key[e[:, 0]]])
        W = (.5 * Wk + .5 * acc / np.maximum(deg, 1)[:, None])[key]
    order = np.argsort(-W, axis=1)[:, :4]
    ww = np.clip(np.take_along_axis(W, order, 1), 0, None)
    ww /= np.maximum(ww.sum(1, keepdims=True), 1e-9)
    wing = sum(W[:, J[f'wing_{b}_{s}']] for s, _ in SIDES for b in ('root', 'elbow', 'wrist', 'f1', 'f2', 'f3', 'f4'))
    return order.astype(np.uint16), ww.astype(np.float32), {'jawVertices': int((kj > .5).sum()), 'wingVertices': int((wing > .5).sum())}


def welded_normals(p, f):
    key = weld_key(p)
    tri = p[f]
    cr = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    acc = np.zeros((key.max() + 1, 3))
    for k in range(3):
        np.add.at(acc, key[f[:, k]], cr)
    nrm = acc[key]
    return nrm / np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)


# ---------------------------------------------------------------- 動き
# 攻撃: 名前 → (長さ tick, 判定の区間)。区間は戦闘データ（bake_wyvern.py）と同じ
ATT = {
    'bite': (130, [(42, 54)]), 'tail_spin': (180, [(60, 96)]), 'wing_l': (140, [(44, 56)]), 'wing_r': (140, [(44, 56)]),
    'charge': (270, [(52, 176)]), 'breath': (170, [(72, 80)]), 'breath_triple': (236, [(70, 76), (104, 110), (138, 144)]),
    'hover_rain': (330, [(226, 238)]), 'dive': (280, [(158, 190)]), 'stomp': (190, [(76, 88)]), 'backstep_breath': (200, [(118, 126)]),
}
CLIPS = {'idle': 180, 'walk': 110, 'trot': 66, 'sprint': 52, 'limp': 130, 'turn_l': 84, 'turn_r': 84, 'pivot_l': 108, 'pivot_r': 108,
         'roar': 160, 'threat': 130, 'retreat': 110, **{k: v[0] for k, v in ATT.items()},
         # 飛んでエリアを移る（v0.111.0。D-220）: 飛び立つ・飛ぶ（繰り返し）・降り立つ。体の高さはゲームの計算（roam.ts の stepFlight）が動かすので、
         # ここでは上がらない（羽ばたき・脚・首と尾の構えだけ）。長さはモンスターのデータの flight と同じ（bake_wyvern.py が写す）
         'takeoff': 100, 'fly': 36, 'land': 90,
         'flinch_body': 56, 'topple': 196, 'stun': 144, 'sleep': 180, 'trap': 180, 'paralysis': 144, 'capture': 140, 'death': 198}
# 飛んでエリアを移る時の、飛び去る・降りてくる長さ（tick）と、高さ・速さ（v0.111.0）。モンスターのデータの flight へ bake_wyvern.py が写す。
# 描画は、飛び去る間は fly を t、降りてくる間は OUT + t の時刻で回すので、飛び立つの終わり = fly の 0、降り立つの始め = fly の (OUT + IN) mod 36 へ、つないである
FLIGHT = dict(outTicks=150, inTicks=150, hover=6.0, climb=16.0, cruise=14.0, inDist=26.0)
# 技の移動: 名前 → (距離 m, 向き °, 動き始める tick, 止まる tick)。戦闘データ（bake_wyvern.py）はここから読む（v0.116.0 から。足の運びにも使う）
def moves_of(key):
    fire = SPECIES[key]['element'] == 'fire'
    return {'bite': (1.8, 0, 32, 48), 'charge': (19.0 if fire else 17.0, 0, 52, 176), 'dive': (18.0, 0, 150, 190),
            'backstep_breath': (7.0, 180, 16, 60), 'retreat': (7.0, 180, 14, 60), 'stomp': (1.2, 0, 66, 80)}


# 技で体が進む間の足の運び（tools/gaitkit.py の travel_steps）: 名前 → (1 周の tick, 歩み方, 足を上げる高さ m)
TRAVEL = {'bite': (26, 'walk', .4), 'charge': (40, 'sprint', .65), 'dive': (24, 'trot', .5), 'backstep_breath': (26, 'trot', .5),
          'retreat': (26, 'trot', .5), 'stomp': (30, 'walk', .35)}
_MOVES = {}
LOOP = {'idle', 'walk', 'trot', 'sprint', 'limp', 'stun', 'sleep', 'trap', 'paralysis', 'fly'}
# 歩き・走りの 1 周で進む距離（m）。描画（src/render/wyvernRig.ts の STRIDE）と同じ値
# v0.116.0（D-225）: 足の運びは tools/gaitkit.py（支えの間は足が地面で止まる）。足の動く長さの半分 HALF と、支えの割合から歩幅を出す
HALF = {'walk': .9, 'limp': .63, 'trot': 1.1, 'sprint': 1.2}
GAIT_OF = {'walk': 'walk', 'limp': 'walk', 'trot': 'trot', 'sprint': 'sprint'}
STRIDE = {k: round(gaitkit.stride(h, gaitkit.QUAD[GAIT_OF[k]][1]), 3) for k, h in HALF.items()}
LEGS = [('fore', 'l'), ('fore', 'r'), ('hind', 'l'), ('hind', 'r')]
# 後隙の構え（首を下げ、頭を地面の近くへ）
REC = dict(dy=-.45, pitch=.10, neck=.62, head=.22, jaw=.08)
# 地上での翼の構え（届いた形は高く上げてあるので、少し下ろしてたたむ）
WING_REST = dict(w=-.30, sweep=0., fold=.35)


def env(t, a, b, c, d):
    return float(smooth((t - a) / max(b - a, 1e-9)) * (1 - smooth((t - c) / max(d - c, 1e-9))))


def up(t, a, b):
    return float(smooth((t - a) / max(b - a, 1e-9)))


def blend(a, b, w):
    """構え a と b を、w（0〜1）で混ぜる"""
    ka, wa, la = a
    kb, wb, lb = b
    k = {x: ka[x] * (1 - w) + kb[x] * w for x in ka}
    wing = {s: {x: wa[s][x] * (1 - w) + wb[s][x] * w for x in wa[s]} for s in wa}
    legs = {lg: {x: la[lg][x] * (1 - w) + lb[lg][x] * w for x in la[lg]} for lg in la}
    return k, wing, legs


def params(name, t, D):
    """動き name の、時刻 t（tick）の構え。値は m とラジアン。飛び立つの終わり・降り立つの始めは、飛ぶ（fly）の構えへつなぐ"""
    if name == 'takeoff' and t > 76:
        return blend(params_(name, t, D), params_('fly', (t - D) % CLIPS['fly'], CLIPS['fly']), float(smooth((t - 76) / (D - 76))))
    if name == 'land' and t < 24:
        return blend(params_('fly', (FLIGHT['outTicks'] + FLIGHT['inTicks'] + t) % CLIPS['fly'], CLIPS['fly']), params_(name, t, D), float(smooth(t / 24)))
    return params_(name, t, D)


def travel(name, t, legs):
    """技で体が進む間（技の移動の曲線）、地面の足をワールドで止め、振りで次の着く所へ運ぶ（v0.116.0。D-225）。空にある脚には足さない"""
    if name not in TRAVEL or name not in _MOVES: return
    dist, ang, m0, m1 = _MOVES[name]
    sgn = -1 if ang == 180 else 1
    s = lambda tt: sgn * gaitkit.curve_at([[0, 0], [m0, 0], [m1, dist]], tt)
    cyc, kind, lift = TRAVEL[name]
    table, duty = gaitkit.QUAD[kind]
    for lg, (y, z) in gaitkit.travel_steps(t, s, cyc, table, duty, lift).items():
        w = 1 - legs[lg]['air']
        legs[lg]['off'] = legs[lg]['off'] + w * np.array([0, y, z])


def params_(name, t, D):
    ph = 2 * PI * t / D
    k = dict(dy=0., dz=0., pitch=0., yaw=0., roll=0., neck=0., nyaw=0., head=0., hyaw=0., jaw=0., tyaw=0., tpitch=0.)
    wing = {s: dict(WING_REST) for s in 'lr'}
    legs = {lg: dict(off=np.zeros(3), air=0., flat=0.) for lg in LEGS}
    breath = math.sin(2 * PI * t / 120)
    k['dy'] = .03 * breath
    k['neck'] = -.03 * breath
    k['tyaw'] = .06 * math.sin(2 * PI * t / 180)

    def wings(**v):
        for s in 'lr':
            for a, b in v.items():
                wing[s][a] += b

    def flap(t0, t1, amp=.9, period=26):
        """t0〜t1 の間、羽ばたく（上げて広げ、打ち下ろす）"""
        e = env(t, t0 - 10, t0 + 8, t1 - 8, t1 + 10)
        f = math.sin(2 * PI * (t - t0) / period)
        wings(w=e * (.55 + amp * .5 * f), fold=-e * .35, sweep=e * .12 * f)
        k['dy'] += e * .08 * f
        return e

    def gait(half, kind='walk', lift=.45, u=None):
        """足の運び（tools/gaitkit.py）: 支えの間は足が地面で止まり、振りで前へ戻す。half = 足の動く長さの半分 (m)"""
        for lg, (y, z) in gaitkit.quad_offsets(kind, t / D if u is None else u, half, lift).items():
            legs[lg]['off'] = legs[lg]['off'] + np.array([0, y, z])

    def fly(t0, t1, height, t2, t3):
        """t0〜t1 で height (m) まで上がり、t2〜t3 で下りる。上がっている間、脚は体に付いていく"""
        u = up(t, t0, t1) * (1 - up(t, t2, t3))
        k['dy'] += height * u
        air = up(t, t0, t0 + 10) * (1 - up(t, t3 - 4, t3))
        for lg in LEGS:
            legs[lg]['air'] = max(legs[lg]['air'], air)
            legs[lg]['flat'] = max(legs[lg]['flat'], air * .6)
            legs[lg]['off'] = legs[lg]['off'] + air * np.array([0, -.2, -.25 if lg[0] == 'hind' else .2])
        k['tpitch'] += .15 * air
        return u, air

    if name in ('walk', 'limp', 'turn_l', 'turn_r', 'pivot_l', 'pivot_r', 'trot', 'sprint'):
        amt = {'walk': 1., 'limp': .7, 'turn_l': .7, 'turn_r': .7, 'pivot_l': .8, 'pivot_r': .8, 'trot': 1.25, 'sprint': 1.5}[name]
        gk = name if name in ('trot', 'sprint') else 'walk'
        gait(HALF.get(name, .5), gk, lift={'walk': .45, 'trot': .55, 'sprint': .7}[gk] * (.8 if name == 'limp' else 1))
        k['roll'] = .04 * math.sin(ph) * amt
        k['yaw'] = .05 * math.sin(ph) * amt
        k['dy'] += .08 * abs(math.sin(ph * 2)) * amt - (.15 if name in ('trot', 'sprint') else 0)
        k['tyaw'] += .14 * math.sin(ph + .8) * amt
        k['neck'] += .04 * math.sin(ph * 2) + (.18 if name in ('trot', 'sprint') else 0)
        if name == 'sprint':
            wings(w=-.1, fold=.25)
            k['pitch'] += .06
        if name == 'limp':
            dip = max(0., math.sin(ph + PI * .7))
            k['dy'] -= .25 + .15 * dip
            k['roll'] -= .08 * dip
            k['neck'] += .25 + .08 * dip
            wings(w=-.15 - .1 * dip, fold=.2)
    if name == 'roar':
        v = env(t, 0, 30, 126, 156)
        k['dy'] += .35 * v; k['pitch'] -= .22 * v; k['neck'] -= .45 * v; k['head'] -= .25 * v; k['jaw'] = .8 * v
        wings(w=.55 * v, fold=-.35 * v, sweep=.15 * v)
        k['tpitch'] += .35 * v
        k['hyaw'] = .08 * math.sin(t * .5) * v
    if name == 'threat':
        v = env(t, 0, 24, 100, 126)
        k['neck'] += .35 * v; k['head'] -= .1 * v; k['jaw'] = .35 * v; k['dy'] -= .2 * v
        wings(w=.35 * v, fold=-.3 * v, sweep=.25 * v)
        k['nyaw'] = .25 * math.sin(2 * PI * t / D) * v
    def tuck(a):
        """脚を体に付けて畳む（飛んでいる間。a = 0〜1）"""
        for lg in LEGS:
            legs[lg]['air'] = max(legs[lg]['air'], a)
            legs[lg]['flat'] = max(legs[lg]['flat'], a * .6)
            legs[lg]['off'] = legs[lg]['off'] + a * (np.array([0, 1.35, -1.1]) if lg[0] == 'hind' else np.array([0, 1.15, -.35]))
        k['tpitch'] += .12 * a

    if name == 'takeoff':
        # 2G の飛竜の飛び立ち: かがんで翼を大きく広げ（0〜25）、脚で地面を蹴って（25）、強く羽ばたきながら上がる。首は少し上げ、脚は畳む
        crouch = env(t, 0, 18, 22, 34)
        k['dy'] -= .55 * crouch; k['neck'] += .15 * crouch; k['pitch'] += .06 * crouch
        wings(w=.75 * crouch, fold=-.45 * crouch, sweep=.1 * crouch)
        push = env(t, 22, 27, 30, 40)
        for lg in LEGS:
            legs[lg]['off'] = legs[lg]['off'] + np.array([0, .0, -.2]) * push
        flap(26, 140, 1.15, 24)
        tuck(up(t, 30, 52))
        k['pitch'] -= .14 * up(t, 26, 50)
        k['neck'] -= .25 * up(t, 28, 60)
    if name == 'fly':
        # 飛んでいる（繰り返し）: 1 周で 1 回羽ばたく。脚は畳み、首を伸ばして前を見る。尾でかじを取る
        f = math.sin(2 * PI * t / D)
        wings(w=.55 + .5 * f, fold=-.35, sweep=.12 * f)
        k['dy'] += .25 * f
        k['pitch'] -= .1 - .03 * f
        k['neck'] -= .2
        k['tyaw'] += .06 * math.sin(2 * PI * t / D + 1.2)
        tuck(1.)
    if name == 'land':
        # 降り立つ: 羽ばたいて速さを殺し（〜58）、脚を下へ伸ばして着く。着いたら、かがんで受け止め、翼をたたむ
        flap(-100, 52, 1.1, 26)
        tuck(1 - up(t, 30, 50))
        k['pitch'] -= .16 * (1 - up(t, 40, 58))
        k['neck'] -= .2 * (1 - up(t, 40, 60))
        imp = env(t, 56, 62, 66, 88)
        k['dy'] -= .5 * imp; k['neck'] += .25 * imp; k['jaw'] = .2 * imp
        wings(w=.35 * imp, fold=-.2 * imp)
    if name == 'retreat':
        e = flap(10, 70, .8)
        u, air = fly(14, 34, 1.6, 50, 66)
        k['pitch'] -= .12 * env(t, 10, 22, 54, 66)
        k['neck'] -= .2 * e
    if name in ATT:
        wins = ATT[name][1]
        s0, e1 = wins[0][0], wins[-1][1]
        if name == 'bite':
            prep = env(t, 0, 18, 30, 40)
            k['neck'] -= .35 * prep; k['head'] -= .2 * prep; k['dz'] -= .4 * prep
            v = env(t, 32, 42, 54, 72)
            k['dz'] += .5 * v; k['dy'] -= .6 * v; k['pitch'] += .1 * v; k['neck'] += 1.1 * v; k['head'] += .15 * v
            k['jaw'] = .7 * env(t, 22, 36, 42, 48) + .1 * env(t, 48, 52, 60, 70)
            for lg in LEGS:
                if lg[0] == 'fore': legs[lg]['off'] = legs[lg]['off'] + np.array([0, .3, .8]) * env(t, 34, 42, 50, 64)
        elif name == 'tail_spin':
            prep = env(t, 0, 30, 50, 62)
            v = env(t, 54, 64, 92, 112)
            k['dy'] -= .25 * prep + .15 * v; k['tyaw'] += .5 * prep - .9 * v; k['tpitch'] -= .1 * v
            k['neck'] += .2 * v; k['roll'] += .06 * v
            wings(w=-.1 * v, fold=.15 * v)
            for lg in LEGS:
                legs[lg]['off'] = legs[lg]['off'] + np.array([0, .3 * abs(math.sin(t * .35)), 0]) * v
        elif name.startswith('wing_'):
            s = name[-1]
            d = 1 if s == 'l' else -1
            raise_ = env(t, 4, 30, 38, 46)
            sw = env(t, 38, 46, 56, 80)
            wing[s]['w'] += .9 * raise_ - 1.0 * sw
            wing[s]['fold'] -= .5 * (raise_ + sw)
            wing[s]['sweep'] += .2 * raise_ + 1.1 * sw
            k['roll'] += -d * .12 * raise_ + d * .14 * sw
            k['yaw'] += d * .35 * sw
            k['neck'] -= .2 * raise_
            k['dy'] += .2 * raise_ - .15 * sw
        elif name == 'charge':
            prep = env(t, 0, 20, 40, 52)
            run = env(t, 46, 56, 172, 190)
            k['neck'] += .3 * prep + .4 * run; k['head'] -= .1 * prep; k['jaw'] = .35 * run; k['dy'] -= .3 * prep
            phr = 2 * PI * t / 40
            k['dy'] += run * (.1 * abs(math.sin(phr * 2)) - .15)
            k['roll'] += .05 * math.sin(phr) * run
            k['tyaw'] += .15 * math.sin(phr + .8) * run
            wings(w=-.15 * run + .3 * env(t, 172, 182, 186, 200), fold=.2 * run, sweep=.2 * env(t, 172, 182, 186, 200))
            k['pitch'] -= .1 * env(t, 172, 180, 188, 204)
        elif name in ('breath', 'breath_triple', 'backstep_breath'):
            shots = [w_[0] for w_ in wins]
            if name == 'backstep_breath':
                flap(10, 72, .8)
                fly(16, 36, 1.4, 52, 70)
                k['pitch'] -= .12 * env(t, 12, 24, 56, 70)
            for i, s in enumerate(shots):
                lead = 34 if i == 0 else 18
                prep = env(t, s - lead, s - 6, s - 2, s + 2)
                v = env(t, s - 2, s + 2, s + 10, s + 26)
                k['neck'] -= .4 * prep; k['head'] -= .3 * prep; k['dy'] += .15 * prep
                k['neck'] += .3 * v; k['head'] += .35 * v; k['jaw'] = max(k['jaw'], .25 * prep, .75 * v)
                k['dz'] -= .35 * v
                wings(w=.15 * (prep + v), fold=-.2 * (prep + v))
        elif name == 'hover_rain':
            flap(18, 236, 1.0, 30)
            u, air = fly(28, 110, 5.0, 196, 226)
            k['pitch'] -= .1 * env(t, 20, 40, 110, 130)
            pour = env(t, 126, 140, 160, 176)
            k['neck'] += .55 * pour; k['head'] += .35 * pour; k['jaw'] = .8 * pour
            land = env(t, 224, 228, 236, 252)
            k['dy'] -= .4 * land; k['neck'] += .2 * land
        elif name == 'dive':
            flap(20, 156, 1.0, 28)
            u, air = fly(26, 100, 6.0, 152, 186)
            k['dz'] -= 2.0 * env(t, 26, 100, 150, 160)
            dive = env(t, 148, 160, 168, 184)
            k['pitch'] += .45 * dive; k['neck'] += .2 * dive; k['jaw'] = .4 * dive
            wings(w=-.25 * dive, fold=.4 * dive, sweep=-.2 * dive)
            k['dy'] -= .3 * env(t, 184, 190, 200, 220)
        elif name == 'stomp':
            rear = env(t, 10, 60, 70, 78)
            slam = env(t, 74, 78, 92, 120)
            k['pitch'] -= .45 * rear; k['dy'] += 1.3 * rear - .25 * slam; k['tpitch'] += .5 * rear; k['dz'] -= .4 * rear; k['neck'] -= .3 * rear; k['jaw'] = .5 * rear
            k['neck'] += .35 * slam; k['pitch'] += .1 * slam
            wings(w=.6 * rear - .2 * slam, fold=-.4 * rear)
            for s in 'lr':
                lg = ('fore', s)
                legs[lg]['air'] = rear
                legs[lg]['off'] = legs[lg]['off'] + np.array([0, .6, .5]) * rear
        # 後隙: 首を下げ、頭を地面の近くで止める（後隙の反撃の区間。bake_wyvern.py が測る）
        rec = up(t, e1 + 10, e1 + 28) * (1 - up(t, D - 12, D - 1))
        for key_ in k:
            k[key_] = k[key_] * (1 - rec) + REC.get(key_, 0.) * rec
        for s in 'lr':
            for a in wing[s]:
                wing[s][a] = wing[s][a] * (1 - rec) + WING_REST[a] * rec
        for lg in LEGS:
            legs[lg]['off'] = legs[lg]['off'] * (1 - rec)
            legs[lg]['air'] *= 1 - rec
            legs[lg]['flat'] *= 1 - rec
    travel(name, t, legs)
    if name == 'flinch_body':
        v = math.sin(PI * t / D)
        k['neck'] -= .3 * v; k['head'] -= .2 * v; k['roll'] += .08 * v * math.sin(ph * 2); k['dy'] -= .15 * v; k['jaw'] = .45 * v
        wings(w=.3 * v, fold=-.2 * v)
    if name in ('topple', 'death', 'capture', 'sleep', 'stun'):
        if name == 'topple':
            v = env(t, 0, D * .2, D * .72, D * .96)
        elif name in ('sleep', 'stun'):
            v = 1.
        else:
            v = up(t, 0, D * .45)
        roll = {'topple': .85, 'death': .85, 'capture': .0, 'sleep': 0., 'stun': .1}[name]
        k['roll'] += roll * v
        k['dy'] -= (.8 if name in ('sleep', 'capture') else .4) * v + (.2 if name in ('topple', 'death') else 0) * v
        k['neck'] += (.7 if name in ('sleep', 'capture') else .35) * v
        k['head'] += .2 * v
        k['tyaw'] += (.6 if name == 'sleep' else 0) * v
        k['jaw'] = (.4 if name in ('death', 'topple') else .03) * v
        wings(w=(.25 if name in ('topple', 'death') else -.25) * v, fold=.6 * v)
        if name in ('topple', 'death'):
            for lg in LEGS:
                legs[lg]['air'] = v
                kick = .3 * math.sin(t * .5 + {'fore': 0, 'hind': 2}[lg[0]] + (1 if lg[1] == 'l' else 0)) * (1 if name == 'topple' else 0)
                legs[lg]['off'] = legs[lg]['off'] + v * np.array([0, .6 + kick, 0])
        if name == 'sleep':
            k['dy'] += .04 * math.sin(2 * PI * t / D)
        if name == 'stun':
            k['hyaw'] = .3 * math.sin(2 * PI * t / D * 2); k['nyaw'] = .15 * math.sin(2 * PI * t / D * 2 + 1)
    if name in ('trap', 'paralysis'):
        f = 8 if name == 'paralysis' else 3
        k['roll'] += .04 * math.sin(ph * f); k['neck'] += .2 + .05 * math.sin(ph * f * 1.3); k['jaw'] = .25; k['dy'] -= .25
        wings(w=.15 * math.sin(ph * f), fold=0)
    return k, wing, legs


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


LIMB = {'fore': ('shoulder', 'elbow', 'wrist'), 'hind': ('hip', 'knee', 'ankle')}


def pose(X, name, t, D):
    global _MOVES
    _MOVES = moves_of(X.key)
    k, wing, legs = params(name, t, D)
    J, rest, LOCAL, PARENT = X.J, X.rest, X.LOCAL, X.PARENT
    nb = len(X.BONES)
    q = np.tile(ID, (nb, 1))
    tr = LOCAL.copy()

    def put(n, x=0., y=0., z=0.):
        q[J[n]] = rot(x, y, z)
    tr[J['body']] += [0, k['dy'], k['dz']]
    put('body', k['pitch'], k['yaw'], k['roll'])
    put('chest', -k['pitch'] * .2, k['yaw'] * .3)
    put('pelvis', k['pitch'] * .1)
    put('neck_1', k['neck'] * .55, k['nyaw'] * .5)
    put('neck_2', k['neck'] * .45, k['nyaw'] * .5)
    put('head', k['head'] - .9 * k['neck'] - .7 * k['pitch'], k['hyaw'])   # 首を曲げても、頭の向きはあまり変えない
    put('jaw', k['jaw'])
    nt = len(X.sp['tail'])
    for i in range(1, nt):
        put(f'tail_{i}', k['tpitch'] * .3 - .02 * i * 0, k['tyaw'] * (.12 + .06 * i))
    for s, d in SIDES:
        w = wing[s]
        q[J[f'wing_root_{s}']] = mul(rot(0, -d * w['sweep'], 0), rot(0, 0, d * w['w']))
        q[J[f'wing_elbow_{s}']] = rot(0, d * .35 * w['fold'], -d * .3 * w['fold'])
        q[J[f'wing_wrist_{s}']] = rot(0, d * .7 * w['fold'], -d * .15 * w['fold'])
        for i in range(4):
            q[J[f'wing_f{i + 1}_{s}']] = rot(0, d * .12 * (i + 1) * w['fold'], 0)

    def worlds():
        out = []
        for i in range(nb):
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
        # 肘・膝の向き: 基準の姿の向き（前脚の肘は後ろ・後脚の膝は前）を保つ（脚が後ろへ伸びた時に裏返らないように）
        sgn = 1. if (knee - (hip + end) / 2)[2] > 0 else -1.
        pz = np.array([0., -.25, sgn])
        pole = pz - axis * (pz @ axis)
        pole = unit(pole) if np.linalg.norm(pole) > 1e-6 else unit(knee - hip - axis * ((knee - hip) @ axis))
        Xp = (L1 * L1 - L2 * L2 + length * length) / (2 * length)
        K = hip + axis * Xp + pole * math.sqrt(max(0., L1 * L1 - Xp * Xp))
        E = hip + axis * length
        q[a] = align(knee - hip, K - hip)
        wr = align(end - knee, E - K)
        q[kk] = mul(inv(q[a]), wr)
        wrot = R.from_matrix(wp[:3, :3]).as_quat()
        flat = R.from_quat(inv(mul(wrot, wr)))
        body_rel = R.from_quat(inv(wr))
        f = float(np.clip(lg['flat'], 0, 1))
        q[e] = flat.as_quat() if f < 1e-6 else (flat * R.from_rotvec((flat.inv() * body_rel).as_rotvec() * f)).as_quat()
    sc = np.ones((nb, 3))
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


def build(key, out):
    X = Species(key)
    sp = X.sp
    src_p, faces, uv, color_jpg, mr_jpg = read_glb(sp['source'])
    jj, ww, wstats = weights(X, src_p, faces)
    p = np.stack([src_p[:, 0] * X.S, (src_p[:, 1] - X.G) * X.S, src_p[:, 2] * X.S], 1)
    nrm = welded_normals(p, faces)
    g = GLB()
    images, textures, mats, prims = [], [], [], []

    def tex(b):
        images.append({'bufferView': g.view(b), 'mimeType': 'image/jpeg'})
        textures.append({'source': len(images) - 1, 'sampler': 0})
        return len(textures) - 1
    ct, mt = tex(color_jpg), tex(mr_jpg)
    mats.append({'name': 'skin', 'doubleSided': True, 'pbrMetallicRoughness': {'baseColorFactor': [1, 1, 1, 1], 'baseColorTexture': {'index': ct}, 'metallicRoughnessTexture': {'index': mt}, 'metallicFactor': 1., 'roughnessFactor': 1.}})
    at = {'POSITION': g.acc(p, 'VEC3', target=34962, bounds=True), 'NORMAL': g.acc(nrm, 'VEC3', target=34962), 'TEXCOORD_0': g.acc(uv, 'VEC2', target=34962),
          'JOINTS_0': g.acc(jj, 'VEC4', 5123, target=34962), 'WEIGHTS_0': g.acc(ww, 'VEC4', target=34962)}
    prims.append({'attributes': at, 'indices': g.acc(faces.ravel(), 'SCALAR', 5125, target=34963), 'material': 0})
    nodes, ib = [], []
    nb = len(X.BONES)
    for i, (n, pa, _) in enumerate(X.BONES):
        node = {'name': n, 'translation': X.LOCAL[i].tolist()}
        ch = [c for c in range(nb) if X.PARENT[c] == i]
        if ch: node['children'] = ch
        nodes.append(node)
        m = np.eye(4)
        m[:3, 3] = -X.rest[i]
        ib.append(m.T.ravel())
    title = key.capitalize()
    nodes.append({'name': f'{title}_mesh', 'mesh': 0, 'skin': 0})
    skin = {'name': f'{title}_rig', 'joints': list(range(nb)), 'skeleton': 0, 'inverseBindMatrices': g.acc(ib, 'MAT4')}
    animations = []
    pre = sp['prefix'] + '_'
    for name, D in CLIPS.items():
        wins = ATT.get(name, (0, []))[1]
        ts = np.unique(np.r_[np.arange(0, D, 3), D, [v for w in wins for v in w]])
        pp = [pose(X, name, t, D) for t in ts]
        q = np.array([x[0] for x in pp]); tr = np.array([x[1] for x in pp])
        if name in LOOP:
            q[-1] = q[0]; tr[-1] = tr[0]
        ti = g.acc(ts / 60, 'SCALAR', bounds=True)
        sam, ch = [], []

        def channel(i, path, a, typ):
            sam.append({'input': ti, 'output': g.acc(a, typ), 'interpolation': 'LINEAR'})
            ch.append({'sampler': len(sam) - 1, 'target': {'node': i, 'path': path}})
        for i in range(nb):
            a = q[:, i].copy()
            if np.max(abs(a - ID)) > 1e-7:
                for kk in range(1, len(a)):
                    if a[kk] @ a[kk - 1] < 0: a[kk] *= -1
                channel(i, 'rotation', a, 'VEC4')
            if np.max(abs(tr[:, i] - X.LOCAL[i])) > 1e-7: channel(i, 'translation', tr[:, i], 'VEC3')
        animations.append({'name': pre + name, 'samplers': sam, 'channels': ch, 'extras': {'durationTicks': D, 'loop': name in LOOP, 'hitWindows': wins}})
    tris = len(faces)
    doc = {'asset': {'version': '2.0', 'generator': f'Kari {title} (user Hi3D body + Claude rig and motion)'}, 'scene': 0, 'scenes': [{'nodes': [0, nb]}],
           'nodes': nodes, 'skins': [skin], 'meshes': [{'name': title, 'primitives': prims}], 'materials': mats, 'textures': textures, 'images': images,
           'samplers': [{'magFilter': 9729, 'minFilter': 9987, 'wrapS': 10497, 'wrapT': 10497}], 'animations': animations,
           'bufferViews': g.views, 'accessors': g.accs, 'buffers': [{'byteLength': len(g.buf)}],
           'extras': {'monsterId': sp['id'], 'quality': 'game', 'sourceSha256': X.digest(), 'triangles': tris, 'weights': wstats,
                      'size': np.round(p.max(0) - p.min(0), 3).tolist(), 'coordinates': 'Y up, +Z forward, metres', 'stride': STRIDE}}
    j = json.dumps(doc, separators=(',', ':')).encode()
    j += b' ' * ((-len(j)) % 4)
    g.buf.extend(b'\0' * ((-len(g.buf)) % 4))
    out.mkdir(parents=True, exist_ok=True)
    f = out / f'{key}_game.glb'
    with f.open('wb') as h:
        h.write(struct.pack('<4sII', b'glTF', 2, 28 + len(j) + len(g.buf)))
        h.write(struct.pack('<I4s', len(j), b'JSON')); h.write(j)
        h.write(struct.pack('<I4s', len(g.buf), b'BIN\0')); h.write(g.buf)
    result = {'quality': 'game', 'triangles': tris, 'joints': nb, 'clips': len(animations), 'bytes': f.stat().st_size, 'weights': wstats, 'size': doc['extras']['size']}
    (out / 'manifest_game.json').write_text(json.dumps(result, indent=2, ensure_ascii=False))
    print(json.dumps(result, ensure_ascii=False), flush=True)
    return f


if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('--species', required=True, choices=sorted(SPECIES))
    a.add_argument('--out', type=Path)
    x = a.parse_args()
    build(x.species, x.out or (P.parent.parent / 'tools/out' / x.species))
