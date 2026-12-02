"""★4 の 4 種と ★5 の緊急のムルガント（四足）の体・骨・動きを作り、GLB へ書き出す（Kari（Claude）。v0.118.0）。

  python3 tools/beast4/build_beast.py --species durgand --out tools/out/durgand    → durgand_game.glb と manifest_game.json
  （nazrok・skorva・balkadon・murgant も同じ）

体は、利用者が Hi3D で作ったモデル（species.py の source。骨なし・静止の姿）。ここで前を +Z へ回し（species.py の yaw・dx）、
骨（Species.bones）を置き、皮の重み（weights）を付け、動き（pose）を 60Hz の鍵で書く。作りは tools/wyvern/build_wyvern.py と同じ
（numpy・scipy・Pillow だけ。Blender は要らない）。座標は Y 上・+Z 前・m。+X が体の左。
技は種ごとに違う（下の ATTACKS）。動きは、技の種類（kind）ごとの作り（params の中）を種で共有する。
骨・動きの名前と長さを変えたら、戦闘データを作り直す（npm run <種>:bake）。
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
LEG_NAMES = {'fore': ('shoulder', 'elbow', 'wrist', 'hand', 'tip'), 'hind': ('hip', 'knee', 'ankle', 'foot', 'tip')}
# 右の脚（と左）を、届いた姿の足の位置へ寄せる割合（肩/腰 → 指先）
LEG_SHIFT = (0., .35, .8, 1., 1.)

# ---------------------------------------------------------------- 技（種ごと）
# 名前 → (種類, 長さ tick, 判定の区間, 値)。区間は戦闘データ（bake_beast.py）と同じ
ATTACKS = {
    'durgand': {
        'bite': ('bite', 130, [(42, 54)], {}),
        'claw_l': ('claw', 140, [(46, 58)], {'side': 'l'}), 'claw_r': ('claw', 140, [(46, 58)], {'side': 'r'}),
        'claw_combo': ('combo', 200, [(46, 58), (88, 100)], {}),
        'charge': ('charge', 250, [(50, 170)], {}),
        'rear_slam': ('rear_slam', 200, [(96, 108)], {'height': 1.0}),
        'press': ('press', 220, [(104, 118)], {'height': 2.2}),
        'sac_blast': ('blast', 230, [(132, 146)], {}),
    },
    'nazrok': {
        'bite': ('bite', 130, [(42, 54)], {}),
        'claw_l': ('claw', 140, [(46, 58)], {'side': 'l'}), 'claw_r': ('claw', 140, [(46, 58)], {'side': 'r'}),
        'tail_swing': ('tail_swing', 180, [(60, 96)], {}),
        'charge': ('charge', 260, [(52, 180)], {}),
        'snort_jet': ('breath', 170, [(72, 80)], {}),
        'snort_triple': ('breath', 236, [(70, 76), (104, 110), (138, 144)], {}),
        'rear_slam': ('rear_slam', 200, [(96, 108)], {'height': .9}),
    },
    'skorva': {
        'bite': ('bite', 132, [(38, 50)], {}),
        'claw_l': ('claw', 138, [(42, 54)], {'side': 'l'}), 'claw_r': ('claw', 138, [(42, 54)], {'side': 'r'}),
        'sting': ('sting', 150, [(56, 66)], {}),
        'sting_combo': ('sting', 250, [(56, 66), (102, 112), (148, 158)], {}),
        'tail_swing': ('tail_swing', 170, [(56, 92)], {}),
        'poison_spit': ('breath', 170, [(72, 80)], {}),
        'leap': ('leap', 200, [(90, 104)], {'height': 2.6}),
        'venom_slam': ('sting_slam', 210, [(104, 114)], {}),
    },
    'balkadon': {
        'bite': ('bite', 136, [(44, 56)], {}),
        'claw_l': ('claw', 146, [(48, 60)], {'side': 'l'}), 'claw_r': ('claw', 146, [(48, 60)], {'side': 'r'}),
        'shoulder_ram': ('charge', 260, [(54, 180)], {'ram': True}),
        'rear_slam': ('rear_slam', 220, [(110, 122)], {'height': 1.1}),
        'fire_breath': ('breath', 180, [(78, 86)], {}),
        'tail_swing': ('tail_swing', 190, [(64, 100)], {}),
        'press': ('press', 230, [(110, 124)], {'height': 1.8}),
    },
    # 菌甲獣（★5 へ上がる緊急。v0.123.0）: 重い。立ち上がりは低く、のしかかりは低く跳ぶ。甲の胞子で麻痺
    'murgant': {
        'headbutt': ('bite', 140, [(46, 58)], {}),
        'claw_l': ('claw', 150, [(50, 62)], {'side': 'l'}), 'claw_r': ('claw', 150, [(50, 62)], {'side': 'r'}),
        'stomp_combo': ('combo', 210, [(50, 62), (94, 106)], {}),
        'charge': ('charge', 270, [(56, 184)], {'ram': True}),
        'rear_slam': ('rear_slam', 230, [(116, 128)], {'height': .75}),
        'press': ('press', 240, [(116, 130)], {'height': 1.2}),
        'spore_burst': ('blast', 240, [(140, 154)], {}),
        'spore_breath': ('breath', 180, [(78, 86)], {}),
    },
}
BASE_CLIPS = {'idle': 180, 'walk': 110, 'trot': 66, 'sprint': 52, 'limp': 130, 'turn_l': 84, 'turn_r': 84, 'pivot_l': 108, 'pivot_r': 108,
              'roar': 160, 'threat': 130, 'retreat': 100,
              'flinch_body': 56, 'topple': 196, 'stun': 144, 'sleep': 180, 'trap': 180, 'paralysis': 144, 'capture': 140, 'death': 198}
LOOP = {'idle', 'walk', 'trot', 'sprint', 'limp', 'stun', 'sleep', 'trap', 'paralysis'}
# 歩き・走り（v0.118.0。tools/gaitkit.py = 支えの間は足が地面で止まる歩み。docs/spec.md の 50.1）。
# 足の動く長さの半分 HALF（全長 8m ほどの体 = S / 5 が 1 の時の m。種の大きさで掛ける）と、支えの割合から歩幅を出す。
# 歩幅は種ごとに違うので、GLB の extras.stride に書き、描画（src/render/beastRig.ts）はそれを読む
HALF = {'walk': .85, 'limp': .6, 'trot': 1.05, 'sprint': 1.15}
GAIT_OF = {'walk': 'walk', 'limp': 'walk', 'trot': 'trot', 'sprint': 'sprint'}


def stride_of(key):
    u = SPECIES[key]['S'] / 5.0
    return {k: round(gaitkit.stride(h * u, gaitkit.QUAD[GAIT_OF[k]][1]), 3) for k, h in HALF.items()}


def moves_of(key):
    """技の移動: 名前 → (距離 m, 向き °, 動き始める tick, 止まる tick)。戦闘データ（bake_beast.py）はここから読む（足の運びにも使う）"""
    u = SPECIES[key]['S'] / 5.0
    out = {'retreat': (6.0 * u, 180, 12, 52)}
    for name, (kind, D, wins, opt) in ATTACKS[key].items():
        s0, e1 = wins[0][0], wins[-1][1]
        if kind == 'bite': out[name] = (1.6 * u, 0, s0 - 10, s0 + 6)
        elif kind in ('claw', 'combo'): out[name] = (.8 * u, 0, s0 - 6, e1)
        elif kind == 'charge': out[name] = ((19.0 if opt.get('ram') else 17.0) * u, 0, s0, wins[0][1])
        elif kind == 'press': out[name] = (6.0 * u, 0, s0 - 40, s0)
        elif kind == 'leap': out[name] = (9.0 * u, 0, s0 - 34, s0 + 2)
        elif kind == 'sting': out[name] = (1.0 * u, 0, s0 - 6, e1)
    return {k: (round(v[0], 3), *v[1:]) for k, v in out.items()}


# 技で体が進む間の足の運び（tools/gaitkit.py の travel_steps）: 技の種類 → (1 周の tick, 歩み方, 足を上げる高さ。S / 5 = 1 の時の m)
TRAVEL = {'bite': (26, 'walk', .35), 'claw': (26, 'walk', .3), 'combo': (26, 'walk', .3), 'charge': (40, 'sprint', .6),
          'press': (24, 'trot', .45), 'leap': (24, 'trot', .45), 'sting': (26, 'walk', .3), 'retreat': (26, 'trot', .45)}
LEGS = [('fore', 'l'), ('fore', 'r'), ('hind', 'l'), ('hind', 'r')]
# 後隙の構え（頭を下げ、低くかがんで止まる）
REC = dict(dy=-.35, pitch=.08, neck=.45, head=.18, jaw=.10)


def clips(key):
    return {**BASE_CLIPS, **{k: v[1] for k, v in ATTACKS[key].items()}}


class Species:
    def __init__(self, key):
        self.key = key
        self.sp = sp = SPECIES[key]
        self.S, self.G = sp['S'], sp['ground']
        self.ATT = ATTACKS[key]
        self.CLIPS = clips(key)
        tr = sp['trunk']
        bones = [('root', None, (0, self.G, 0))]
        bones += [('body', 'root', tr['body']), ('pelvis', 'body', tr['pelvis']), ('chest', 'body', tr['chest']),
                  ('neck_1', 'chest', tr['neck_1']), ('neck_2', 'neck_1', tr['neck_2']), ('head', 'neck_2', tr['head']),
                  ('snout', 'head', tr['snout']), ('jaw', 'head', tr['jaw']), ('lip', 'jaw', tr['lip'])]
        for i, p in enumerate(sp['tail']):
            bones.append((f'tail_{i + 1}', 'pelvis' if i == 0 else f'tail_{i}', p))
        nt = len(sp['tail'])
        tip = sp.get('tailTip') or tuple(np.array(sp['tail'][-1]) * 2 - np.array(sp['tail'][-2]))
        bones.append(('tail_tip', f'tail_{nt}', tuple(tip)))
        for s, d in SIDES:
            for limb, parent in (('fore', 'chest'), ('hind', 'pelvis')):
                tmpl = [np.array(p, float) * [d, 1, 1] for p in sp[limb]]
                fx, fz = sp['feet'][f'{limb}_{s}']
                delta = np.array([fx - tmpl[3][0], 0, fz - tmpl[3][2]])
                prev = parent
                for nm, p, w in zip(LEG_NAMES[limb], tmpl, LEG_SHIFT):
                    bones.append((f'{limb}_{nm}_{s}', prev, tuple(p + delta * w)))
                    prev = f'{limb}_{nm}_{s}'
        if 'sacs' in sp:
            c = sp['sacs']['center']
            for s, d in SIDES:
                bones.append((f'sac_{s}', 'neck_1', (d * c[0], c[1], c[2])))
        self.BONES = bones
        self.NAMES = [b[0] for b in bones]
        self.J = {n: i for i, n in enumerate(self.NAMES)}
        self.PARENT = [self.J[b[1]] if b[1] else -1 for b in bones]
        self.rest = np.array([self.mp(*b[2]) for b in bones])
        self.rest[0] = 0
        self.LOCAL = np.array([self.rest[i] - (self.rest[self.PARENT[i]] if self.PARENT[i] >= 0 else 0) for i in range(len(bones))])
        self.NT = nt

    def mp(self, x, y, z):
        """骨の表の座標（前へ回した後・長さは届いたまま）→ ゲームの座標（m）"""
        return np.array([x * self.S, (y - self.G) * self.S, z * self.S])

    def at(self, name):
        return np.array(self.BONES[self.J[name]][2], float)

    def digest(self):
        h = hashlib.sha256()
        for f in (P / 'build_beast.py', P / 'species.py', P.parent / 'gaitkit.py', self.sp['source']):
            h.update(f.name.encode()); h.update(f.read_bytes())
        h.update(self.key.encode())
        return h.hexdigest()


def digest(key):
    return Species(key).digest()


# ---------------------------------------------------------------- 届いたモデルを読む
def read_glb(path, yaw, dx):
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
    t = math.radians(yaw)   # Y の回りに yaw 度（体の前を +Z へ）
    p = np.stack([p[:, 0] * math.cos(t) + p[:, 2] * math.sin(t) - dx, p[:, 1], -p[:, 0] * math.sin(t) + p[:, 2] * math.cos(t)], 1)
    return (p, acc(pr['indices']).reshape(-1, 3).astype(np.int64), acc(pr['attributes']['TEXCOORD_0']).astype(np.float64),
            image(mat['baseColorTexture']['index']), image(mat['metallicRoughnessTexture']['index']))


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def weld_key(p):
    return np.unique(np.round(p, 6), axis=0, return_inverse=True)[1].ravel()


def weights(X, p, faces):
    """皮の重み（4 本まで）。p は骨の表の座標（前へ回した後・長さは届いたまま）。
    骨の線（区間）ごとに「線からの近さ ÷ その線の太さ」を測り、いちばん近い線の近くだけを混ぜ、皮の上で 4 回ならす（wyvern と同じ）。"""
    sp = X.sp
    n, B = len(p), len(X.BONES)
    gi = sp['girth']
    k = gi['leg']
    J, at = X.J, X.at
    segs = []   # (骨 a, 骨 b か None（a だけ）, 端 a, 端 b, 太さ, 側)

    def seg(a, b, r, side=0, pb=None):
        segs.append((a, b, at(a), at(b) if pb is None else np.array(pb, float), r, side))
    seg('pelvis', 'body', (gi['pelvis'] + gi['body']) / 2)
    seg('body', 'chest', (gi['body'] + gi['chest']) / 2)
    seg('chest', 'neck_1', (gi['chest'] + gi['neck']) / 2)
    seg('neck_1', 'neck_2', gi['neck'])
    seg('neck_2', 'head', gi['neck'])
    segs.append(('head', None, at('head'), at('snout'), gi['head'], 0))
    seg('pelvis', 'tail_1', (gi['pelvis'] + gi['tail'][0]) / 2)
    for i in range(1, X.NT):
        seg(f'tail_{i}', f'tail_{i + 1}', gi['tail'][i])
    segs.append((f'tail_{X.NT}', None, at(f'tail_{X.NT}'), at('tail_tip'), gi['tail'][-1], 0))
    for s, d in SIDES:
        for a, b, r in (('fore_shoulder', 'fore_elbow', .065), ('fore_elbow', 'fore_wrist', .05), ('fore_wrist', 'fore_hand', .045),
                        ('hind_hip', 'hind_knee', .085), ('hind_knee', 'hind_ankle', .06), ('hind_ankle', 'hind_foot', .045)):
            seg(f'{a}_{s}', f'{b}_{s}', r * k, d)
        for limb, a in (('fore', 'fore_hand'), ('hind', 'hind_foot')):
            segs.append((f'{a}_{s}', None, at(f'{a}_{s}'), at(f'{limb}_tip_{s}'), .05 * k, d))
    # 体の真ん中の線（x）: 胴・首・尾の骨の x を、z で引く（届いた姿が少し曲がっている種のため）
    line = sorted([(at(nm)[2], at(nm)[0]) for nm in ('pelvis', 'body', 'chest', 'neck_1', 'neck_2', 'head', 'snout')] +
                  [(at(f'tail_{i + 1}')[2], at(f'tail_{i + 1}')[0]) for i in range(X.NT)])
    mid = np.interp(p[:, 2], [a for a, _ in line], [b for _, b in line])
    S_ = np.full((len(segs), n), np.inf)
    T_ = np.zeros((len(segs), n))
    for i, (a, b, pa, pb, r, side) in enumerate(segs):
        v = pb - pa
        t = np.clip((p - pa) @ v / max(v @ v, 1e-12), 0, 1)
        dv = p - pa - t[:, None] * v
        if not side and a not in ('head',):
            dv[:, 1] *= np.where(dv[:, 1] < 0, 1.6, 1.0)   # 胴・首・尾は、下へは狭く（腹より下の足先を胴へ付けない）
        sc = np.linalg.norm(dv, axis=1) / r
        if side:
            sc[side * (p[:, 0] - mid) < -.015] = np.inf
        S_[i], T_[i] = sc, t
    smin = S_.min(0)
    E = np.exp(-(S_ - smin) / .10) * (S_ < smin + .35)
    E /= E.sum(0, keepdims=True)
    W = np.zeros((n, B))
    for i, (a, b, pa, pb, r, side) in enumerate(segs):
        u = smooth(T_[i]) if b else np.zeros(n)
        W[:, J[a]] += E[i] * (1 - u)
        if b: W[:, J[b]] += E[i] * u
    z, y, x = p[:, 2], p[:, 1], p[:, 0]
    stats = {}
    # --- のどの袋（轟嚢熊）: 左右の楕円の中 ---
    if 'sacs' in sp:
        c, rr = np.array(sp['sacs']['center']), np.array(sp['sacs']['radius'])
        tot = np.zeros(n)
        for s, d in SIDES:
            e = np.sqrt(((x - d * c[0]) / rr[0]) ** 2 + ((y - c[1]) / rr[1]) ** 2 + ((z - c[2]) / rr[2]) ** 2)
            ks = (1 - smooth((e - .85) / .4)) * (d * (x - mid) > -.02)
            W *= (1 - ks[:, None]); W[:, J[f'sac_{s}']] += ks
            tot += ks
        stats['sacVertices'] = int((tot > .5).sum())
    # --- 下あご: 頭の前で、口の線より下 ---
    mo = sp['mouth']
    lz, ly = zip(*mo['line'])
    lin = np.interp(z, lz, ly)
    hx = at('head')[0]
    kj = smooth((z - mo['z0']) / .03) * (1 - smooth((y - lin) / .012)) * smooth((y - (lin - mo['below'])) / .02) * (1 - smooth((np.abs(x - hx) - mo['width']) / .02))
    kj *= W[:, J['head']] + W[:, J['neck_2']] * .5
    W *= (1 - kj[:, None]); W[:, J['jaw']] += kj
    stats['jawVertices'] = int((kj > .5).sum())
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
    legw = sum(W[:, J[f'{l}_{b}_{s}']] for s, _ in SIDES for l in LEG_NAMES for b in LEG_NAMES[l])
    stats['legVertices'] = int((legw > .5).sum())
    return order.astype(np.uint16), ww.astype(np.float32), stats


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
def env(t, a, b, c, d):
    return float(smooth((t - a) / max(b - a, 1e-9)) * (1 - smooth((t - c) / max(d - c, 1e-9))))


def up(t, a, b):
    return float(smooth((t - a) / max(b - a, 1e-9)))


GAIT_PHASE = {('fore', 'l'): 0, ('hind', 'r'): PI / 2, ('fore', 'r'): PI, ('hind', 'l'): 3 * PI / 2}


def travel(X, name, t, legs):
    """技で体が進む間（技の移動の曲線）、地面の足をワールドで止め、振りで次の着く所へ運ぶ（v0.118.0。gaitkit。50.1）。空にある脚には足さない"""
    mv = moves_of(X.key)
    kind = 'retreat' if name == 'retreat' else X.ATT[name][0] if name in X.ATT else None
    if name not in mv or kind not in TRAVEL: return
    dist, ang, m0, m1 = mv[name]
    sgn = -1 if ang == 180 else 1
    s = lambda tt: sgn * gaitkit.curve_at([[0, 0], [m0, 0], [m1, dist]], tt)
    cyc, gk, lift = TRAVEL[kind]
    table, duty = gaitkit.QUAD[gk]
    for lg, (y, z) in gaitkit.travel_steps(t, s, cyc, table, duty, lift * X.S / 5.0).items():
        w = 1 - legs[lg]['air']
        legs[lg]['off'] = legs[lg]['off'] + w * np.array([0, y, z])


def params(X, name, t, D):
    """動き name の、時刻 t（tick）の構え。値は m とラジアン（長さは体の大きさ S / 5 で掛ける）"""
    u = X.S / 5.0   # 動きの長さの目安（全長 8m ほどの体 = 1）
    ph = 2 * PI * t / D
    k = dict(dy=0., dz=0., pitch=0., yaw=0., roll=0., neck=0., nyaw=0., head=0., hyaw=0., jaw=0., tyaw=0., tpitch=0., tcurl=0., sac=1.)
    legs = {lg: dict(off=np.zeros(3), air=0., flat=0.) for lg in LEGS}
    breath = math.sin(2 * PI * t / 120)
    k['dy'] = .03 * breath * u
    k['neck'] = -.03 * breath
    k['tyaw'] = .06 * math.sin(2 * PI * t / 180)
    k['sac'] = 1 + .04 * breath

    def gait(half, kind='walk', lift=.42):
        """足の運び（tools/gaitkit.py）: 支えの間は足が地面で止まり、振りで前へ戻す。half = 足の動く長さの半分（S / 5 = 1 の時の m）"""
        for lg, (y, z) in gaitkit.quad_offsets(kind, t / D, half * u, lift * u).items():
            legs[lg]['off'] = legs[lg]['off'] + np.array([0, y, z])

    def hop(t0, t1, height, crouch=.4, slam=0., tuck=.6):
        """t0 で跳び、t1 で着く。足は空中で体に付いていく"""
        pre = env(t, t0 - 22, t0 - 6, t0 - 2, t0 + 4)
        air = up(t, t0 - 2, t0 + 4) * (1 - up(t, t1 - 3, t1 + 1))
        w = np.clip((t - t0) / max(t1 - t0, 1), 0, 1)
        land = env(t, t1 - 2, t1 + 2, t1 + 6, t1 + 22)
        k['dy'] += u * (-crouch * pre + height * 4 * w * (1 - w) * (1 if t0 <= t <= t1 else 0) - (.3 + slam) * land)
        k['pitch'] += -.15 * pre + (-.18 + .36 * w) * air * .8 + .08 * land
        for lg in LEGS:
            legs[lg]['air'] = max(legs[lg]['air'], air)
            legs[lg]['flat'] = max(legs[lg]['flat'], air * .6)
            legs[lg]['off'] = legs[lg]['off'] + air * u * np.array([0, -.1, (-.35 if lg[0] == 'hind' else .45) * tuck])
        return air

    def rear(t0, t1, t2, t3, height):
        """後脚で立ち上がる（t0〜t1）、t2〜t3 で前脚を叩きつける。返り値 = 立ち上がりの量・叩きつけの量"""
        r = env(t, t0, t1, t2, t2 + 4)
        s = env(t, t2, t2 + 4, t3, t3 + 26)
        k['pitch'] -= .55 * r * height
        k['dy'] += u * (1.1 * r * height - .3 * s)
        k['dz'] -= u * .5 * r * height
        k['neck'] -= .25 * r; k['jaw'] = max(k['jaw'], .5 * r)
        k['tpitch'] += .9 * r * height   # 尾を上げる（体を起こすと、尾の付け根が下がるので）
        k['neck'] += .35 * s; k['pitch'] += .1 * s
        for sd in 'lr':
            lg = ('fore', sd)
            legs[lg]['air'] = max(legs[lg]['air'], r)
            legs[lg]['off'] = legs[lg]['off'] + u * np.array([0, .7, .6]) * r
        return r, s

    if name in ('walk', 'limp', 'turn_l', 'turn_r', 'pivot_l', 'pivot_r', 'trot', 'sprint'):
        amt = {'walk': 1., 'limp': .7, 'turn_l': .7, 'turn_r': .7, 'pivot_l': .8, 'pivot_r': .8, 'trot': 1.25, 'sprint': 1.5}[name]
        gk = name if name in ('trot', 'sprint') else 'walk'
        gait(HALF.get(name, .5), gk, lift={'walk': .42, 'trot': .52, 'sprint': .65}[gk] * (.8 if name == 'limp' else 1))
        k['roll'] = .04 * math.sin(ph) * amt
        k['yaw'] = .05 * math.sin(ph) * amt
        k['dy'] += u * (.08 * abs(math.sin(ph * 2)) * amt - (.12 if name in ('trot', 'sprint') else 0))
        k['tyaw'] += .14 * math.sin(ph + .8) * amt
        k['neck'] += .04 * math.sin(ph * 2) + (.12 if name in ('trot', 'sprint') else 0)
        if name == 'sprint':
            k['pitch'] += .05
        if name == 'limp':
            dip = max(0., math.sin(ph + PI * .7))
            k['dy'] -= u * (.22 + .12 * dip)
            k['roll'] -= .08 * dip
            k['neck'] += .22 + .08 * dip
    if name == 'roar':
        v = env(t, 0, 30, 126, 156)
        k['dy'] += u * .3 * v; k['pitch'] -= .18 * v; k['neck'] -= .4 * v; k['head'] -= .25 * v; k['jaw'] = .85 * v
        k['tpitch'] += .3 * v; k['sac'] = 1 + .45 * v
        k['hyaw'] = .08 * math.sin(t * .5) * v
    if name == 'threat':
        v = env(t, 0, 24, 100, 126)
        k['neck'] += .3 * v; k['head'] -= .1 * v; k['jaw'] = .35 * v; k['dy'] -= u * .2 * v
        k['nyaw'] = .25 * math.sin(2 * PI * t / D) * v
        k['tcurl'] += .15 * v; k['sac'] = 1 + .25 * v
        for i, s in enumerate('lr'):
            st = env(t, 20 + 30 * i, 30 + 30 * i, 38 + 30 * i, 46 + 30 * i)
            legs[('fore', s)]['off'] = legs[('fore', s)]['off'] + u * np.array([0, .35, .2]) * st
    if name == 'retreat':
        hop(14, 50, 1.0, crouch=.35)
        k['dz'] += 0
        k['pitch'] -= .1 * env(t, 10, 20, 44, 56)
    if name in X.ATT:
        kind, _, wins, opt = X.ATT[name]
        s0, e1 = wins[0][0], wins[-1][1]
        if kind == 'bite':
            prep = env(t, 0, 18, s0 - 10, s0 - 2)
            k['neck'] -= .3 * prep; k['head'] -= .2 * prep; k['dz'] -= u * .35 * prep
            v = env(t, s0 - 10, s0, e1, e1 + 18)
            k['dz'] += u * .6 * v; k['dy'] -= u * .35 * v; k['pitch'] += .1 * v; k['neck'] += .7 * v; k['head'] += .15 * v
            k['jaw'] = .75 * env(t, s0 - 20, s0 - 6, s0, s0 + 6) + .1 * env(t, s0 + 6, s0 + 10, e1 + 6, e1 + 16)
            for lg in LEGS:
                if lg[0] == 'fore': legs[lg]['off'] = legs[lg]['off'] + u * np.array([0, .25, .6]) * env(t, s0 - 8, s0, e1 - 4, e1 + 10)
        elif kind in ('claw', 'combo'):
            hits = [(opt['side'], wins[0][0])] if kind == 'claw' else [('l', wins[0][0]), ('r', wins[1][0])]
            for s, h in hits:
                d = 1 if s == 'l' else -1
                raise_ = env(t, h - 40, h - 14, h - 6, h)
                sw = env(t, h - 6, h + 2, h + 12, h + 30)
                k['roll'] += -d * .14 * raise_ + d * .12 * sw
                k['yaw'] += d * .1 * raise_ - d * .28 * sw
                k['dy'] += u * (.25 * raise_ - .1 * sw)
                k['neck'] -= .15 * raise_; k['jaw'] = max(k['jaw'], .3 * raise_)
                lg = ('fore', s)
                legs[lg]['air'] = max(legs[lg]['air'], raise_, sw)
                legs[lg]['off'] = legs[lg]['off'] + u * (np.array([d * .35, 1.1, .4]) * raise_ + np.array([-d * .9, .35, 1.0]) * sw)
        elif kind == 'charge':
            s1 = wins[0][1]
            prep = env(t, 0, 20, s0 - 10, s0 + 2)
            run = env(t, s0 - 6, s0 + 4, s1 - 4, s1 + 14)
            ram = opt.get('ram', False)
            k['neck'] += (.25 * prep + (.15 if ram else .35) * run); k['head'] -= .1 * prep; k['jaw'] = (.1 if ram else .35) * run; k['dy'] -= u * .3 * prep
            k['roll'] += (.18 if ram else 0) * run     # 肩の甲殻を前へ出す（体を傾ける）
            k['yaw'] += (.22 if ram else 0) * run
            for lg in LEGS:
                if lg[0] == 'fore': legs[lg]['off'] = legs[lg]['off'] + u * np.array([0, 0, -.3]) * prep   # 前脚で地面を掻く
            # 脚は、技の移動に合わせて踏み替える（下の travel）
            k['dy'] += u * run * (.1 * abs(math.sin(2 * PI * t / 20)) - .12)
            k['tyaw'] += .15 * math.sin(2 * PI * t / 40 + .8) * run
            k['pitch'] -= .1 * env(t, s1 - 4, s1 + 4, s1 + 12, s1 + 28)
        elif kind == 'rear_slam':
            h = opt.get('height', 1.)
            rear(10, s0 - 30, s0 - 6, e1, h)
        elif kind == 'press':
            air = hop(s0 - 40, s0, opt.get('height', 2.), crouch=.6, slam=.25, tuck=.3)
            k['pitch'] -= .1 * air
            k['jaw'] = .4 * env(t, s0 - 44, s0 - 30, s0, s0 + 8)
            for lg in LEGS:
                legs[lg]['off'] = legs[lg]['off'] + air * u * np.array([(.4 if lg[1] == 'l' else -.4), .1, 0])
        elif kind == 'leap':
            air = hop(s0 - 34, s0 + 2, opt.get('height', 2.), crouch=.55, slam=.1, tuck=1.)
            k['neck'] -= .2 * air; k['jaw'] = .6 * env(t, s0 - 30, s0 - 12, s0 + 4, s0 + 14)
            k['tcurl'] += .25 * air
            for s in 'lr':
                legs[('fore', s)]['off'] = legs[('fore', s)]['off'] + air * u * np.array([0, .4, .6])
        elif kind == 'breath':
            shots = [w_[0] for w_ in wins]
            for i, s in enumerate(shots):
                lead = 36 if i == 0 else 20
                prep = env(t, s - lead, s - 6, s - 2, s + 2)
                v = env(t, s - 2, s + 2, s + 10, s + 26)
                k['neck'] -= .35 * prep; k['head'] -= .25 * prep; k['dy'] += u * .12 * prep; k['dz'] -= u * .2 * prep
                k['neck'] += .3 * v; k['head'] += .3 * v; k['jaw'] = max(k['jaw'], .25 * prep, .7 * v)
                k['dz'] += u * .2 * v
                k['sac'] = max(k['sac'], 1 + .3 * prep)
        elif kind == 'tail_swing':
            prep = env(t, 0, 30, s0 - 8, s0 + 2)
            v = env(t, s0 - 6, s0 + 4, e1 - 4, e1 + 16)
            k['dy'] -= u * (.2 * prep + .12 * v); k['tyaw'] += .5 * prep - .9 * v; k['tpitch'] -= .1 * v
            k['neck'] += .2 * v; k['roll'] += .06 * v
            for lg in LEGS:
                legs[lg]['off'] = legs[lg]['off'] + u * np.array([0, .3 * abs(math.sin(t * .35)), 0]) * v
        elif kind == 'blast':
            fill = up(t, 24, s0 - 6)
            v = env(t, s0 - 4, s0, e1, e1 + 22)
            k['sac'] = 1 + .9 * fill * (1 - up(t, s0, s0 + 8)) + .1 * v
            k['dy'] += u * .3 * env(t, 20, 70, s0, s0 + 20); k['pitch'] -= .22 * env(t, 20, 70, s0 - 2, s0 + 10)
            k['neck'] -= .3 * env(t, 20, 70, s0 - 2, s0 + 6)
            k['jaw'] = .2 * env(t, 30, 70, s0 - 10, s0 - 2) + 1.0 * v
            k['neck'] += .35 * v; k['head'] -= .25 * v; k['dz'] += u * .25 * v
            for s in 'lr':
                legs[('fore', s)]['off'] = legs[('fore', s)]['off'] + u * np.array([0, .3, 0]) * env(t, 40, 60, s0 - 6, s0) + u * np.array([0, 0, .3]) * v
            if 'sacs' not in X.sp:   # 菌甲獣: 袋が無いので、甲を揺すって胞子を振り落とす
                k['roll'] += .07 * math.sin(t * .9) * (env(t, 40, 70, s0, s0 + 4) + v)
        elif kind == 'sting':
            for i, (s, e) in enumerate(wins):
                lead = 40 if i == 0 else 30
                prep = env(t, s - lead, s - 8, s - 4, s)
                v = env(t, s - 4, s + 2, e, e + 16)
                k['tcurl'] += -.3 * prep + 1.0 * v       # 尾を後ろへ引いてから、頭の上を越えて前へ刺す
                k['tpitch'] += .1 * v
                k['dy'] -= u * .15 * (prep + v); k['dz'] += u * .5 * v; k['pitch'] += .06 * v; k['neck'] += .2 * v; k['head'] -= .1 * prep
        elif kind == 'sting_slam':
            r = env(t, 20, s0 - 30, s0 - 10, s0)
            v = env(t, s0 - 8, s0 + 2, e1, e1 + 30)
            k['tcurl'] += -.4 * r + 1.15 * v
            k['tpitch'] += .3 * r - .15 * v
            k['pitch'] -= .1 * r; k['dy'] += u * (.15 * r - .25 * v); k['neck'] += .25 * v
            k['jaw'] = .4 * r
        # 後隙: 頭を下げ、低くかがんで止まる（後隙の反撃の区間。bake_beast.py が測る）
        rec = up(t, e1 + 12, e1 + 30) * (1 - up(t, D - 12, D - 1))
        for key_ in k:
            base = REC.get(key_, 1. if key_ == 'sac' else 0.)
            k[key_] = k[key_] * (1 - rec) + (base * (u if key_ in ('dy', 'dz') else 1)) * rec
        for lg in LEGS:
            legs[lg]['off'] = legs[lg]['off'] * (1 - rec)
            legs[lg]['air'] *= 1 - rec
            legs[lg]['flat'] *= 1 - rec
    travel(X, name, t, legs)
    if name == 'flinch_body':
        v = math.sin(PI * t / D)
        k['neck'] -= .3 * v; k['head'] -= .2 * v; k['roll'] += .08 * v * math.sin(ph * 2); k['dy'] -= u * .15 * v; k['jaw'] = .45 * v
    if name in ('topple', 'death', 'capture', 'sleep', 'stun'):
        if name == 'topple':
            v = env(t, 0, D * .2, D * .72, D * .96)
        elif name in ('sleep', 'stun'):
            v = 1.
        else:
            v = up(t, 0, D * .45)
        roll = {'topple': .85, 'death': .9, 'capture': .0, 'sleep': 0., 'stun': .1}[name]
        k['roll'] += roll * v
        k['dy'] -= u * {'sleep': .6, 'capture': .6, 'stun': .35, 'topple': .05, 'death': .1}[name] * v
        k['neck'] += (.55 if name in ('sleep', 'capture') else .3) * v
        k['head'] += .2 * v
        k['tyaw'] += (.6 if name == 'sleep' else 0) * v
        k['jaw'] = (.4 if name in ('death', 'topple') else .03) * v
        k['sac'] = 1 - .15 * v
        if name in ('topple', 'death'):
            for lg in LEGS:
                legs[lg]['air'] = v
                kick = .3 * math.sin(t * .5 + {'fore': 0, 'hind': 2}[lg[0]] + (1 if lg[1] == 'l' else 0)) * (1 if name == 'topple' else 0)
                legs[lg]['off'] = legs[lg]['off'] + v * u * np.array([0, .5 + kick, 0])
        if name == 'sleep':
            k['dy'] += u * .04 * math.sin(2 * PI * t / D)
        if name == 'stun':
            k['hyaw'] = .3 * math.sin(2 * PI * t / D * 2); k['nyaw'] = .15 * math.sin(2 * PI * t / D * 2 + 1)
    if name in ('trap', 'paralysis'):
        f = 8 if name == 'paralysis' else 3
        k['roll'] += .04 * math.sin(ph * f); k['neck'] += .2 + .05 * math.sin(ph * f * 1.3); k['jaw'] = .25; k['dy'] -= u * .25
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


# 尾の針で刺す時の、尾の骨ごとの回し方（tcurl = 1 の時。付け根から先へ 7 段。毒尾蜥の尾は 7 本）。
# 付け根を前へ倒し、先の巻きを少しほどいて、針を背の上から体の真ん中へ振り下ろす（届いた姿の尾で、針が最も前へ出る組を探した値）
STING = (.5, .5, -.1, -.1, -.3, -.3, -.3)
LIMB = {'fore': ('shoulder', 'elbow', 'wrist'), 'hind': ('hip', 'knee', 'ankle')}


def pose(X, name, t, D):
    k, legs = params(X, name, t, D)
    J, rest, LOCAL, PARENT = X.J, X.rest, X.LOCAL, X.PARENT
    nb = len(X.BONES)
    q = np.tile(ID, (nb, 1))
    tr = LOCAL.copy()
    sc = np.ones((nb, 3))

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
    for i in range(1, X.NT + 1):
        # tcurl: 尾の針で刺す（毒尾蜥）。正で、付け根を持ち上げ、先の巻きをほどいて、針を頭の上の前へ出す
        put(f'tail_{i}', k['tpitch'] * .3 + k['tcurl'] * STING[min(6, round((i - 1) * 6 / max(1, X.NT - 1)))], k['tyaw'] * (.12 + .06 * i) * X.sp.get('tailYaw', 1.))
    if 'sac_l' in J:
        for s in 'lr':
            sc[J[f'sac_{s}']] = [k['sac'], k['sac'] ** 1.15, k['sac'] ** 1.05]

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
        target[1] = max(target[1], rest[e][1] - .05)   # 足は地面より下へ行かない（v0.118.0。体に付いて空にある時も）
        pa = PARENT[a]
        wp = worlds()[pa]
        tgt = rest[pa] + wp[:3, :3].T @ (target - wp[:3, 3])   # 親の基準の座標へ
        hip, knee, end = rest[a], rest[kk], rest[e]
        v = tgt - hip
        L1, L2 = np.linalg.norm(knee - hip), np.linalg.norm(end - knee)
        length = float(np.clip(np.linalg.norm(v), abs(L1 - L2) + .01, L1 + L2 - .01))
        axis = unit(v)
        # 肘・膝の向き: 基準の姿の向き（届いた姿で、肘・膝が肩と手首の線のどちら側にあるか）を保つ
        bend = knee - (hip + end) / 2
        pz = unit(bend) if np.linalg.norm(bend) > 1e-6 else np.array([0., 0., 1.])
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
    return q, tr, sc


def world_matrices(X, q, tr, sc):
    """骨の世界の行列（検査・絵を撮る道具から使う）"""
    out = []
    for i in range(len(X.BONES)):
        m = np.eye(4)
        m[:3, :3] = R.from_quat(q[i]).as_matrix() * sc[i]
        m[:3, 3] = tr[i]
        out.append(out[X.PARENT[i]] @ m if X.PARENT[i] >= 0 else m)
    return out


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


def load_body(X):
    """届いたモデルを、骨の表の座標で読み、重みを付ける（検査の道具からも使う）"""
    sp = X.sp
    src_p, faces, uv, color_jpg, mr_jpg = read_glb(sp['source'], sp['yaw'], sp['dx'])
    jj, ww, wstats = weights(X, src_p, faces)
    p = np.stack([src_p[:, 0] * X.S, (src_p[:, 1] - X.G) * X.S, src_p[:, 2] * X.S], 1)
    return p, faces, uv, color_jpg, mr_jpg, jj, ww, wstats


def build(key, out):
    X = Species(key)
    sp = X.sp
    p, faces, uv, color_jpg, mr_jpg, jj, ww, wstats = load_body(X)
    nrm = welded_normals(p, faces)
    g = GLB()
    images, textures, mats, prims = [], [], [], []

    def tex(b):
        images.append({'bufferView': g.view(b), 'mimeType': 'image/jpeg'})
        textures.append({'source': len(images) - 1, 'sampler': 0})
        return len(textures) - 1
    ct, mt = tex(color_jpg), tex(mr_jpg)
    mats.append({'name': 'skin', 'pbrMetallicRoughness': {'baseColorFactor': [1, 1, 1, 1], 'baseColorTexture': {'index': ct}, 'metallicRoughnessTexture': {'index': mt}, 'metallicFactor': 1., 'roughnessFactor': 1.}})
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
    for name, D in X.CLIPS.items():
        wins = X.ATT[name][2] if name in X.ATT else []
        ts = np.unique(np.r_[np.arange(0, D, 3), D, [v for w in wins for v in w]])
        pp = [pose(X, name, t, D) for t in ts]
        q = np.array([x[0] for x in pp]); tr = np.array([x[1] for x in pp]); sc = np.array([x[2] for x in pp])
        if name in LOOP:
            q[-1] = q[0]; tr[-1] = tr[0]; sc[-1] = sc[0]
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
            if np.max(abs(sc[:, i] - 1)) > 1e-7: channel(i, 'scale', sc[:, i], 'VEC3')
        animations.append({'name': pre + name, 'samplers': sam, 'channels': ch, 'extras': {'durationTicks': D, 'loop': name in LOOP, 'hitWindows': wins}})
    tris = len(faces)
    doc = {'asset': {'version': '2.0', 'generator': f'Kari {title} (user Hi3D body + Claude rig and motion)'}, 'scene': 0, 'scenes': [{'nodes': [0, nb]}],
           'nodes': nodes, 'skins': [skin], 'meshes': [{'name': title, 'primitives': prims}], 'materials': mats, 'textures': textures, 'images': images,
           'samplers': [{'magFilter': 9729, 'minFilter': 9987, 'wrapS': 10497, 'wrapT': 10497}], 'animations': animations,
           'bufferViews': g.views, 'accessors': g.accs, 'buffers': [{'byteLength': len(g.buf)}],
           'extras': {'monsterId': sp['id'], 'quality': 'game', 'sourceSha256': X.digest(), 'triangles': tris, 'weights': wstats,
                      'size': np.round(p.max(0) - p.min(0), 3).tolist(), 'coordinates': 'Y up, +Z forward, metres', 'stride': stride_of(key)}}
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
    print(key, json.dumps(result, ensure_ascii=False), flush=True)
    return f


if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('--species', required=True, choices=sorted(SPECIES))
    a.add_argument('--out', type=Path)
    x = a.parse_args()
    build(x.species, x.out or (P.parent.parent / 'tools/out' / x.species))
