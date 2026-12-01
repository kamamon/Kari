"""紡嵐蛛アラグネル（10 本脚の蜘蛛）の体・骨・動きを作り、GLB へ書き出す（Kari（Claude）。v0.112.0）。

  python3 tools/aragnel/build_aragnel.py --out tools/out/aragnel    → aragnel_game.glb と manifest_game.json

体は、利用者が Hi3D で作ったモデル（species.py の source。骨なし・静止の姿・+Z が前）。ここで骨 50 本（下の Rig）を置き、
皮の重み（weights）を付け、動き（pose）を 60Hz の鍵で書く。作りは tools/wyvern/build_wyvern.py と同じ（numpy・scipy・Pillow だけ）。
座標は Y 上・+Z 前・m。+X が体の左。骨・動きの名前と長さを変えたら、戦闘データを作り直す（npm run aragnel:bake）。
"""
from pathlib import Path
import argparse, hashlib, json, math, struct, sys
import numpy as np
from scipy.spatial.transform import Rotation as R

P = Path(__file__).resolve().parent
sys.path.insert(0, str(P))
sys.path.insert(0, str(P.parent))
from species import SP  # noqa: E402
import gaitkit  # noqa: E402

PI = math.pi
ID = np.array([0., 0., 0., 1.])
SIDES = (('l', 1), ('r', -1))
NLEG = len(SP['legs'])
LEGS = [(i, s) for i in range(1, NLEG + 1) for s in 'lr']
SEG = ('hip', 'knee', 'foot', 'tip')


class Rig:
    def __init__(self):
        self.S, self.G = SP['S'], SP['ground']
        tr = SP['trunk']
        bones = [('root', None, (0, self.G, 0)), ('body', 'root', tr['body']), ('head', 'body', tr['head'])]
        for s, d in SIDES:
            f = tr['fang']
            bones.append((f'fang_{s}', 'head', (d * f[0], f[1], f[2])))
        bones += [('pedicel', 'body', tr['pedicel']), ('abd_1', 'pedicel', tr['abd_1']), ('abd_2', 'abd_1', tr['abd_2']), ('abd_3', 'abd_2', tr['abd_3'])]
        for i, leg in enumerate(SP['legs'], 1):
            for s, d in SIDES:
                prev = 'body'
                for nm, p in zip(SEG, leg):
                    bones.append((f'leg{i}_{nm}_{s}', prev, (d * p[0], p[1], p[2])))
                    prev = f'leg{i}_{nm}_{s}'
        self.BONES = bones
        self.NAMES = [b[0] for b in bones]
        self.J = {n: i for i, n in enumerate(self.NAMES)}
        self.PARENT = [self.J[b[1]] if b[1] else -1 for b in bones]
        self.rest = np.array([self.mp(*b[2]) for b in bones])
        self.rest[0] = 0
        self.LOCAL = np.array([self.rest[i] - (self.rest[self.PARENT[i]] if self.PARENT[i] >= 0 else 0) for i in range(len(bones))])

    def mp(self, x, y, z):
        """表の座標（届いたまま）→ ゲームの座標（m）"""
        return np.array([x * self.S, (y - self.G) * self.S, z * self.S])

    def at(self, name):
        return np.array(self.BONES[self.J[name]][2], float)


def digest():
    h = hashlib.sha256()
    for f in (P / 'build_aragnel.py', P / 'species.py', P.parent / 'gaitkit.py', SP['source']):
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
    p = acc(pr['attributes']['POSITION']).astype(np.float64)
    return (p, acc(pr['indices']).reshape(-1, 3).astype(np.int64), acc(pr['attributes']['TEXCOORD_0']).astype(np.float64),
            image(mat['baseColorTexture']['index']), image(mat['metallicRoughnessTexture']['index']))


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def weld_key(p):
    return np.unique(np.round(p, 6), axis=0, return_inverse=True)[1].ravel()


def weights(X, p, faces):
    """皮の重み（4 本まで）。p は表の座標（届いたまま）。
    骨の線（区間）ごとに「線からの近さ ÷ その線の太さ」を測り、いちばん近い線の近くだけを混ぜ、皮の上で 4 回ならす。
    脚の線は、胴の幅（|x| < 0.10）の内では測らない（胴の腹の皮を脚へ付けない）。"""
    n, B = len(p), len(X.BONES)
    gi = SP['girth']
    J, at = X.J, X.at
    segs = []   # (骨 a, 骨 b か None（a だけ）, 端 a, 端 b, 太さ, 側)

    def seg(a, b, r, side=0, pa=None, pb=None):
        segs.append((a, b, at(a) if pa is None else np.array(pa, float), at(b) if pb is None else np.array(pb, float), r, side))
    tr = SP['trunk']
    seg('body', 'head', gi['body'], pa=(0, -.21, .02), pb=tr['head'])
    segs.append(('head', None, at('head'), np.array((0, -.2, .60)), gi['head'], 0))
    seg('pedicel', 'abd_1', gi['pedicel'])
    seg('abd_1', 'abd_2', gi['abd'][0])
    seg('abd_2', 'abd_3', gi['abd'][1])
    segs.append(('abd_3', None, at('abd_3'), np.array(tr['abd_end'], float), gi['abd'][2], 0))
    for i in range(1, NLEG + 1):
        for s, d in SIDES:
            nm = lambda x: f'leg{i}_{x}_{s}'
            seg(nm('hip'), nm('knee'), gi['leg'][0], d)
            seg(nm('knee'), nm('foot'), gi['leg'][1], d)
            segs.append((nm('foot'), None, at(nm('foot')), at(nm('tip')), gi['leg'][2], d))
    S_ = np.full((len(segs), n), np.inf)
    T_ = np.zeros((len(segs), n))
    for i, (a, b, pa, pb, r, side) in enumerate(segs):
        v = pb - pa
        t = np.clip((p - pa) @ v / max(v @ v, 1e-12), 0, 1)
        dv = p - pa - t[:, None] * v
        sc = np.linalg.norm(dv, axis=1) / r
        if side:
            sc[side * p[:, 0] < .10] = np.inf
        S_[i], T_[i] = sc, t
    smin = S_.min(0)
    E = np.exp(-(S_ - smin) / .10) * (S_ < smin + .35)
    E /= E.sum(0, keepdims=True)
    W = np.zeros((n, B))
    for i, (a, b, pa, pb, r, side) in enumerate(segs):
        u = smooth(T_[i]) if b else np.zeros(n)
        W[:, J[a]] += E[i] * (1 - u)
        if b: W[:, J[b]] += E[i] * u
    # --- あご（左右の牙）: 頭の前で、口の高さより下 ---
    mo = SP['mouth']
    z, y, x = p[:, 2], p[:, 1], p[:, 0]
    kj = smooth((z - mo['z0']) / .03) * (1 - smooth((y - mo['y']) / .012)) * (1 - smooth((np.abs(x) - mo['width']) / .02))
    kj *= W[:, J['head']] + W[:, J['body']]
    for s, d in SIDES:
        ks = kj * smooth((d * x + .01) / .02)
        W *= (1 - ks[:, None]); W[:, J[f'fang_{s}']] += ks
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
    legw = sum(W[:, J[f'leg{i}_{x}_{s}']] for i, s in LEGS for x in SEG)
    fang = W[:, J['fang_l']] + W[:, J['fang_r']]
    return order.astype(np.uint16), ww.astype(np.float32), {'fangVertices': int((fang > .5).sum()), 'legVertices': int((legw > .5).sum())}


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
# 攻撃: 名前 → (長さ tick, 判定の区間)。区間は戦闘データ（bake_aragnel.py）と同じ
ATT = {
    'bite': (140, [(40, 50)]), 'leg_l': (142, [(42, 54)]), 'leg_r': (142, [(42, 54)]), 'pounce': (204, [(66, 84)]),
    'abd_slam': (214, [(96, 108)]), 'gust': (196, [(82, 98)]), 'silk_triple': (236, [(72, 78), (106, 112), (140, 146)]),
    'web_rain': (262, [(92, 100)]), 'spin': (176, [(58, 94)]), 'charge': (256, [(50, 172)]), 'backstep_gust': (222, [(122, 134)]),
    'stomp': (186, [(76, 88)]),
}
CLIPS = {'idle': 180, 'walk': 96, 'trot': 60, 'sprint': 44, 'limp': 120, 'turn_l': 84, 'turn_r': 84, 'pivot_l': 108, 'pivot_r': 108,
         'roar': 164, 'threat': 132, 'retreat': 110, **{k: v[0] for k, v in ATT.items()},
         'flinch_body': 56, 'topple': 196, 'stun': 144, 'sleep': 180, 'trap': 180, 'paralysis': 144, 'capture': 140, 'death': 198}
# 技の移動: 名前 → (距離 m, 向き °, 動き始める tick, 止まる tick)。戦闘データ（bake_aragnel.py）はここから読む（v0.116.0 から。足の運びにも使う）
MOVES = {
    'bite': (2.0, 0, 30, 46), 'pounce': (13.0, 0, 58, 86), 'charge': (18.0, 0, 50, 172), 'abd_slam': (1.0, 0, 86, 100),
    'backstep_gust': (7.0, 180, 14, 52), 'retreat': (7.5, 180, 16, 54), 'stomp': (1.0, 0, 70, 80),
}
# 技で体が進む間の足の運び（tools/gaitkit.py の travel_steps）: 名前 → (1 周の tick, 支えの割合, 足を上げる高さ m)
TRAVEL = {'bite': (24, .55, .35), 'charge': (30, .45, .6), 'pounce': (30, .5, .4), 'abd_slam': (28, .6, .3), 'backstep_gust': (24, .5, .4), 'retreat': (24, .5, .4), 'stomp': (28, .6, .3)}
LOOP = {'idle', 'walk', 'trot', 'sprint', 'limp', 'stun', 'sleep', 'trap', 'paralysis'}
# 歩き・走りの 1 周で進む距離（m）。描画（src/render/wyvernRig.ts の STRIDE の aragnel）と同じ値
# v0.116.0（D-225）: 足の運びは tools/gaitkit.py の step（支えの間は足が地面で止まる）。10 本の脚は、交互の 2 組に、前から後ろへの波
HALF = {'walk': .7, 'limp': .5, 'trot': .9, 'sprint': 1.0}
DUTY = {'walk': .62, 'limp': .62, 'trot': .5, 'sprint': .44}
STRIDE = {k: round(gaitkit.stride(HALF[k], DUTY[k]), 3) for k in HALF}
# 後隙の構え（頭胸部を下げ、頭を地面の近くへ。腹は後ろへ倒す）
REC = dict(dy=-.75, pitch=.14, head=.18, fang=.25, abd=-.25)
# 歩みの位相: 左右と前後で交互（1・3・5 の左と 2・4 の右が同じ組）。前から後ろへ少しずつ遅らせる（波）
def leg_phase(i, s):
    return (0 if (i + (s == 'r')) % 2 == 0 else PI) + .35 * (i - 1)


def env(t, a, b, c, d):
    return float(smooth((t - a) / max(b - a, 1e-9)) * (1 - smooth((t - c) / max(d - c, 1e-9))))


def up(t, a, b):
    return float(smooth((t - a) / max(b - a, 1e-9)))


def params(name, t, D):
    """動き name の、時刻 t（tick）の構え。値は m とラジアン。
    k: 頭胸部の上下 dy・前後 dz・傾き pitch（+ で頭が下）・yaw・roll、頭 head・hyaw、牙の開き fang、腹の曲げ abd（+ で前へ倒す）・ayaw、漏斗の開き flare
    legs: 脚ごとに off（足の動く量。m）・air（1 = 地面から離して体に付いていく）・flat（足先の向きを体に合わせる量）"""
    ph = 2 * PI * t / D
    k = dict(dy=0., dz=0., pitch=0., yaw=0., roll=0., head=0., hyaw=0., fang=0., abd=0., ayaw=0., flare=0.)
    legs = {lg: dict(off=np.zeros(3), air=0., flat=0.) for lg in LEGS}
    breath = math.sin(2 * PI * t / 150)
    k['dy'] = .03 * breath
    k['abd'] = .03 * breath
    k['ayaw'] = .04 * math.sin(2 * PI * t / 180)
    k['flare'] = .03 * (1 + breath)

    def lift(lg, a, off):
        """脚 lg を、体に付けて off（体の向きで m）だけ動かす（a = 0〜1）"""
        legs[lg]['air'] = max(legs[lg]['air'], a)
        legs[lg]['flat'] = max(legs[lg]['flat'], a * .7)
        legs[lg]['off'] = legs[lg]['off'] + a * np.asarray(off, float)

    def gait(half, duty, lift_=.42, u=None):
        """足の運び（tools/gaitkit.py）: 支えの間は足が地面で止まり、振りで前へ戻す"""
        for (i, s) in LEGS:
            y, z = gaitkit.step((t / D if u is None else u) - leg_phase(i, s) / (2 * PI) + 1, duty, half, lift_)
            legs[(i, s)]['off'] = legs[(i, s)]['off'] + np.array([0, y, z])

    def curl(a, roll_kick=0.):
        """脚を体の下へ縮める（死ぬ・倒れる。a = 0〜1）"""
        for (i, s) in LEGS:
            d = 1 if s == 'l' else -1
            zf = SP['legs'][i - 1][2][2]
            kick = roll_kick * math.sin(t * .45 + i * 1.3 + (s == 'r'))
            lift((i, s), a, (-d * 1.5, 1.2 + kick, -.8 * zf * SP['S'] * .4))

    def hop(t0, t1, height):
        """t0〜t1 の間、跳ねる（脚は体に付いて、少し縮む）"""
        u = env(t, t0, (t0 + t1) / 2, (t0 + t1) / 2, t1)
        k['dy'] += height * u
        air = env(t, t0, t0 + 6, t1 - 6, t1)
        for lg in LEGS:
            lift(lg, air, (0, .25, 0))
        return u, air

    if name in ('walk', 'limp', 'turn_l', 'turn_r', 'pivot_l', 'pivot_r', 'trot', 'sprint'):
        amt = {'walk': 1., 'limp': .7, 'turn_l': .7, 'turn_r': .7, 'pivot_l': .8, 'pivot_r': .8, 'trot': 1.2, 'sprint': 1.4}[name]
        gk = name if name in HALF else 'walk'
        gait(HALF.get(name, .45), DUTY[gk], lift_={'walk': .42, 'limp': .3, 'trot': .5, 'sprint': .6}[gk])
        k['roll'] = .03 * math.sin(ph * 2) * amt
        k['dy'] += .06 * abs(math.sin(ph * 2)) * amt - (.18 if name in ('trot', 'sprint') else 0)
        k['abd'] += .05 * math.sin(ph * 2 + .6) * amt + (-.18 if name in ('trot', 'sprint') else 0)
        k['ayaw'] += .06 * math.sin(ph + .8) * amt
        k['pitch'] += .04 if name in ('trot', 'sprint') else 0
        if name == 'limp':
            dip = max(0., math.sin(ph + PI * .7))
            k['dy'] -= .35 + .15 * dip
            k['roll'] -= .06 * dip
            k['abd'] -= .2
            for lg in [(4, 'r'), (5, 'r')]:
                lift(lg, .6, (0, .7, .2))
    if name == 'roar':
        v = env(t, 0, 28, 128, 160)
        k['dy'] += .55 * v; k['pitch'] -= .38 * v; k['fang'] = .9 * v; k['head'] -= .2 * v
        k['abd'] -= .25 * v; k['flare'] += .55 * v; k['ayaw'] += .08 * math.sin(t * .6) * v
        for s, d in SIDES:
            lift((1, s), v, (d * .8, 1.9 + .2 * math.sin(t * .5), .4))
            lift((2, s), v * .8, (d * 1.0, 1.3 + .2 * math.sin(t * .5 + 1), .3))
    if name == 'threat':
        v = env(t, 0, 24, 102, 128)
        k['dy'] -= .3 * v; k['fang'] = .5 * v * (.6 + .4 * math.sin(t * .9)); k['abd'] += .25 * v; k['flare'] += .3 * v
        k['ayaw'] += .3 * math.sin(2 * PI * t / D) * v
        for s, d in SIDES:
            lift((1, s), v, (d * .5, 1.0 + .25 * math.sin(t * .35 + (s == 'r') * PI), .5))
    if name == 'retreat':
        hop(16, 54, 1.5)
        k['pitch'] -= .12 * env(t, 10, 22, 50, 64)
        k['abd'] -= .2 * env(t, 10, 22, 50, 70)
        imp = env(t, 54, 58, 62, 84)
        k['dy'] -= .35 * imp
    if name in ATT:
        wins = ATT[name][1]
        s0, e1 = wins[0][0], wins[-1][1]
        if name == 'bite':
            prep = env(t, 0, 18, 28, 38)
            k['dz'] -= .5 * prep; k['dy'] += .25 * prep; k['pitch'] -= .15 * prep; k['fang'] = .9 * env(t, 10, 26, 40, 46)
            v = env(t, 30, 40, 50, 70)
            k['dz'] += .9 * v; k['dy'] -= .55 * v; k['pitch'] += .3 * v; k['head'] += .25 * v
            k['fang'] = max(k['fang'], .1 * env(t, 46, 50, 60, 70))
            for s, d in SIDES:
                lift((1, s), env(t, 26, 36, 48, 62), (d * .3, .7, .9))
        elif name in ('leg_l', 'leg_r'):
            s = name[-1]
            d = 1 if s == 'l' else -1
            raise_ = env(t, 4, 30, 38, 46)
            sw = env(t, 38, 46, 56, 80)
            lift((1, s), max(raise_, sw), (0, 0, 0))
            legs[(1, s)]['off'] = legs[(1, s)]['off'] + raise_ * np.array([d * 1.3, 2.0, -.3]) + sw * np.array([-d * 2.2, .5, 1.2])
            lift((2, s), env(t, 8, 30, 52, 76), (d * .6, .9, .2))
            k['roll'] += -d * .08 * raise_ + d * .1 * sw
            k['yaw'] += d * .25 * sw - d * .12 * raise_
            k['dy'] += .2 * raise_ - .15 * sw
            k['fang'] = .4 * raise_
        elif name == 'pounce':
            crouch = env(t, 0, 40, 54, 64)
            k['dy'] -= .7 * crouch; k['pitch'] += .12 * crouch; k['abd'] -= .2 * crouch; k['fang'] = .6 * env(t, 30, 50, 84, 96)
            u, air = hop(58, 86, 2.6)
            k['pitch'] -= .2 * env(t, 56, 66, 72, 82)
            for s, d in SIDES:
                lift((1, s), air, (d * .5, .9, 1.0)); lift((2, s), air, (d * .4, .6, .6))
            imp = env(t, 84, 88, 94, 120)
            k['dy'] -= .6 * imp; k['pitch'] += .2 * imp
        elif name == 'abd_slam':
            # 腹を頭の上から前へ振り下ろす（蠍の尾のように）。振り上げ 20〜80、叩きつけ 90〜100
            lift_ = env(t, 14, 70, 82, 92)
            slam = env(t, 86, 98, 112, 150)
            k['abd'] += -.45 * lift_ + 2.35 * slam
            k['dy'] += .3 * lift_ - .55 * slam; k['pitch'] += .3 * slam - .1 * lift_; k['dz'] += .5 * slam
            k['flare'] += .35 * slam
            for s, d in SIDES:
                lift((1, s), env(t, 20, 60, 86, 96), (d * .4, .8, .2))
        elif name in ('gust', 'backstep_gust'):
            # 腹を前へ倒し、漏斗を前へ向けて、風を吹き付ける
            b0 = s0 - (40 if name == 'gust' else 34)
            if name == 'backstep_gust':
                hop(14, 52, 1.6)
                k['pitch'] -= .15 * env(t, 10, 22, 50, 64)
            aim = env(t, b0, b0 + 30, e1 + 6, e1 + 30)
            blast = env(t, s0 - 4, s0 + 2, e1 - 4, e1 + 8)
            k['abd'] += 1.55 * aim + .15 * blast; k['flare'] += .5 * aim + .4 * blast; k['dy'] -= .3 * aim; k['pitch'] -= .1 * aim
            k['dz'] -= .25 * blast; k['ayaw'] += .05 * math.sin(t * 1.3) * blast
            k['fang'] = .3 * aim
        elif name == 'silk_triple':
            aim = env(t, 24, 54, e1 + 6, e1 + 30)
            k['abd'] += 1.45 * aim; k['flare'] += .4 * aim; k['dy'] -= .25 * aim
            for i, (s, e) in enumerate(wins):
                pump = env(t, s - 10, s - 2, s + 2, s + 14)
                k['abd'] += .25 * pump; k['flare'] += .35 * pump; k['dz'] -= .12 * pump
                k['ayaw'] += (-.25, 0., .25)[i] * env(t, s - 18, s - 8, s + 6, s + 18)
        elif name == 'web_rain':
            # 腹を真上へ立て、糸の玉を空へ打ち上げる（降るのは 150 tick。bake の HAZARD_TICK）
            aim = env(t, 20, 60, 110, 140)
            pump = env(t, 84, 92, 100, 116)
            k['abd'] += .55 * aim + .12 * pump; k['flare'] += .6 * aim + .4 * pump; k['dy'] -= .45 * aim - .2 * pump
            k['pitch'] -= .12 * aim; k['fang'] = .3 * aim
            for lg in LEGS:
                legs[lg]['off'] = legs[lg]['off'] + np.array([0, .25 * pump * abs(math.sin(t * .7 + lg[0])), 0])
        elif name == 'spin':
            prep = env(t, 0, 30, 50, 60)
            v = env(t, 54, 62, 90, 112)
            k['dy'] -= .35 * prep + .1 * v; k['abd'] -= .3 * v; k['roll'] += .05 * v
            for (i, s) in LEGS:
                d = 1 if s == 'l' else -1
                if i in (2, 3, 4): lift((i, s), v, (d * 1.1, .8, 0))
        elif name == 'charge':
            prep = env(t, 0, 20, 40, 52)
            run = env(t, 46, 56, 168, 186)
            k['dy'] -= .3 * prep + .15 * run; k['pitch'] += .1 * run; k['fang'] = .7 * run; k['abd'] -= .3 * run
            k['roll'] += .03 * math.sin(4 * PI * t / 30) * run
            k['pitch'] -= .15 * env(t, 168, 176, 184, 200)
        elif name == 'stomp':
            rear = env(t, 10, 60, 70, 78)
            slam = env(t, 74, 78, 92, 120)
            k['pitch'] -= .55 * rear; k['dy'] += 1.0 * rear - .3 * slam; k['abd'] -= .3 * rear; k['fang'] = .7 * rear
            k['pitch'] += .15 * slam
            for s, d in SIDES:
                lift((1, s), rear, (d * .6, 2.2, .6)); lift((2, s), rear, (d * .7, 1.6, .5))
                legs[(1, s)]['off'] = legs[(1, s)]['off'] + slam * np.array([0, 0, .6]); legs[(2, s)]['off'] = legs[(2, s)]['off'] + slam * np.array([0, 0, .4])
        # 後隙: 頭胸部を下げ、頭を地面の近くで止める（後隙の反撃の区間。bake_aragnel.py が測る）
        rec = up(t, e1 + 10, e1 + 30) * (1 - up(t, D - 12, D - 1))
        for key_ in k:
            k[key_] = k[key_] * (1 - rec) + REC.get(key_, 0.) * rec
        for lg in LEGS:
            legs[lg]['off'] = legs[lg]['off'] * (1 - rec)
            legs[lg]['air'] *= 1 - rec
            legs[lg]['flat'] *= 1 - rec
    if name in TRAVEL:
        # 技で体が進む間、地面の足をワールドで止め、振りで次の着く所へ運ぶ（v0.116.0。D-225）。空にある脚には足さない
        dist, ang, m0, m1 = MOVES[name]
        sgn = -1 if ang == 180 else 1
        s_ = lambda tt: sgn * gaitkit.curve_at([[0, 0], [m0, 0], [m1, dist]], tt)
        cyc, duty, lft = TRAVEL[name]
        ph_ = {lg: (leg_phase(*lg) / (2 * PI)) % 1 for lg in LEGS}
        for lg, (y, z) in gaitkit.travel_steps(t, s_, cyc, ph_, duty, lft).items():
            legs[lg]['off'] = legs[lg]['off'] + (1 - legs[lg]['air']) * np.array([0, y, z])
    if name == 'flinch_body':
        v = math.sin(PI * t / D)
        k['pitch'] -= .2 * v; k['roll'] += .08 * v * math.sin(ph * 2); k['dy'] += .15 * v; k['fang'] = .6 * v; k['abd'] -= .3 * v
        for s, d in SIDES:
            lift((1, s), v, (d * .4, .8, -.2))
    if name in ('topple', 'death', 'capture', 'sleep', 'stun'):
        if name == 'topple':
            v = env(t, 0, D * .2, D * .72, D * .96)
        elif name in ('sleep', 'stun'):
            v = 1.
        else:
            v = up(t, 0, D * .45)
        k['dy'] -= {'topple': 1.1, 'death': 1.3, 'capture': 1.25, 'sleep': 1.25, 'stun': .5}[name] * v
        k['roll'] += {'topple': .55, 'death': .25, 'capture': 0., 'sleep': 0., 'stun': .06}[name] * v
        k['abd'] -= {'topple': .3, 'death': .6, 'capture': .35, 'sleep': .45, 'stun': .1}[name] * v
        k['pitch'] += .08 * v
        k['fang'] = (.5 if name in ('death', 'topple') else .05) * v
        if name in ('topple', 'death'):
            curl(v, .5 if name == 'topple' else 0.)
        if name == 'sleep':
            k['dy'] += .04 * math.sin(2 * PI * t / D); k['flare'] += .1 * math.sin(2 * PI * t / D)
        if name == 'stun':
            k['hyaw'] = .25 * math.sin(2 * PI * t / D * 2); k['ayaw'] += .2 * math.sin(2 * PI * t / D * 2 + 1)
            for (i, s) in LEGS:
                legs[(i, s)]['off'] = legs[(i, s)]['off'] + np.array([0, .3 * max(0., math.sin(ph * 2 + i)), 0])
    if name in ('trap', 'paralysis'):
        f = 8 if name == 'paralysis' else 3
        k['roll'] += .04 * math.sin(ph * f); k['dy'] -= .45; k['fang'] = .3 + .1 * math.sin(ph * f * 1.3); k['abd'] -= .2
        for (i, s) in LEGS:
            legs[(i, s)]['off'] = legs[(i, s)]['off'] + np.array([0, .12 * max(0., math.sin(ph * f + i * 1.7)), 0])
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


def pose(X, name, t, D):
    k, legs = params(name, t, D)
    J, rest, LOCAL, PARENT = X.J, X.rest, X.LOCAL, X.PARENT
    nb = len(X.BONES)
    q = np.tile(ID, (nb, 1))
    tr = LOCAL.copy()
    sc = np.ones((nb, 3))

    def put(n, x=0., y=0., z=0.):
        q[J[n]] = rot(x, y, z)
    tr[J['body']] += [0, k['dy'], k['dz']]
    put('body', k['pitch'], k['yaw'], k['roll'])
    put('head', k['head'], k['hyaw'])
    for s, d in SIDES:
        put(f'fang_{s}', .35 * k['fang'], d * .55 * k['fang'], d * .25 * k['fang'])
    put('pedicel', k['abd'] * .30 - .5 * k['pitch'], k['ayaw'] * .3)
    put('abd_1', k['abd'] * .35, k['ayaw'] * .4)
    put('abd_2', k['abd'] * .35, k['ayaw'] * .3)
    f = 1 + k['flare']
    sc[J['abd_3']] = [f, 1 + .5 * k['flare'], f]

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
    for (i, s) in LEGS:
        a, kk, e = [J[f'leg{i}_{n}_{s}'] for n in ('hip', 'knee', 'foot')]
        lg = legs[(i, s)]
        planted = rest[e] + lg['off']
        attached = body_w[:3, :3] @ (rest[e] - rest[J['body']] + lg['off']) + body_w[:3, 3]
        target = planted * (1 - lg['air']) + attached * lg['air']
        target[1] = max(target[1], rest[e][1] - .05)   # 足は地面より下へ行かない（v0.116.0。体に付いて空にある時も）
        pa = PARENT[a]
        wp = W0[pa]
        tgt = rest[pa] + wp[:3, :3].T @ (target - wp[:3, 3])   # 親（頭胸部）の基準の座標へ
        hip, knee, end = rest[a], rest[kk], rest[e]
        v = tgt - hip
        L1, L2 = np.linalg.norm(knee - hip), np.linalg.norm(end - knee)
        length = float(np.clip(np.linalg.norm(v), abs(L1 - L2) + .01, L1 + L2 - .01))
        axis = unit(v)
        # 膝の向き: 基準の姿の向き（膝は上と外）を保つ
        a0 = unit(end - hip)
        pz = knee - hip - a0 * ((knee - hip) @ a0)
        pole = pz - axis * (pz @ axis)
        pole = unit(pole) if np.linalg.norm(pole) > 1e-6 else unit(np.array([0., 1., 0.]))
        Xp = (L1 * L1 - L2 * L2 + length * length) / (2 * length)
        K = hip + axis * Xp + pole * math.sqrt(max(0., L1 * L1 - Xp * Xp))
        E = hip + axis * length
        q[a] = align(knee - hip, K - hip)
        wr = align(end - knee, E - K)
        q[kk] = mul(inv(q[a]), wr)
        wrot = R.from_matrix(wp[:3, :3]).as_quat()
        flat = R.from_quat(inv(mul(wrot, wr)))
        body_rel = R.from_quat(inv(wr))
        fl = float(np.clip(lg['flat'], 0, 1))
        q[e] = flat.as_quat() if fl < 1e-6 else (flat * R.from_rotvec((flat.inv() * body_rel).as_rotvec() * fl)).as_quat()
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
    X = Rig()
    src_p, faces, uv, color_jpg, mr_jpg = read_glb(SP['source'])
    jj, ww, wstats = weights(X, src_p, faces)
    p = np.stack([src_p[:, 0] * X.S, (src_p[:, 1] - X.G) * X.S, src_p[:, 2] * X.S], 1)
    nrm = welded_normals(p, faces)
    g = GLB()
    images, textures = [], []

    def tex(b):
        images.append({'bufferView': g.view(b), 'mimeType': 'image/jpeg'})
        textures.append({'source': len(images) - 1, 'sampler': 0})
        return len(textures) - 1
    ct, mt = tex(color_jpg), tex(mr_jpg)
    mats = [{'name': 'skin', 'doubleSided': True, 'pbrMetallicRoughness': {'baseColorFactor': [1, 1, 1, 1], 'baseColorTexture': {'index': ct}, 'metallicRoughnessTexture': {'index': mt}, 'metallicFactor': 1., 'roughnessFactor': 1.}}]
    at = {'POSITION': g.acc(p, 'VEC3', target=34962, bounds=True), 'NORMAL': g.acc(nrm, 'VEC3', target=34962), 'TEXCOORD_0': g.acc(uv, 'VEC2', target=34962),
          'JOINTS_0': g.acc(jj, 'VEC4', 5123, target=34962), 'WEIGHTS_0': g.acc(ww, 'VEC4', target=34962)}
    prims = [{'attributes': at, 'indices': g.acc(faces.ravel(), 'SCALAR', 5125, target=34963), 'material': 0}]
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
    nodes.append({'name': 'Aragnel_mesh', 'mesh': 0, 'skin': 0})
    skin = {'name': 'Aragnel_rig', 'joints': list(range(nb)), 'skeleton': 0, 'inverseBindMatrices': g.acc(ib, 'MAT4')}
    animations = []
    pre = SP['prefix'] + '_'
    for name, D in CLIPS.items():
        wins = ATT.get(name, (0, []))[1]
        ts = np.unique(np.r_[np.arange(0, D, 3), D, [v for w in wins for v in w]])
        pp = [pose(X, name, t, D) for t in ts]
        q = np.array([x[0] for x in pp]); tr = np.array([x[1] for x in pp]); scl = np.array([x[2] for x in pp])
        if name in LOOP:
            q[-1] = q[0]; tr[-1] = tr[0]; scl[-1] = scl[0]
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
            if np.max(abs(scl[:, i] - 1)) > 1e-7: channel(i, 'scale', scl[:, i], 'VEC3')
        animations.append({'name': pre + name, 'samplers': sam, 'channels': ch, 'extras': {'durationTicks': D, 'loop': name in LOOP, 'hitWindows': wins}})
    tris = len(faces)
    doc = {'asset': {'version': '2.0', 'generator': 'Kari Aragnel (user Hi3D body + Claude rig and motion)'}, 'scene': 0, 'scenes': [{'nodes': [0, nb]}],
           'nodes': nodes, 'skins': [skin], 'meshes': [{'name': 'Aragnel', 'primitives': prims}], 'materials': mats, 'textures': textures, 'images': images,
           'samplers': [{'magFilter': 9729, 'minFilter': 9987, 'wrapS': 10497, 'wrapT': 10497}], 'animations': animations,
           'bufferViews': g.views, 'accessors': g.accs, 'buffers': [{'byteLength': len(g.buf)}],
           'extras': {'monsterId': SP['id'], 'quality': 'game', 'sourceSha256': digest(), 'triangles': tris, 'weights': wstats,
                      'size': np.round(p.max(0) - p.min(0), 3).tolist(), 'coordinates': 'Y up, +Z forward, metres', 'stride': STRIDE}}
    j = json.dumps(doc, separators=(',', ':')).encode()
    j += b' ' * ((-len(j)) % 4)
    g.buf.extend(b'\0' * ((-len(g.buf)) % 4))
    out.mkdir(parents=True, exist_ok=True)
    f = out / 'aragnel_game.glb'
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
    a.add_argument('--out', type=Path)
    x = a.parse_args()
    build(x.out or (P.parent.parent / 'tools/out/aragnel'))
