"""★6 の大型（雷套竜ラメルザード・轟管獣オルガノス）の体・骨・動きを作り、GLB へ書き出す（Kari（Claude）。v0.124.0）。

  python3 tools/beast6/build.py --species lamelzard --out tools/out/lamelzard   → lamelzard_game.glb と manifest_game.json

体は、利用者が Hi3D で作ったモデル（species/<種>.py の source。骨なし・静止の姿。prepare.py が +X 前・地面 y = 0 で切り出したもの）。
ここで前を +Z へ回し、骨（胴・首 N・頭・あご・尾 5・尾の先・脚 5×4）を置き、皮の重みを付け、動きを 60Hz の鍵で書く。
作りは tools/narvarg/build_narvarg.py と同じ（首の骨の数・頭の飾り（crest）・脚の線の届く所・技の形と名前を、種の表から読むように直した）。
numpy・scipy・Pillow だけ。Blender は要らない。座標は Y 上・+Z 前・m。+X が体の左。
骨・動きの名前と長さを変えたら、戦闘データを作り直す（npm run <種>:bake）。
"""
from pathlib import Path
import argparse, hashlib, json, math, struct, sys
import numpy as np
from scipy.spatial.transform import Rotation as R

P = Path(__file__).resolve().parent
sys.path.insert(0, str(P.parent))
import gaitkit  # noqa: E402
import importlib


def species_module(key):
    return importlib.import_module(f'beast6.species.{key}')


sys.path.insert(0, str(P.parent))
KEY = None
for i, a in enumerate(sys.argv):
    if a == '--species': KEY = sys.argv[i + 1]
    elif a.startswith('--species='): KEY = a.split('=', 1)[1]
if KEY is None:
    import os
    KEY = os.environ.get('BEAST6_SPECIES', 'lamelzard')
MOD = species_module(KEY)
SP = MOD.SP

PI = math.pi
ID = np.array([0., 0., 0., 1.])
SIDES = (('l', 1), ('r', -1))


class Species:
    def __init__(self):
        self.key = KEY
        self.sp = sp = SP
        self.S, self.G = sp['S'], sp['ground']
        bones = [('root', None, (0, self.G, 0))]
        tr = sp['trunk']
        bones += [('body', 'root', tr['body']), ('pelvis', 'body', tr['pelvis']), ('chest', 'body', tr['chest']),
                  *[(f'neck_{i + 1}', 'chest' if i == 0 else f'neck_{i}', p) for i, p in enumerate(tr['neck'])],
                  ('head', f'neck_{len(tr["neck"])}', tr['head']),
                  ('snout', 'head', tr['snout']), ('jaw', 'head', tr['jaw']), ('lip', 'jaw', tr['lip'])]
        self.NN = len(tr['neck'])
        for i, p in enumerate(sp['tail']):
            bones.append((f'tail_{i + 1}', 'pelvis' if i == 0 else f'tail_{i}', p))
        bones.append(('fluke', f'tail_{len(sp["tail"])}', sp['fluke']))
        for s, d in SIDES:
            m = lambda p: (d * p[0], p[1], p[2])
            for limb, names, parent in (('fore', ('shoulder', 'elbow', 'wrist', 'hand', 'tip'), 'chest'), ('hind', ('hip', 'knee', 'ankle', 'foot', 'tip'), 'pelvis')):
                prev = parent
                for nm, p in zip(names, sp.get(f'{limb}_{s}', sp[limb])):
                    bones.append((f'{limb}_{nm}_{s}', prev, m(p)))
                    prev = f'{limb}_{nm}_{s}'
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
        for f in (P / 'build.py', P / 'species' / f'{self.key}.py', P.parent / 'gaitkit.py', self.sp['source']):
            h.update(f.name.encode()); h.update(f.read_bytes())
        return h.hexdigest()


def digest():
    return Species().digest()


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
    p = np.stack([-p[:, 2], p[:, 1], p[:, 0]], 1)   # +X が前 → +Z が前（Y の回りに -90°。左 = 届いた -Z）
    return (p, acc(pr['indices']).reshape(-1, 3).astype(np.int64), acc(pr['attributes']['TEXCOORD_0']).astype(np.float64),
            image(mat['baseColorTexture']['index']), image(mat['metallicRoughnessTexture']['index']))


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def weld_key(p):
    return np.unique(np.round(p, 6), axis=0, return_inverse=True)[1].ravel()


def weights(X, p, faces):
    """皮の重み（4 本まで）。p は骨の表の座標（前へ回した後・長さは届いたまま）。
    骨の線（区間）ごとに「線からの近さ ÷ その線の太さ」を測り、いちばん近い線の近くだけを混ぜ、皮の上で 4 回ならす。"""
    sp = X.sp
    n, B = len(p), len(X.BONES)
    gi = sp['girth']
    J, at = X.J, X.at
    segs = []   # (骨 a, 骨 b か None（a だけ）, 端 a, 端 b, 太さ, 側)

    def seg(a, b, r, side=0, pa=None, pb=None):
        segs.append((a, b, at(a) if pa is None else np.array(pa, float), at(b) if pb is None else np.array(pb, float), r, side))
    seg('pelvis', 'body', (gi['pelvis'] + gi['body']) / 2)
    seg('body', 'chest', (gi['body'] + gi['chest']) / 2)
    seg('chest', 'neck_1', (gi['chest'] + gi['neck']) / 2)
    for i in range(1, X.NN):
        seg(f'neck_{i}', f'neck_{i + 1}', gi['neck'])
    seg(f'neck_{X.NN}', 'head', gi['neck'] * .85)
    segs.append(('head', None, at('head'), at('snout'), gi['head'], 0))
    if sp.get('crest'):   # 頭の飾り（管・冠）は、頭と一緒に動かす
        segs.append(('head', None, at('head'), np.array(sp['crest'], float), gi['crest'], 0))
    seg('pelvis', 'tail_1', (gi['pelvis'] + gi['tail'][0]) / 2)
    nt = len(sp['tail'])
    for i in range(1, nt):
        seg(f'tail_{i}', f'tail_{i + 1}', gi['tail'][i])
    seg(f'tail_{nt}', 'fluke', gi['tail'][-1])
    segs.append(('fluke', None, at('fluke'), at('fluke') + (at('fluke') - at(f'tail_{nt}')) * -sp['flukeEnd'], gi['fluke'], 0))
    lr = gi['leg']
    for s, d in SIDES:
        for a, b, r in (('fore_shoulder', 'fore_elbow', lr[0]), ('fore_elbow', 'fore_wrist', lr[1]), ('fore_wrist', 'fore_hand', lr[2]),
                        ('hind_hip', 'hind_knee', lr[0]), ('hind_knee', 'hind_ankle', lr[1]), ('hind_ankle', 'hind_foot', lr[2])):
            seg(f'{a}_{s}', f'{b}_{s}', r, d)
        for limb, a in (('fore', 'fore_hand'), ('hind', 'hind_foot')):
            segs.append((f'{a}_{s}', None, at(f'{a}_{s}'), at(f'{limb}_tip_{s}'), lr[3], d))
    S_ = np.full((len(segs), n), np.inf)
    T_ = np.zeros((len(segs), n))
    for i, (a, b, pa, pb, r, side) in enumerate(segs):
        v = pb - pa
        t = np.clip((p - pa) @ v / max(v @ v, 1e-12), 0, 1)
        dv = p - pa - t[:, None] * v
        if not side and a not in ('head', 'fluke') and not a.startswith('tail'):
            dv[:, 1] *= np.where(dv[:, 1] < 0, 1.6, 1.0)   # 胴・首は、下へは狭く（腹より下の脚を胴へ付けない）
        sc = np.linalg.norm(dv, axis=1) / r
        if side:
            sc[side * p[:, 0] < sp.get('legInner', -.015)] = np.inf
            sc[p[:, 1] > sp['legTop']] = np.inf   # 脚の線は、背の高さより上へは届かない
            sc[(p[:, 2] > sp['legFrontZ']) & (p[:, 1] > .06)] = np.inf   # 首の前に垂れる物（外套・喉袋）を、前脚へ付けない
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
    kj = smooth((z - mo['z0']) / .03) * (1 - smooth((y - line) / .012)) * smooth((y - (line - mo['below'])) / .02) * (1 - smooth((np.abs(x - mo['x0']) - mo['width']) / .02))
    kj *= W[:, J['head']] + W[:, J[f'neck_{X.NN}']] * .5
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
    legs = sum(W[:, J[f'{l}_{b}_{s}']] for s, _ in SIDES for l, bs in (('fore', ('shoulder', 'elbow', 'wrist', 'hand', 'tip')), ('hind', ('hip', 'knee', 'ankle', 'foot', 'tip'))) for b in bs)
    tail = sum(W[:, J[f'tail_{i + 1}']] for i in range(nt)) + W[:, J['fluke']]
    return order.astype(np.uint16), ww.astype(np.float32), {'jawVertices': int((kj > .5).sum()), 'legVertices': int((legs > .5).sum()), 'tailVertices': int((tail > .5).sum())}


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
# 攻撃: 名前 → (長さ tick, 判定の区間)。区間は戦闘データ（bake.py）と同じ。KIND = 名前 → 動きの形（species/<種>.py の ATT）
ATT = {k: (v[1], v[2]) for k, v in MOD.ATT.items()}
KIND = {k: v[0] for k, v in MOD.ATT.items()}
CLIPS = {'idle': 180, 'walk': 120, 'trot': 72, 'sprint': 56, 'limp': 140, 'turn_l': 84, 'turn_r': 84, 'pivot_l': 108, 'pivot_r': 108,
         'roar': 160, 'threat': 130, 'retreat': 110, **{k: v[0] for k, v in ATT.items()},
         'flinch_body': 56, 'topple': 196, 'stun': 144, 'sleep': 180, 'trap': 180, 'paralysis': 144, 'capture': 140, 'death': 198}
LOOP = {'idle', 'walk', 'trot', 'sprint', 'limp', 'stun', 'sleep', 'trap', 'paralysis'}
# 歩き・走り（v0.116.0。D-225）: 足の運びは tools/gaitkit.py（支えの間は足が地面で止まる）。足の動く長さの半分 HALF と、
# 支えの割合から、1 周で進む距離（描画 src/render/beast6Rig.ts の STRIDE と同じ値）を出す。脚の長さに合わせて gaitScale 倍
GAIT_OF = {'walk': 'walk', 'limp': 'walk', 'trot': 'trot', 'sprint': 'sprint'}
HALF = {k: round(v * SP['gaitScale'], 4) for k, v in {'walk': .55, 'limp': .385, 'trot': .66, 'sprint': .77}.items()}
STRIDE = {k: round(gaitkit.stride(h, gaitkit.QUAD[GAIT_OF[k]][1]), 3) for k, h in HALF.items()}
LEGS = [('fore', 'l'), ('fore', 'r'), ('hind', 'l'), ('hind', 'r')]
# 技の移動: 名前 → (距離 m, 向き °, 動き始める tick, 止まる tick)。bake.py が読む（戦闘データの移動の曲線と同じ）
MOVES = MOD.MOVES
# 技で体が進む間の足の運び（tools/gaitkit.py の travel_steps）: 名前 → (1 周の tick, 歩み方, 足を上げる高さ m)
TRAVEL = MOD.TRAVEL
# 後隙の構え（首を下げ、頭を地面の近くへ。息を整える）。三連の息の後は、長く息を整える（長さ 296）
REC = getattr(MOD, 'REC', dict(dy=-.42, pitch=.10, neck=.55, head=.20, jaw=.10))


def env(t, a, b, c, d):
    return float(smooth((t - a) / max(b - a, 1e-9)) * (1 - smooth((t - c) / max(d - c, 1e-9))))


def up(t, a, b):
    return float(smooth((t - a) / max(b - a, 1e-9)))


def params(name, t, D):
    """動き name の、時刻 t（tick）の構え。値は m とラジアン"""
    ph = 2 * PI * t / D
    k = dict(dy=0., dz=0., pitch=0., yaw=0., roll=0., neck=0., nyaw=0., head=0., hyaw=0., jaw=0., tyaw=0., tpitch=0., fluke=0.)
    legs = {lg: dict(off=np.zeros(3), air=0., flat=0.) for lg in LEGS}
    breath = math.sin(2 * PI * t / 120)
    k['dy'] = .03 * breath
    k['neck'] = -.03 * breath
    k['tyaw'] = .05 * math.sin(2 * PI * t / 180)
    k['fluke'] = .08 * math.sin(2 * PI * t / 150)

    def gait(amount, lift=.40, kind='walk', half=None):
        # 支えの間は、足が体の後ろへ同じ速さで下がる（地面で止まる）。振りで上げて前へ戻す
        h = .55 * amount if half is None else half
        for lg, (y, z) in gaitkit.quad_offsets(kind, t / D, h, lift * min(amount, 1.2)).items():
            legs[lg]['off'] = legs[lg]['off'] + np.array([0, y, z])

    def hop(t0, t1, height, back=0.):
        """t0〜t1 の間、4 本の脚で地面を蹴って跳ぶ（重い体なので低く）"""
        u = env(t, t0, (t0 + t1) / 2, (t0 + t1) / 2, t1)
        k['dy'] += height * u
        for lg in LEGS:
            legs[lg]['air'] = max(legs[lg]['air'], u)
            legs[lg]['flat'] = max(legs[lg]['flat'], u * .5)
        crouch = env(t, t0 - 14, t0 - 2, t0, t0 + 6) + env(t, t1 - 2, t1 + 2, t1 + 6, t1 + 20)
        k['dy'] -= .35 * crouch
        k['neck'] += .15 * crouch
        k['tpitch'] += .25 * u
        return u

    if name in ('walk', 'limp', 'turn_l', 'turn_r', 'pivot_l', 'pivot_r', 'trot', 'sprint'):
        amt = {'walk': 1., 'limp': .7, 'turn_l': .7, 'turn_r': .7, 'pivot_l': .8, 'pivot_r': .8, 'trot': 1.2, 'sprint': 1.4}[name]
        if name in HALF:
            gait(amt, kind=GAIT_OF[name], half=HALF[name])
        else:
            gait(amt)   # 向き直り: その場の踏み替え（歩きの足の順）
        k['roll'] = .05 * math.sin(ph) * amt          # 重い体が左右へ揺れる
        k['yaw'] = .04 * math.sin(ph) * amt
        k['dy'] += .07 * abs(math.sin(ph * 2)) * amt - (.12 if name in ('trot', 'sprint') else 0)
        k['tyaw'] += .12 * math.sin(ph + .8) * amt
        k['fluke'] += .15 * math.sin(ph * 2 + .4) * amt
        k['neck'] += .05 * math.sin(ph * 2) + (.15 if name in ('trot', 'sprint') else 0)
        if name == 'sprint':
            k['pitch'] += .05
        if name == 'limp':
            dip = max(0., math.sin(ph + PI * .7))
            k['dy'] -= .22 + .14 * dip
            k['roll'] -= .08 * dip
            k['neck'] += .25 + .08 * dip
            k['tpitch'] -= .15
    if name == 'roar':
        v = env(t, 0, 30, 126, 156)
        k['dy'] += .30 * v; k['pitch'] -= .22 * v; k['neck'] -= .45 * v; k['head'] -= .25 * v; k['jaw'] = .7 * v
        k['tpitch'] += .35 * v; k['fluke'] += .3 * v
        k['hyaw'] = .08 * math.sin(t * .5) * v
        for s in 'lr':
            legs[('fore', s)]['off'] = legs[('fore', s)]['off'] + np.array([0, .25, .15]) * v
            legs[('fore', s)]['air'] = .6 * v
    if name == 'threat':
        v = env(t, 0, 24, 100, 126)
        k['neck'] += .35 * v; k['head'] -= .1 * v; k['jaw'] = .35 * v; k['dy'] -= .18 * v
        k['nyaw'] = .25 * math.sin(2 * PI * t / D) * v
        k['tpitch'] += .3 * v; k['fluke'] += .25 * math.sin(2 * PI * t / 40) * v   # 尾びれを立てて振る
    if name == 'retreat':
        hop(20, 56, 1.0)
        k['pitch'] -= .1 * env(t, 14, 26, 50, 62)
        k['neck'] -= .15 * env(t, 14, 26, 50, 62)
    if name in ATT:
        wins = ATT[name][1]
        s0, e1 = wins[0][0], wins[-1][1]
        kind = KIND[name]
        if kind == 'bite':
            prep = env(t, 0, 18, 30, 40)
            k['neck'] -= .35 * prep; k['head'] -= .2 * prep; k['dz'] -= .4 * prep
            v = env(t, 32, 42, 54, 72)
            k['dz'] += .5 * v; k['dy'] -= .5 * v; k['pitch'] += .1 * v; k['neck'] += 1.0 * v; k['head'] += .15 * v
            k['jaw'] = .55 * env(t, 22, 36, 42, 48) + .1 * env(t, 48, 52, 60, 70)
            for lg in LEGS:
                if lg[0] == 'fore': legs[lg]['off'] = legs[lg]['off'] + np.array([0, .3, .7]) * env(t, 34, 42, 50, 64)
        elif kind == 'sweep':
            # 体を沈め、尾びれを低く寝かせて、その場で一回り（回る角度は bake の SPINS）
            prep = env(t, 0, 30, 50, 62)
            v = env(t, 54, 64, 92, 112)
            k['dy'] -= .25 * prep + .15 * v; k['tyaw'] += .5 * prep - .9 * v; k['tpitch'] -= .35 * v + .1 * prep
            k['fluke'] -= .4 * v
            k['neck'] += .2 * v; k['roll'] += .06 * v
            for lg in LEGS:
                legs[lg]['off'] = legs[lg]['off'] + np.array([0, .3 * abs(math.sin(t * .35)), 0]) * v
        elif kind == 'shoulder':
            # 横への体当たり: 反対へ体を引いてから、肩から横へぶつかる
            d = 1 if name[-1] == 'l' else -1
            prep = env(t, 4, 30, 38, 46)
            hit = env(t, 40, 48, 60, 84)
            k['roll'] += -d * .14 * prep + d * .22 * hit
            k['yaw'] += -d * .18 * prep + d * .45 * hit
            k['dy'] += .12 * prep - .12 * hit
            k['neck'] += .15 * hit; k['nyaw'] -= d * .25 * hit
            k['tyaw'] -= d * .4 * hit
            for s, sd in SIDES:
                lg = ('fore', s)
                if sd == d: legs[lg]['off'] = legs[lg]['off'] + np.array([d * .5, .35, 0]) * hit
        elif kind == 'charge':
            prep = env(t, 0, 20, 40, 52)
            run = env(t, 46, 56, 172, 190)
            k['neck'] += .3 * prep + .35 * run; k['head'] -= .1 * prep; k['jaw'] = .25 * run; k['dy'] -= .3 * prep
            phr = 2 * PI * t / 40
            k['dy'] += run * (.1 * abs(math.sin(phr * 2)) - .15)
            k['roll'] += .06 * math.sin(phr) * run
            k['tyaw'] += .15 * math.sin(phr + .8) * run
            k['fluke'] += .2 * math.sin(phr * 2) * run
            k['pitch'] -= .1 * env(t, 172, 180, 188, 204)
        elif kind in ('spit', 'backspit'):
            shots = [w_[0] for w_ in wins]
            if kind == 'backspit':
                hop(18, 56, 1.1)
                k['pitch'] -= .1 * env(t, 12, 24, 56, 70)
            for i, s in enumerate(shots):
                lead = 34 if i == 0 else 18
                prep = env(t, s - lead, s - 6, s - 2, s + 2)
                v = env(t, s - 2, s + 2, s + 10, s + 26)
                k['neck'] -= .4 * prep; k['head'] -= .3 * prep; k['dy'] += .12 * prep
                k['neck'] += .3 * v; k['head'] += .35 * v; k['jaw'] = max(k['jaw'], .25 * prep, .65 * v)
                k['dz'] -= .3 * v
                k['tpitch'] += .2 * prep
        elif kind == 'tail_slam':
            # 尾びれを高く振り上げ（〜100）、体ごと跳ねて、後ろの地面へ叩きつける（116）。氷が周りに突き出る（bake の HAZARDS）
            rise = env(t, 20, 96, 110, 118)
            slam = env(t, 110, 117, 132, 168)
            k['tpitch'] += 1.0 * rise - .55 * slam
            k['fluke'] += .6 * rise - .5 * slam
            k['pitch'] += .18 * rise - .1 * slam
            k['dy'] += .25 * rise + .35 * env(t, 100, 110, 114, 120) - .3 * slam
            k['neck'] += .3 * rise + .2 * slam; k['head'] -= .15 * rise; k['jaw'] = .4 * rise
            for lg in LEGS:
                if lg[0] == 'hind':
                    legs[lg]['off'] = legs[lg]['off'] + np.array([0, .35, 0]) * env(t, 100, 108, 112, 118)
        elif kind == 'burst':
            # 身を低く構えて体を震わせ（外套・喉袋に溜める）、区間の初めに首を振り上げて、体のまわりへ一気に放つ
            s = s0
            prep = env(t, 0, 40, s - 8, s)
            k['dy'] -= .35 * prep; k['neck'] += .30 * prep; k['head'] += .1 * prep; k['tpitch'] += .3 * prep
            k['roll'] += .035 * math.sin(t * 1.7) * prep; k['yaw'] += .02 * math.sin(t * 2.3) * prep
            k['fluke'] += .3 * math.sin(t * .9) * prep
            v = env(t, s - 6, s + 2, s + 14, s + 44)
            k['dy'] += .25 * v; k['pitch'] -= .12 * v; k['neck'] -= .55 * v; k['head'] -= .3 * v; k['jaw'] = max(k['jaw'], .7 * v)
            k['tpitch'] += .5 * v; k['fluke'] += .5 * v
            for s_ in 'lr':
                legs[('fore', s_)]['off'] = legs[('fore', s_)]['off'] + np.array([0, .25, .1]) * v
                legs[('fore', s_)]['air'] = max(legs[('fore', s_)]['air'], .5 * v)
        elif kind == 'head_slam':
            # 首を高く引き上げ（〜78）、頭の飾りごと前の地面へ振り下ろす（84〜）
            prep = env(t, 10, 62, 76, 84)
            k['neck'] -= .65 * prep; k['head'] -= .35 * prep; k['dy'] += .22 * prep; k['pitch'] -= .14 * prep; k['dz'] -= .35 * prep
            k['tpitch'] += .2 * prep
            v = env(t, 78, 86, 104, 134)
            k['neck'] += 1.15 * v; k['head'] += .4 * v; k['dy'] -= .38 * v; k['pitch'] += .16 * v; k['dz'] += .5 * v
            for lg in LEGS:
                if lg[0] == 'fore': legs[lg]['off'] = legs[lg]['off'] + np.array([0, .3, .6]) * env(t, 70, 80, 84, 96)
        elif kind == 'slide':
            # 腹から雪へ倒れ込み（〜110）、前脚で漕いで長く滑る（110〜196）。止まると起き上がる
            flop = env(t, 40, 104, 200, 236)
            k['dy'] -= .55 * flop; k['pitch'] -= .05 * flop; k['neck'] -= .2 * flop; k['jaw'] = .3 * flop
            k['tpitch'] += .45 * flop; k['fluke'] += .3 * flop
            jump = env(t, 80, 96, 100, 110)
            k['dy'] += .9 * jump; k['pitch'] += .2 * jump
            row = env(t, 112, 122, 184, 196)
            for s, sd in SIDES:
                f = math.sin(2 * PI * (t - 112) / 34 + (0 if sd > 0 else PI))
                legs[('fore', s)]['air'] = max(legs[('fore', s)]['air'], flop)
                legs[('fore', s)]['off'] = legs[('fore', s)]['off'] + flop * np.array([sd * .55, .35, .4]) + row * np.array([0, .25 * max(0, f), .6 * f])
                legs[('hind', s)]['air'] = max(legs[('hind', s)]['air'], flop)
                legs[('hind', s)]['flat'] = max(legs[('hind', s)]['flat'], flop * .7)
                legs[('hind', s)]['off'] = legs[('hind', s)]['off'] + flop * np.array([sd * .35, .5, -.5])
            k['roll'] += .05 * math.sin(2 * PI * (t - 112) / 34) * row
        elif kind == 'press':
            rear = env(t, 10, 60, 70, 78)
            slam = env(t, 74, 78, 92, 120)
            k['pitch'] -= .42 * rear; k['dy'] += 1.2 * rear - .3 * slam; k['tpitch'] -= .35 * rear; k['dz'] -= .4 * rear; k['neck'] -= .3 * rear; k['jaw'] = .45 * rear
            k['neck'] += .35 * slam; k['pitch'] += .12 * slam
            for s in 'lr':
                lg = ('fore', s)
                legs[lg]['air'] = rear
                legs[lg]['off'] = legs[lg]['off'] + np.array([0, .6, .5]) * rear
        # 後隙: 首を下げ、頭を地面の近くで止める（後隙の反撃の区間。bake_narvarg.py が測る）
        # 尾びれの叩きつけの後は、尾びれを地面に伏せたまま息を整える（後隙の反撃は尾びれ）
        R_ = dict(REC, tpitch=-.55, fluke=-.5) if kind == 'tail_slam' else REC
        rec = up(t, e1 + 10, e1 + 28) * (1 - up(t, D - 12, D - 1))
        for key_ in k:
            k[key_] = k[key_] * (1 - rec) + R_.get(key_, 0.) * rec
        for lg in LEGS:
            legs[lg]['off'] = legs[lg]['off'] * (1 - rec)
            legs[lg]['air'] *= 1 - rec
            legs[lg]['flat'] *= 1 - rec
    if name == 'flinch_body':
        v = math.sin(PI * t / D)
        k['neck'] -= .3 * v; k['head'] -= .2 * v; k['roll'] += .08 * v * math.sin(ph * 2); k['dy'] -= .15 * v; k['jaw'] = .4 * v
        k['tpitch'] += .2 * v
    if name in ('topple', 'death', 'capture', 'sleep', 'stun'):
        if name == 'topple':
            v = env(t, 0, D * .2, D * .72, D * .96)
        elif name in ('sleep', 'stun'):
            v = 1.
        else:
            v = up(t, 0, D * .45)
        roll = {'topple': .85, 'death': .85, 'capture': .0, 'sleep': 0., 'stun': .1}[name] * SP.get('toppleSide', 1)   # 倒れる向き（頭が左へ寄った種は、頭の側へ倒す）
        k['roll'] += roll * v
        k['dy'] -= (.5 if name in ('sleep', 'capture') else .3) * v + (.15 if name in ('topple', 'death') else 0) * v
        k['neck'] += (.6 if name in ('sleep', 'capture') else .35) * v
        k['head'] += .2 * v
        k['tyaw'] += (.5 if name == 'sleep' else 0) * v
        k['tpitch'] -= (.5 if name in ('sleep', 'capture') else .2) * v
        k['jaw'] = (.35 if name in ('death', 'topple') else .03) * v
        if name in ('topple', 'death'):
            for lg in LEGS:
                legs[lg]['air'] = v
                kick = .3 * math.sin(t * .5 + {'fore': 0, 'hind': 2}[lg[0]] + (1 if lg[1] == 'l' else 0)) * (1 if name == 'topple' else 0)
                legs[lg]['off'] = legs[lg]['off'] + v * np.array([0, .5 + kick, 0])
        if name in ('sleep', 'capture'):
            for lg in LEGS:   # 脚を畳んで、腹を地面へ下ろす
                legs[lg]['air'] = max(legs[lg]['air'], .5 * v)
                legs[lg]['off'] = legs[lg]['off'] + v * np.array([0, .15, 0])
        if name == 'sleep':
            k['dy'] += .04 * math.sin(2 * PI * t / D)
        if name == 'stun':
            k['hyaw'] = .3 * math.sin(2 * PI * t / D * 2); k['nyaw'] = .15 * math.sin(2 * PI * t / D * 2 + 1)
    if name in ('trap', 'paralysis'):
        f = 8 if name == 'paralysis' else 3
        k['roll'] += .04 * math.sin(ph * f); k['neck'] += .2 + .05 * math.sin(ph * f * 1.3); k['jaw'] = .22; k['dy'] -= .22
        k['fluke'] += .2 * math.sin(ph * f)
    if name in TRAVEL:
        # 体が進む間、足は地面で止まり、振りで次の着く所へ運ぶ（技の移動の曲線と同じ距離）
        dist, _, m0, m1 = MOVES[name]
        cyc, kind, lift = TRAVEL[name]
        s_ = lambda tt: gaitkit.curve_at([[0, 0], [m0, 0], [m1, dist]], tt)
        table, duty = gaitkit.QUAD[kind]
        for lg, (y, z) in gaitkit.travel_steps(t, s_, cyc, table, duty, lift).items():
            legs[lg]['off'] = legs[lg]['off'] + np.array([0, y, z])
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


LIMB = {'fore': ('shoulder', 'elbow', 'wrist'), 'hind': ('hip', 'knee', 'ankle')}


def pose(X, name, t, D):
    k, legs = params(name, t, D)
    J, rest, LOCAL, PARENT = X.J, X.rest, X.LOCAL, X.PARENT
    nb = len(X.BONES)
    q = np.tile(ID, (nb, 1))
    tr = LOCAL.copy()

    def put(n, x=0., y=0., z=0.):
        q[J[n]] = rot(x, y, z)
    tr[J['body']] += np.array([0, k['dy'], k['dz']]) * X.sp['gaitScale']   # 体の上下・前後は、体の大きさに合わせる
    put('body', k['pitch'], k['yaw'], k['roll'])
    put('chest', -k['pitch'] * .2, k['yaw'] * .3)
    put('pelvis', k['pitch'] * .1)
    for i in range(1, X.NN + 1):   # 首の骨へ、等しく分ける
        put(f'neck_{i}', k['neck'] / X.NN, k['nyaw'] / X.NN)
    put('head', k['head'] - .9 * k['neck'] - .7 * k['pitch'], k['hyaw'])   # 首を曲げても、頭の向きはあまり変えない
    put('jaw', k['jaw'] * X.sp['jawOpen'])
    nt = len(X.sp['tail'])
    for i in range(1, nt + 1):
        # 尾の根元ほど上下（tpitch）、先ほど左右（tyaw）に効く。尾は上へ巻いているので、先の節は上下を弱く
        put(f'tail_{i}', k['tpitch'] * (.32 if i <= 2 else .18), k['tyaw'] * (.12 + .06 * i))
    put('fluke', k['fluke'])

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
        if lg['air'] < .5: target[1] = max(target[1], rest[e][1] - .05)
        pa = PARENT[a]
        wp = worlds()[pa]
        tgt = rest[pa] + wp[:3, :3].T @ (target - wp[:3, 3])   # 親の基準の座標へ
        hip, knee, end = rest[a], rest[kk], rest[e]
        v = tgt - hip
        L1, L2 = np.linalg.norm(knee - hip), np.linalg.norm(end - knee)
        length = float(np.clip(np.linalg.norm(v), abs(L1 - L2) + .01, L1 + L2 - .01))
        axis = unit(v)
        # 肘・膝の向き: 基準の姿の向き（前脚の肘は後ろ・後脚の膝は前）を保つ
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


def build(out):
    X = Species()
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
    Nm = X.key.capitalize()
    nodes.append({'name': f'{Nm}_mesh', 'mesh': 0, 'skin': 0})
    skin = {'name': f'{Nm}_rig', 'joints': list(range(nb)), 'skeleton': 0, 'inverseBindMatrices': g.acc(ib, 'MAT4')}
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
    doc = {'asset': {'version': '2.0', 'generator': f'Kari {Nm} (user Hi3D body + Claude rig and motion)'}, 'scene': 0, 'scenes': [{'nodes': [0, nb]}],
           'nodes': nodes, 'skins': [skin], 'meshes': [{'name': Nm, 'primitives': prims}], 'materials': mats, 'textures': textures, 'images': images,
           'samplers': [{'magFilter': 9729, 'minFilter': 9987, 'wrapS': 10497, 'wrapT': 10497}], 'animations': animations,
           'bufferViews': g.views, 'accessors': g.accs, 'buffers': [{'byteLength': len(g.buf)}],
           'extras': {'monsterId': sp['id'], 'quality': 'game', 'sourceSha256': X.digest(), 'triangles': tris, 'weights': wstats,
                      'size': np.round(p.max(0) - p.min(0), 3).tolist(), 'coordinates': 'Y up, +Z forward, metres', 'stride': STRIDE}}
    j = json.dumps(doc, separators=(',', ':')).encode()
    j += b' ' * ((-len(j)) % 4)
    g.buf.extend(b'\0' * ((-len(g.buf)) % 4))
    out.mkdir(parents=True, exist_ok=True)
    f = out / f'{X.key}_game.glb'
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
    a.add_argument('--species', default=KEY)
    x = a.parse_args()
    build(x.out or (P.parent.parent / f'tools/out/{KEY}'))
