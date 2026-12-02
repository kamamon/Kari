"""★4 の 4 種と ★5 の緊急のムルガントの戦闘データ・素材・依頼を、作ったモデル（GLB）の動きから作る（npm run <種>:bake。Kari（Claude）。v0.118.0）。

  tools/out/<種>/<種>_game.glb（npm run <種>:build の出力）
    → public/data/monsters/<種>.json   部位・当たりの形・AI の表
      public/data/actions/<種>.json    技（判定の区間・後隙の反撃の区間・向き直り・突進の制動・地面の判定）
      public/data/tracks/<種>.json     攻撃の判定の軌道（60Hz。骨の位置から）
      public/data/curves_<種>.json     技の移動
      public/data/follow/<種>.json     攻撃を受ける部位の追従の表
      public/data/items_<種>.json・loot_<種>.json・quests_<種>.json  素材 12・剥ぎ取りと報酬の表・依頼 2（★4 = 中級・★6 = 上級）
      tools/beast4/data/<種>_opening_report.json  後隙の反撃の区間で測った値
      tools/beast4/data/bestiary_<種>.json        登録簿の行（npm run bestiary:import へ渡す案）

作りは tools/wyvern/bake_wyvern.py と同じ（骨の位置を 60Hz で求め、部位の形と攻撃の判定を骨に付ける）。出力は手で編集しない。
値（体力・威力・部位の硬さ・技の間合い）は Kari の仮の値（Claude。v0.118.0）。種で違う所は、下の SPEC（種の表）と species.py・build_beast.py の ATTACKS。
"""
import argparse
import json
import math
import struct
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation, Slerp

P = Path(__file__).parent
ROOT = P.parent.parent
sys.path.insert(0, str(P))
from species import SPECIES  # noqa: E402
from build_beast import ATTACKS, moves_of  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('--species', required=True, choices=sorted(SPECIES))
ap.add_argument('--model', type=Path)
ap.add_argument('--out', type=Path, default=ROOT / 'public/data')
args = ap.parse_args()
KEY = args.species
sp = SPECIES[KEY]
S = sp['S']
U = S / 5.0
PRE = sp['prefix'] + '_'
ATT = ATTACKS[KEY]

raw = (args.model or ROOT / f'tools/out/{KEY}/{KEY}_game.glb').read_bytes()
n = struct.unpack_from('<I', raw, 12)[0]
g = json.loads(raw[20:20 + n])
buf = memoryview(raw)[28 + n:]
K = len(g['skins'][0]['joints'])
N = g['nodes'][:K]
J = {x['name']: i for i, x in enumerate(N)}
par = {j: i for i, x in enumerate(N) for j in x.get('children', [])}
rest = np.array([x['translation'] for x in N])
bind = rest.copy()
for i in range(K):
    if i in par: bind[i] += bind[par[i]]
an = {x['name'][len(PRE):]: x for x in g['animations']}
NT = sum(1 for nm in J if nm.startswith('tail_') and nm[5:].isdigit())


def acc(i):
    a = g['accessors'][i]
    v = g['bufferViews'][a['bufferView']]
    c = {'SCALAR': 1, 'VEC3': 3, 'VEC4': 4}[a['type']]
    return np.frombuffer(buf, dtype='<f4', offset=v.get('byteOffset', 0) + a.get('byteOffset', 0), count=a['count'] * c).reshape(-1, c).astype(float)


@lru_cache(None)
def frames(name):
    a = an[name]
    D = a['extras']['durationTicks']
    t = np.arange(D + 1) / 60
    tr = np.tile(rest, (D + 1, 1, 1))
    q = np.zeros((D + 1, K, 4)); q[:, :, 3] = 1
    sc = np.ones((D + 1, K, 3))
    for c in a['channels']:
        s = a['samplers'][c['sampler']]
        x = acc(s['input']).ravel()
        y = acc(s['output'])
        u = np.clip(t, x[0], x[-1])
        i = c['target']['node']
        if c['target']['path'] == 'rotation': q[:, i] = Slerp(x, Rotation.from_quat(y))(u).as_quat()
        elif c['target']['path'] == 'translation': tr[:, i] = np.stack([np.interp(u, x, y[:, j]) for j in range(3)], 1)
        elif c['target']['path'] == 'scale': sc[:, i] = np.stack([np.interp(u, x, y[:, j]) for j in range(3)], 1)
    rot = Rotation.from_quat(q.reshape(-1, 4)).as_matrix().reshape(D + 1, K, 3, 3) * sc[:, :, None, :]
    w = tr.copy()
    wr = rot.copy()
    for i in range(K):
        if i in par:
            j = par[i]
            w[:, i] = w[:, j] + np.einsum('tij,tj->ti', wr[:, j], tr[:, i])
            wr[:, i] = wr[:, j] @ rot[:, i]
    return w, wr


def B(name, x=0., y=0., z=0.):
    return (name, [x, y, z])


def pos(a, f=None, t=0):
    i = J[a[0]]
    v = np.array(a[1], float)
    return bind[i] + v if f is None else f[0][t, i] + f[1][t, i] @ v


def vec(x):
    return np.round(x, 5).tolist()


def between(a, b, u):
    """骨 a から骨 b へ u だけ進んだ所（a の骨に付ける）"""
    return B(a, *((bind[J[b]] - bind[J[a]]) * u))


SIDES = [('l', '左'), ('r', '右')]
BASE = sp['id'] + '.'
gi = sp['girth']
R_HEAD, R_NECK, R_BODY = gi['head'] * S * 1.2, gi['neck'] * S * 1.1, gi['body'] * S * 1.0
R_TAIL = gi['tail'][min(1, len(gi['tail']) - 1)] * S * 1.3
R_LEG = .11 * gi['leg'] * S
EL = sp['element']

# ---------------------------------------------------------------- 部位
# (id, 名前, 肉質 [斬, 打, 弾], 属性の係数, 壊れるまで, 材質, 形 [(端 a, 端 b, 半径)], 切断)
HEAD = ('head', '頭', [.72, .74, .64], .28, 300, 'hide', [(B('head'), B('snout'), R_HEAD), (B('neck_1'), B('head'), R_NECK)], None)
ARMS = [(f'arm_{s}', f'{nm}前脚', [.46, .48, .42], .22, None, 'hide', [
    (B(f'fore_shoulder_{s}'), B(f'fore_elbow_{s}'), R_LEG * 1.2), (B(f'fore_elbow_{s}'), B(f'fore_tip_{s}'), R_LEG)], None) for s, nm in SIDES]
HIND = ('hind', '後脚', [.42, .48, .38], .20, None, 'hide', [
    *[(B(f'hind_hip_{s}'), B(f'hind_knee_{s}'), R_LEG * 1.4) for s, _ in SIDES],
    *[(B(f'hind_knee_{s}'), B(f'hind_foot_{s}'), R_LEG) for s, _ in SIDES]], None)
BODY = ('body', '胴', [.40, .46, .38], .20, None, 'hide', [(B('pelvis'), B('chest'), R_BODY)], None)
TAIL = ('tail', '尾', [.55, .42, .48], .22, 240, 'hide', [(B('tail_1'), B(f'tail_{NT}'), R_TAIL), (B(f'tail_{NT}'), B('tail_tip'), R_TAIL * .8)], None)
if KEY == 'durgand':
    PARTS = [HEAD, ('sac', '轟嚢', [.62, .66, .60], .30, 260, 'hide', [(B('sac_l'), B('sac_l', 0, -.2, 0), .55 * U * 1.1), (B('sac_r'), B('sac_r', 0, -.2, 0), .55 * U * 1.1)], None),
             (ARMS[0][0], '左前脚', [.50, .50, .44], .22, 220, 'hide', ARMS[0][6], None), (ARMS[1][0], '右前脚', [.50, .50, .44], .22, 220, 'hide', ARMS[1][6], None),
             ('body', '背', [.38, .44, .36], .18, None, 'hide', [(B('pelvis'), B('chest'), R_BODY)], None), HIND]
elif KEY == 'nazrok':
    PARTS = [('head', '鼻先', [.74, .76, .66], .30, 280, 'hide', HEAD[6], None), *ARMS, BODY, HIND,
             ('tail', '尾', [.56, .42, .50], .24, 260, 'hide', [(B('tail_1'), B('tail_3'), R_TAIL * 1.25), (B('tail_3'), B('tail_tip'), R_TAIL)], None)]
elif KEY == 'skorva':
    shapes = [(B('tail_1'), B('tail_3'), R_TAIL), (B('tail_3'), B('tail_5'), R_TAIL * .9), (B('tail_5'), B('tail_tip'), R_TAIL * .8)]
    PARTS = [HEAD, *ARMS, BODY, HIND,
             ('tail', '毒針の尾', [.60, .40, .50], .24, None, 'hide', shapes, {'threshold': 220, 'staggerTicks': 100, 'after': [shapes[0]]})]
elif KEY == 'murgant':
    # 背の茸の甲（段々の大きな傘）。胴の上 1.5m ほどに大きく張り出す。壊すと肉が通る
    UP = .30 * S
    PARTS = [('head', '頭', [.70, .72, .62], .30, 300, 'hide', HEAD[6], None),
             ('shell', '茸の甲', [.30, .36, .28], .16, 420, 'shell', [(B('pelvis', 0, UP, -.05 * S), B('chest', 0, UP, 0), .46 * S)], None),
             *[(f'arm_{s}', f'{nm}前脚', [.46, .52, .42], .22, 240, 'hide', ARMS[i][6], None) for i, (s, nm) in enumerate(SIDES)],
             ('body', '腹', [.50, .52, .46], .24, None, 'hide', [(B('pelvis', 0, -.05 * S, 0), B('chest', 0, -.05 * S, 0), R_BODY * .9)], None), HIND]
else:  # balkadon
    PARTS = [HEAD, *[(f'shoulder_{s}', f'{nm}肩の熾甲', [.34, .40, .32], .16, 240, 'shell', [
        (B(f'fore_shoulder_{s}'), B(f'fore_elbow_{s}'), R_LEG * 1.55), (B(f'fore_elbow_{s}'), B(f'fore_tip_{s}'), R_LEG)], None) for s, nm in SIDES],
        ('body', '胴', [.42, .46, .40], .20, None, 'hide', [(B('pelvis'), B('chest'), R_BODY)], None), HIND, TAIL]
parts, anchors = [], []
for pid, name, z, ez, bd, mat, shapes, sever in PARTS:
    topple = pid == 'hind'
    p = dict(id=pid, name=name, hitzone=dict(zip(['cut', 'blunt', 'shot'], z)), elementZone=ez, breakDurability=bd, material=mat,
             flinch=dict(threshold=240 if topple else 180, growth=70, ticks=196 if topple else 56, **({'topple': True} if topple else {})),
             shapes=[{'a': vec(pos(a)), 'b': vec(pos(b)), 'r': round(r, 3)} for a, b, r in shapes])
    if pid == 'head': p['head'] = True
    if bd: p['brokenHitzone'] = dict(zip(['cut', 'blunt', 'shot'], [round(min(.95, x + .12), 2) for x in z]))
    if sever:
        p['sever'] = {'threshold': sever['threshold'], 'staggerTicks': sever['staggerTicks'], 'shapesAfter': [{'a': vec(pos(a)), 'b': vec(pos(b)), 'r': round(r, 3)} for a, b, r in sever['after']]}
    parts.append(p)
    anchors.extend((pid, i, v, False) for i, v in enumerate(shapes))
    if sever: anchors.extend((pid, i, v, True) for i, v in enumerate(sever['after']))

# ---------------------------------------------------------------- 技
SN = B('snout')
CHEST = (B('pelvis'), B('chest'))
STATUS = {'stun': 30, 'poison': 30, 'para': 28}
st = sp['status']
# 種類ごとの威力・形（区間の何番目かで形を替える技は、形の列を返す）
# 威力の倍率（狩人の自動の狩りで、同じ ★4 のアラグネル・ナルヴァーグと緊急の 2 種の中級の間くらいの手強さに合わせた。v0.118.0。属性の技と属性やられ（50 章）の後の値）
DAMAGE_SCALE = {'durgand': .78, 'nazrok': .8, 'skorva': .76, 'balkadon': .64, 'murgant': 1.05}[KEY]
DOWN = 'down'   # 端 b の代わりに: 端 a から真下（地面まで）


def attack_shape(kind, name, opt, wi):
    side = opt.get('side')
    if kind == 'bite': return 25, 'cut', B('head'), B('snout', 0, -.25 * U, .5 * U), R_HEAD * 1.15, None
    if kind in ('claw', 'combo'):
        s = side or ('l' if wi == 0 else 'r')
        return 22, 'cut', B(f'fore_elbow_{s}'), B(f'fore_tip_{s}'), R_LEG * 1.5, None
    if kind == 'charge': return (29 if opt.get('ram') else 27), 'blunt', *CHEST, R_BODY * 1.15, None
    if kind == 'rear_slam': return 28, 'blunt', B('fore_hand_l'), B('fore_hand_r'), R_LEG * 2.2, None
    if kind == 'press': return 30, 'blunt', *CHEST, R_BODY * 1.3, None
    if kind == 'leap': return 26, 'cut', B('chest'), B('snout'), R_BODY * 1.1, None
    if kind == 'breath': return 14, 'blunt', SN, B('snout', 0, -.6, 2.0), .75, ({'kind': st, 'power': STATUS[st]} if st in ('poison', 'para') else None)
    if kind == 'tail_swing': return 22, 'blunt', B('tail_1'), B('tail_tip'), R_TAIL * 1.2, None
    # 菌甲獣: 甲を揺すって胞子を振り落とす（背の上から、まわりへ。麻痺）
    if kind == 'blast' and KEY == 'murgant': return 18, 'blunt', B('body', 0, .3 * S, 0), B('body', 0, .32 * S, .1), 4.6 * U, {'kind': 'para', 'power': 30}
    if kind == 'blast': return 20, 'blunt', B('head'), B('head', 0, 0, .3), 4.2 * U, {'kind': 'stun', 'power': 34}
    # 尾の針: 針の先から地面までの柱（針は背の上から体の真ん中へ振り下ろすので、体の横に立つ狩人へ届く太さ）
    if kind == 'sting': return 24, 'cut', B('tail_tip'), DOWN, 2.0 * U, {'kind': 'poison', 'power': 32}
    if kind == 'sting_slam': return 28, 'blunt', B('tail_tip'), DOWN, 2.4 * U, {'kind': 'poison', 'power': 26}
    raise KeyError(kind)


LOOK = 'para' if st == 'para' else {'wind': 'ash', 'water': 'water', 'fire': 'fire', None: 'poison'}[EL]
HSTATUS = {'status': {'kind': st, 'power': 30 if st == 'poison' else 24}} if st in ('poison', 'para') else {}
# 地面の判定: 名前 → [(区間の何番目, 威力, 数, 半径, 散らばり, 並べ方, 打ち出す所, 見た目, 状態異常)]
HAZARDS = {}
for name, (kind, D, wins, opt) in ATT.items():
    if kind == 'breath':
        HAZARDS[name] = [(i, 16, 4 if len(wins) == 1 else 3, 1.3, 1.5, 'line', SN, LOOK, HSTATUS) for i in range(len(wins))]
    elif kind == 'blast' and KEY == 'murgant':
        HAZARDS[name] = [(0, 20, 9, 1.7, 9.5, 'around', None, 'para', {'status': {'kind': 'para', 'power': 24}})]
    elif kind == 'blast':
        HAZARDS[name] = [(0, 16, 6, 1.6, 7.5, 'around', None, 'ash', {'status': {'kind': 'stun', 'power': 26}})]
    elif kind == 'sting_slam':
        HAZARDS[name] = [(0, 18, 5, 1.5, 6.5, 'around', None, 'poison', {'status': {'kind': 'poison', 'power': 30}})]
    elif kind == 'rear_slam' and KEY == 'balkadon':
        HAZARDS[name] = [(0, 17, 6, 1.6, 7.0, 'around', None, 'fire', {})]
    elif kind == 'rear_slam' and KEY == 'murgant':   # 叩きつけで甲が揺れ、まわりに胞子が落ちる
        HAZARDS[name] = [(0, 18, 5, 1.5, 6.5, 'around', None, 'para', {'status': {'kind': 'para', 'power': 20}})]
    elif kind == 'rear_slam' and KEY == 'nazrok':
        HAZARDS[name] = [(0, 12, 3, 1.4, 1.6, 'line', B('fore_hand_l'), 'water', {})]
# 技の移動: 名前 → (距離 m, 向き °, 動き始める tick, 止まる tick)
MOVES = moves_of(KEY)   # 表は build_beast.py（足の運びと同じ表。v0.118.0）
SPINS = {'turn_l': (90, 6, 72), 'turn_r': (-90, 6, 72), 'pivot_l': (180, 6, 96), 'pivot_r': (-180, 6, 96)}
BRAKE = {}
for name, (kind, D, wins, opt) in ATT.items():
    s0, e1 = wins[0][0], wins[-1][1]
    if kind == 'charge': BRAKE[name] = (s0, wins[0][1])
    elif kind == 'tail_swing': SPINS[name] = (360, s0 - 6, e1)
ORDER = [*ATT, 'turn_l', 'turn_r', 'pivot_l', 'pivot_r', 'roar', 'threat', 'retreat']
ROAR = 'galdros_roar'
SOUND = {'bite': 'galdros_swing', 'claw': 'galdros_swing', 'combo': 'galdros_swing', 'tail_swing': 'galdros_swing', 'sting': 'galdros_swing',
         'breath': 'water_jet' if KEY != 'murgant' else 'beast_cry', 'blast': 'beast_cry'}
HEAVY = {'charge', 'rear_slam', 'press', 'leap', 'sting_slam'}

acts, tracks, curves, follow, opening_report = [], [], [], {}, []


def follow_grid(f, D):
    ts = [min(i * 6, D - 1) for i in range(math.ceil((D - 1) / 6) + 1)]
    out = []
    for pid, i, (a, b, r), after in anchors:
        e = {'part': pid, 'i': i, 'd': [np.rint(np.r_[pos(a, f, t) - pos(a), pos(b, f, t) - pos(b)] * 100).astype(int).tolist() for t in ts]}
        if after: e['after'] = True
        out.append(e)
    return {'shapes': out}


def opening_of(name, f, D, last, hazards):
    start = math.ceil((last + 30) / 6) * 6
    end = math.floor((D - 12) / 6) * 6
    start = max(start, math.ceil(max([0] + [h['tick'] + h['warnTicks'] + h['activeTicks'] for h in hazards]) / 6) * 6)
    if end - start < 30: return None
    for pid in ['head', 'body']:
        shapes = next(x[6] for x in PARTS if x[0] == pid)
        p = np.array([[np.r_[pos(a, f, t), pos(b, f, t)] for a, b, r in shapes] for t in range(start, end + 1)])
        low = max(min(min(p[t, i, 1], p[t, i, 4]) - shapes[i][2] for i in range(len(shapes))) for t in range(len(p)))
        step = float(np.linalg.norm(np.diff(p, axis=0).reshape(-1, 3), axis=1).max())
        if low <= 1.8 and step <= .02:
            opening_report.append([name, pid, start, end, round(float(low), 3), round(step, 5)])
            return {'partId': pid, 'from': start, 'to': end}
        print('  opening?', name, pid, start, end, round(float(low), 3), round(step, 5), file=sys.stderr)
    return None


for name in ORDER:
    ex = an[name]['extras']
    D = ex['durationTicks']
    wins = ex['hitWindows'] if name in ATT else []
    f = frames(name)
    ph = [{'id': 'startup', 'from': 0, 'to': wins[0][0]}, {'id': 'active', 'from': wins[0][0], 'to': wins[-1][1]}, {'id': 'recovery', 'from': wins[-1][1], 'to': D}] if wins else [{'id': 'startup', 'from': 0, 'to': D}]
    a = dict(schemaVersion=1, actionId=BASE + name, clip=PRE + name, tickRate=60, durationTicks=D, phases=ph, rootMotion={'mode': 'none'}, hitWindows=[], cancelWindows=[], events=[], onFinish='keep')
    if name in MOVES:
        dist, angle, m0, m1 = MOVES[name]
        a['rootMotion'] = {'mode': 'controller', 'curveId': f'{PRE}move_' + name, **({'dirDeg': angle} if angle else {})}
        curves.append({'id': f'{PRE}move_' + name, 'keys': [[0, 0], [m0, 0], [m1, round(dist, 3)], [D, round(dist, 3)]]})
    if name in BRAKE: a['brake'] = {'from': BRAKE[name][0], 'to': BRAKE[name][1]}
    if name in SPINS:
        deg, s0, s1 = SPINS[name]
        a['spin'] = {'from': s0, 'to': s1, 'degrees': deg}
    if name in ATT:
        kind, _, _, opt = ATT[name]
        for k, (s, e) in enumerate(wins):
            dmg, dtype, aa, bb, rad, status = attack_shape(kind, name, opt, k)
            dmg = round(dmg * DAMAGE_SCALE)
            tid = f'{PRE}track_' + name + (f'_{k + 1}' if kind == 'combo' else '')
            if not any(t['id'] == tid for t in tracks):
                down = bb == DOWN
                L = float(max(pos(aa, f, t)[1] for t in range(D + 1))) if down else float(np.linalg.norm(pos(bb) - pos(aa)))
                keys = []
                for t in range(D + 1):
                    p0 = pos(aa, f, t)
                    v = np.array([0., -1., 0.]) if down else pos(bb, f, t) - p0
                    nv = np.linalg.norm(v)
                    keys.append({'t': t, 'grip': vec(p0), 'dir': vec(v / nv if nv > 1e-9 else np.array([0., 0., 1.]))})
                tracks.append({'id': tid, 'radius': round(rad, 3), 'from': 0, 'to': round(max(L, .01), 5), 'keys': keys})
            hw = dict(id='strike' + str(k + 1), **{'from': s, 'to': e}, shapeTrack=tid, damageType=dtype, damageCoefficient=1, maxHitsPerTarget=1, hitstopTicks=0,
                      baseDamage=dmg, guardable=True, guardCost=dmg + 8, reaction='knockdown' if dmg >= 24 else 'flinch')
            if status: hw['status'] = status
            a['hitWindows'].append(hw)
        a['events'] = [{'tick': max(0, wins[0][0] - 16), 'type': 'sound', 'id': 'galdros_warn'}] + [{'tick': s, 'type': 'sound', 'id': 'ground_slam' if kind in HEAVY else SOUND.get(kind, 'galdros_swing')} for s, e in wins]
        if kind == 'blast': a['events'].append({'tick': wins[0][0], 'type': 'sound', 'id': ROAR})
    if name in HAZARDS:
        a['hazards'] = []
        for wi, dmg, num, rad, spread, pattern, org, look, extra in HAZARDS[name]:
            s = wins[wi][0]
            dmg = round(dmg * DAMAGE_SCALE)
            hz = dict(tick=s, count=num, spread=spread, radius=rad, warnTicks=40 if pattern == 'around' else 30, activeTicks=8, baseDamage=dmg,
                      reaction='knockdown' if dmg >= 24 else 'flinch', look=look, pattern=pattern, **extra)
            if org: hz.update(origin=vec(pos(org, f, s) * [1, 0, 1] + [0, .5, 0]), peak=1.4)
            a['hazards'].append(hz)
    if wins:
        op = opening_of(name, f, D, wins[-1][1], a.get('hazards', []))
        if op is None: raise ValueError(('後隙の反撃の区間が取れない', name))
        a['opening'] = op
        if ATT[name][0] not in ('claw', 'combo', 'tail_swing', 'rear_slam', 'blast', 'sting_slam'):
            a['turning'] = {'untilTick': max(10, wins[0][0] - 10), 'maxDegreesPerSecond': 75}
    if name == 'roar': a['events'] = [{'tick': 20, 'type': 'sound', 'id': ROAR}, {'tick': 30, 'type': 'sound', 'id': 'beast_cry'}]
    if name == 'threat': a['events'] = [{'tick': 24, 'type': 'sound', 'id': 'galdros_warn'}]
    if name == 'retreat': a['events'] = [{'tick': 14, 'type': 'sound', 'id': 'ground_slam'}]
    a['events'].sort(key=lambda e: e['tick'])
    acts.append(a)
    follow[a['actionId']] = follow_grid(f, D)

# (近, 遠, 角度, 重み, 待ち tick, 側, 前の空き m, 角度の下限)。種類ごとの雛形（種で重みを少し変える）
CHOICE_KIND = {
    'bite': (0, 7.5, 35, 3.0, 180, None, 0, 0), 'claw_l': (0, 7.0, 110, 2.2, 220, 'left', 0, 20), 'claw_r': (0, 7.0, 110, 2.2, 220, 'right', 0, 20),
    'combo': (0, 7.0, 45, 1.6, 480, None, 0, 0), 'charge': (9, 28, 25, 1.8, 520, None, 16, 0), 'rear_slam': (0, 8.0, 45, .8, 900, None, 0, 0),
    'press': (4, 14, 30, 1.0, 800, None, 8, 0), 'leap': (8, 20, 30, 1.8, 560, None, 10, 0), 'breath': (8, 22, 30, 2.2, 320, None, 0, 0),
    'breath3': (10, 24, 35, 1.4, 640, None, 0, 0), 'tail_swing': (0, 9.5, 180, 1.1, 720, None, 0, 0), 'blast': (0, 11, 180, .8, 1300, None, 0, 0),
    'sting': (0, 8.5, 70, 2.4, 260, None, 0, 0), 'sting3': (0, 8.5, 60, 1.4, 640, None, 0, 0), 'sting_slam': (0, 9.0, 120, .9, 1000, None, 0, 0),
}
CHOICES = []
for name, (kind, D, wins, opt) in ATT.items():
    ck = name if name in ('claw_l', 'claw_r') else ('breath3' if kind == 'breath' and len(wins) > 1 else 'sting3' if kind == 'sting' and len(wins) > 1 else kind)
    row = list(CHOICE_KIND[ck])
    if KEY == 'murgant' and kind in ('blast', 'breath'):   # 菌甲獣: 胞子の技を多めに（遅い体の代わりに、離れた狩人へも届く）
        row[3], row[4] = row[3] * 1.6, int(row[4] * .7)
    CHOICES.append((name, *row))
CHOICES += [('threat', 7, 16, 65, .5, 800, None, 0, 0), ('retreat', 0, 4.0, 60, .7, 480, None, 0, 0)]
choices = []
for nm, lo, hi, ang, w, cd, side, clear, lo_ang in CHOICES:
    c = dict(actionId=BASE + nm, minDist=round(lo * U, 1), maxDist=round(hi * U, 1), maxAngleDeg=ang, weight=w, cooldownTicks=cd)
    if side: c['side'] = side
    if lo_ang: c['minAngleDeg'] = lo_ang
    if clear: c['clearAhead'] = round(clear * U, 1)
    # 毒尾蜥: 尾を切ると、針の技の代わりに噛みつき
    if KEY == 'skorva' and ATT[nm][0] in ('sting', 'sting_slam') if nm in ATT else False:
        c['ifSevered'] = {'partId': 'tail', 'actionId': BASE + 'bite'}
    choices.append(c)

ch, pe = bind[J['chest']][2], bind[J['pelvis']][2]
monster = dict(
    schemaVersion=1, id=sp['id'], name=f"{sp['title']} {sp['name']}", rigFamily=f'beast4_{KEY}', assetId=f'model.monster.{KEY}',
    hp=sp['hp'][1], bodyRadius=round(R_BODY * 1.5, 2), turnDegPerSec=sp['turn'], moveSpeed=sp['speed'][1], captureAllowed=True,
    element=EL or 'none', weak=sp['weak'], resist=sp['resist'],
    lootId=f'loot.{KEY}', lootByRank={'rank.1': f'loot.{KEY}.r1', 'rank.3': f'loot.{KEY}.r3'},
    capture={'hpRatio': .22, 'tranqNeeded': 2, 'tranqDecayTicks': 900}, respawnTicks=None, breakStaggerTicks=84,
    collision=[{'z': round(float(ch), 2), 'r': round(R_BODY * 1.1, 2)}, {'z': round(float(pe), 2), 'r': round(R_BODY * 1.15, 2)}],
    approach={'stopDist': round(5.5 * U, 1), 'faceDeg': 50},
    turnSteps={'faceDeg': 50, 'backDeg': 130, 'left': BASE + 'turn_l', 'right': BASE + 'turn_r', 'backLeft': BASE + 'pivot_l', 'backRight': BASE + 'pivot_r'},
    discover={'range': 24, 'fovDeg': 150, 'closeRange': 8, 'actionId': BASE + 'roar'},
    rage={'threshold': 600, 'durationTicks': 1800, 'actionId': BASE + 'roar', 'speedScale': 1.12, 'damageScale': 1.15, 'cooldownScale': .8},
    parts=parts, ai={'aggroRange': 200, 'cooldownTicks': [30, 60], 'choices': choices})
if not EL: monster.pop('element')

states = {k: {'ticks': an[cl]['extras']['durationTicks'], **follow_grid(frames(cl), an[cl]['extras']['durationTicks'])} for k, cl in [('topple', 'topple'), ('flinch', 'flinch_body'), ('stun', 'stun')]}


def write(rel, v, root=None):
    p = (root or args.out) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(v, ensure_ascii=False, separators=(',', ':')) + '\n')


write(f'monsters/{KEY}.json', monster)
write(f'actions/{KEY}.json', {'schemaVersion': 1, 'actions': acts})
write(f'tracks/{KEY}.json', {'schemaVersion': 1, 'tracks': tracks})
write(f'curves_{KEY}.json', {'schemaVersion': 1, 'curves': curves})
write(f'follow/{KEY}.json', {'schemaVersion': 1, 'monsterId': monster['id'], 'step': 6, 'actions': follow, 'states': states, 'poses': {'sleep': follow_grid(frames('sleep'), 1)}})

# ---------------------------------------------------------------- 素材・剥ぎ取り・依頼・生態（種ごと）
T = sp['title']
INFO = {
    'durgand': dict(
        keys=['hide', 'claw', 'fang', 'sac', 'mane', 'gland'],
        labels=[['毛皮', '剛爪', '牙', '轟嚢', '背の剛毛', '風嚢核'], ['厚毛皮', '重爪', '大牙', '大轟嚢', '天の剛毛', '極風嚢核']],
        breaks={'head': ['fang', 'hide'], 'sac': ['sac', 'gland'], 'arm_l': ['claw', 'hide'], 'arm_r': ['claw', 'hide']},
        quests=['高原に轟く嚢', '轟嚢熊、高地を揺らす'], client=['高地の牧人', '受付ミナギ'],
        summary=['錆星高原に、のどの袋をふくらませる大熊が下りてきた。袋が大きくふくらんだら、咆哮の衝撃が来る。離れるか、耳をふさいで備えよ。',
                 '轟嚢熊の強個体が、高地の放牧地を占めた。のしかかりと立ち上がっての叩きつけは重い。轟嚢を壊して、衝撃を弱めよ。'],
        board=['錆星高原の放牧地に、大きな熊が居着きました。のどの二つの袋をふくらませて吠えると、近くの者は目を回して倒れます。袋がふくらむのを見たら、すぐ離れてください。',
               '高地の牧人がまた襲われました。今度の轟嚢熊は体が一回り大きく、のしかかりで柵ごと押しつぶします。轟嚢を壊せば、衝撃の咆哮は弱まるはずです。'],
        eco=dict(look='茶色の長い毛に覆われた、重い四足の熊。のどの下に、白い大きな袋が左右に二つ下がる。',
                 organ='のどの袋（轟嚢）に空気をため、一気に吐き出す咆哮で、近くの獣を目眩ませる。背の毛は風を受けて逆立つ。',
                 moves=['噛みつき', '前脚の薙ぎ払い・左右の連打', '突進', '立ち上がって叩きつけ', 'のしかかり', '轟嚢の咆哮（衝撃・目眩）'],
                 gear='風属性の武器と、風に強く、気絶への備えを持つ防具。', armorLook='茶色の毛皮を厚く重ね、胸元に白い袋状の革。',
                 ecology={'diet': '高地の草の根と、目を回した獣を食べる。', 'behavior': '霧の出る朝に、轟嚢の咆哮で縄張りを知らせる。',
                          'territory': '錆星高原の草棚と、風の当たらない岩陰。', 'rhythm': '霧の朝と夕方に動き、昼は岩陰で眠る。',
                          'nest': '風避けの窪みに、丸くなって眠る。', 'relations': '単独で暮らす。ほかの大型とは、咆哮で距離を取る。',
                          'juvenile': '幼体の轟嚢は小さく、まだ鳴らない。', 'signs': '倒れた草の広い跡と、岩に残る太い爪痕。'}),
        parts=['頭', '轟嚢', '左前脚', '右前脚'], statuses=['stun']),
    'nazrok': dict(
        keys=['hide', 'claw', 'snout', 'tail', 'bone', 'gland'],
        labels=[['橙皮', '爪', '噴き鼻', '太尾', '硬骨', '水嚢'], ['厚橙皮', '重爪', '大噴き鼻', '剛太尾', '堅骨', '極水嚢']],
        breaks={'head': ['snout', 'hide'], 'tail': ['tail', 'bone']},
        quests=['雨裂に噴く鼻', '噴鼻獣、断崖を濡らす'], client=['断崖の水番', '受付ミナギ'],
        summary=['雨裂断崖に、大きな鼻の穴から水を噴く獣が現れた。頭を引いたら噴射の合図。正面に立たず、尾の薙ぎ払いにも備えよ。',
                 '噴鼻獣の強個体が、断崖の水場を占めた。三連の噴射と、立ち上がっての叩きつけに備え、鼻先を壊して噴射を弱めよ。'],
        board=['雨裂断崖の水場に、橙色の大きな獣が来ています。大きな鼻の穴から水を噴き出し、遠くの見張りまで倒されました。頭を後ろへ引いた時は、横へ逃げてください。',
               '断崖の水番がまた追い払われました。今度の噴鼻獣は三度続けて水を噴きます。鼻先を壊せば、噴射の勢いが落ちるはずです。'],
        eco=dict(look='橙色の分厚い皮と、豚のように大きな鼻の穴を持つ、尾の長い四足の獣。腹は薄い黄色。',
                 organ='鼻の奥の水嚢に雨水をため、鼻の穴から細く強く噴き出す。皮は水を弾く。',
                 moves=['噛みつき', '前脚の薙ぎ払い', '尾の回転', '突進', '鼻の水噴射・三連の噴射', '立ち上がって叩きつけ'],
                 gear='水属性の武器と、水と火に強い防具。', armorLook='橙色の厚い皮を重ね、腰に太い尾の意匠。',
                 ecology={'diet': '崖に生える草と、水場の魚。', 'behavior': '雨の後に水場へ集まり、鼻で水を吸っては噴いて遊ぶ。',
                          'territory': '雨裂断崖の、水の流れる段と岩盆。', 'rhythm': '雨の日に動き、晴れた日は窪みで休む。',
                          'nest': '雨音の窪みで、尾を巻いて眠る。', 'relations': '水場を守るため、近づく獣に水を噴きかける。',
                          'juvenile': '幼体の鼻は小さく、水を噴けない。', 'signs': '濡れた岩に残る、大きな鼻の跡と太い尾の跡。'}),
        parts=['鼻先', '尾'], statuses=[]),
    'skorva': dict(
        keys=['scale', 'claw', 'fang', 'stinger', 'tail', 'gland'],
        labels=[['赤鱗', '鉤爪', '牙', '毒針', '尾', '毒腺'], ['厚赤鱗', '重鉤爪', '大牙', '大毒針', '剛尾', '極毒腺']],
        breaks={'head': ['fang', 'scale']},
        severed=['stinger', 'tail', 'gland'],
        quests=['河床に潜む毒針', '毒尾蜥、河床を染める'], client=['河床の採集組合', '受付ミナギ'],
        summary=['枯響河床に、巻き上げた尾の先に毒の針を持つ大蜥蜴が現れた。尾を後ろへ引いたら、背の上から針が来る。尾を切れば、針の技は出せない。',
                 '毒尾蜥の強個体が、窪地の巣を占めた。三連の刺しと、尾の叩きつけで広がる毒に備え、解毒薬を持って挑め。'],
        board=['枯響河床で、赤い大蜥蜴に刺された採集係が倒れました。巻き上げた尾の先に毒の針があります。尾を後ろへ引いた時は、背の横から離れてください。尾を切り落とせば、針は使えません。',
               '窪地の奥に、針の大きな毒尾蜥が棲みつきました。三度続けて刺してきます。尾を地面へ叩きつけると、まわりに毒が広がります。'],
        eco=dict(look='赤い鱗に黒褐色の斑を持つ、低く構えた大蜥蜴。長い尾を背の上へ巻き上げ、その先に鉤の形の毒針がある。',
                 organ='尾の付け根の毒腺から、針と口へ毒を送る。脚は横へ張り出し、低く速く走る。',
                 moves=['噛みつき', '前脚の薙ぎ払い', '尾の毒針・三連の刺し', '尾の回転', '毒の吐きかけ', '跳びかかり', '尾の叩きつけ（毒の飛び散り）'],
                 gear='毒をためる武器と、毒への備えを持つ防具。', armorLook='赤い鱗を細かく重ね、背に巻き上げた尾の意匠。',
                 ecology={'diet': '菌の森の獣を、針の毒で弱らせてから食べる。', 'behavior': '倒木の陰で尾を巻いて待ち、通る獣を背の上から刺す。',
                          'territory': '枯響河床の、胞子の広場と根の棚。', 'rhythm': '夜に動き、昼は繭根の陰で休む。',
                          'nest': '繭根の巣で、尾を体に巻いて眠る。', 'relations': '単独で暮らす。毒を嫌う獣は近づかない。',
                          'juvenile': '幼体の針は柔らかく、毒は弱い。', 'signs': '倒木に残る細い穴と、紫に変わった草。'}),
        parts=['頭', '毒針の尾（切断）'], statuses=['poison']),
    'balkadon': dict(
        keys=['hide', 'claw', 'plate', 'tail', 'bone', 'gland'],
        labels=[['黒皮', '爪', '熾甲', '尾', '硬骨', '熾核'], ['厚黒皮', '重爪', '灼熾甲', '剛尾', '堅骨', '極熾核']],
        breaks={'head': ['bone', 'hide'], 'shoulder_l': ['plate', 'claw'], 'shoulder_r': ['plate', 'claw'], 'tail': ['tail', 'bone']},
        quests=['伏熱に燃える甲', '熾甲獣、石原を焦がす'], client=['石原の見張り', '受付ミナギ'],
        summary=['伏熱石原に、肩に赤い甲殻を持つ黒い獣が現れた。肩を前へ出した突進と、立ち上がっての叩きつけで広がる火に備えよ。',
                 '熾甲獣の強個体が、石原の温脈を占めた。火の息と、のしかかりは重い。肩の熾甲を壊して、突進を弱めよ。'],
        board=['伏熱石原に、黒い大きな獣が来ています。肩の赤い甲殻が熱く、ぶつかられた荷車が焦げました。立ち上がった後に前脚を叩きつけると、まわりに火が噴き出します。',
               '温脈の近くに、熾甲の厚い強個体が居着きました。火の息と、のしかかりに注意してください。肩の熾甲を壊せば、ぶつかりの熱も弱まるはずです。'],
        eco=dict(look='黒褐色のしわの多い皮と、両肩を覆う赤い甲殻（熾甲）を持つ、太く重い四足の獣。頭は平たく、口が大きい。',
                 organ='肩の熾甲は、地の温脈の熱を蓄えて赤く光る。のどの奥で熱した息を吐く。',
                 moves=['噛みつき', '前脚の薙ぎ払い', '肩の熾甲での突進', '立ち上がって叩きつけ（火の噴き出し）', '火の息', '尾の回転', 'のしかかり'],
                 gear='火属性の武器と、火に強い防具。', armorLook='黒い皮を重ね、両肩に赤い甲殻の大きな肩当て。',
                 ecology={'diet': '温脈のそばの根と、熱で弱った獣。', 'behavior': '温石の上に腹を付けて熱をため、近づく物には肩からぶつかる。',
                          'territory': '伏熱石原の、温脈の原と石床。', 'rhythm': '冷える夜明けに温脈へ出て、昼は窪みで休む。',
                          'nest': '温石の窪みに、体を伏せて眠る。', 'relations': '熱を求めて、ほかの獣と温脈を取り合う。',
                          'juvenile': '幼体の熾甲は薄く、まだ光らない。', 'signs': '焦げた石と、深く重い四つの足跡。'}),
        parts=['頭', '左肩の熾甲', '右肩の熾甲', '尾'], statuses=[]),
    'murgant': dict(
        keys=['fur', 'shell', 'horn', 'bone', 'gland', 'core'],
        labels=[['長毛', '茸甲', '巻き角', '重骨', '胞子嚢', '菌核'], ['厚長毛', '大茸甲', '大巻き角', '堅重骨', '大胞子嚢', '極菌核']],
        breaks={'head': ['horn', 'fur'], 'shell': ['shell', 'core'], 'arm_l': ['bone', 'fur'], 'arm_r': ['bone', 'fur']},
        quests=['洞庭を覆う胞子', '菌甲獣、洞の奥に眠る'], client=['狩人組合', '受付ミナギ'],
        summary=['冷銅洞庭に、背に茸の甲を負った菌甲獣が棲みついた。甲を揺すって落とす胞子を吸うと、体が痺れて動けなくなる。甲を壊して、狩猟せよ。',
                 '菌甲獣の強個体が、洞庭の奥の平床を占めた。胞子の量が多く、立ち上がっての叩きつけでも胞子が落ちる。痺れに備えて挑め。'],
        board=['冷銅洞庭の外光の洞床が、胞子で白く煙っています。甲を揺すり始めたら、まわりに胞子が降ります。離れるか、甲の下から抜けてください。',
               '洞庭の奥に、甲の傘が何段も重なった菌甲獣が居ます。のしかかりと突進は重く、吐く胞子の息でも痺れます。'],
        eco=dict(look='白い長い毛に覆われた、象のように太い脚の四足の獣。背に、段々に重なった赤茶の茸の傘（茸の甲）を負う。長い首を低く垂らし、羊のような顔に小さな角がある。',
                 organ='背の茸の甲は、獣と共に生きる菌の塊。甲を揺すると、傘の裏から痺れる胞子が降る。のどの胞子嚢から、胞子を息で吐く。',
                 moves=['首を振っての頭突き', '前脚の踏みつけ・左右の連打', '甲を前へ出した突進', '立ち上がって叩きつけ（胞子が落ちる）', 'のしかかり', '甲を揺すって胞子を降らす（麻痺）', '胞子の息（麻痺）'],
                 gear='麻痺をためる武器と、麻痺への備えを持つ防具。', armorLook='長い毛皮を重ね、肩と背に段々の茸の傘の意匠。',
                 ecology={'diet': '洞の湿った苔と根。胞子で痺れた小さな獣も食べる。', 'behavior': 'ゆっくり歩きながら甲の胞子を撒き、洞に菌の床を広げる。',
                          'territory': '冷銅洞庭の、滴る岩盆と奥の平床。', 'rhythm': '湿った夜に動き、乾いた昼は奥の平床で甲を伏せて眠る。',
                          'nest': '菌の床の上に、甲を伏せて眠る。眠ると甲だけが岩のように見える。', 'relations': '胞子を嫌う獣は洞へ近づかない。ほかの大型の通り道を、菌の床でふさぐ。',
                          'juvenile': '幼体の甲は小さな茸の群れで、胞子はまだ落ちない。', 'signs': '白く煙る洞と、柱のような四つの足跡。'}),
        parts=['頭', '茸の甲', '左前脚', '右前脚'], statuses=['paralysis']),  # 登録簿の書き方（戦闘データは para）
}[KEY]
# 初級（★4。v0.119.0。D-228）: 初級の星の進め方（52 章）で、4 種は初級の ★4 の依頼になった。中級・上級の依頼はデータだけ残す（受付から隠れる）
R1INFO = {
    'durgand': dict(labels=['薄毛皮', '小爪', '小牙', '小轟嚢', '背毛', '風嚢'], quest='錆星に響く咆哮', client='高地の牧人',
                    summary='錆星高原の放牧地に、のどの袋をふくらませる大熊が下りてきた。袋が大きくふくらんだら、咆哮の衝撃が来る。離れて備え、狩猟せよ。',
                    board='錆星高原の放牧地に、大きな熊が居着きました。のどの二つの袋をふくらませて吠えると、近くの者は目を回して倒れます。袋がふくらむのを見たら、すぐ離れてください。'),
    'nazrok': dict(labels=['薄橙皮', '小爪', '若い噴き鼻', '尾皮', '小骨', '小水嚢'], quest='水場を荒らす鼻', client='断崖の水番',
                   summary='雨裂断崖の水場に、大きな鼻の穴から水を噴く獣が来ている。頭を後ろへ引いたら噴射の合図。正面に立たずに狩猟せよ。',
                   board='雨裂断崖の水場に、橙色の大きな獣が来ています。大きな鼻の穴から水を噴き出し、見張りが倒されました。頭を後ろへ引いた時は、横へ逃げてください。'),
    'skorva': dict(labels=['薄赤鱗', '小鉤爪', '小牙', '若い毒針', '尾皮', '毒液'], quest='河床の赤い針', client='河床の採集組合',
                   summary='枯響河床に、巻き上げた尾の先に毒の針を持つ大蜥蜴が現れた。尾を後ろへ引いたら、背の上から針が来る。尾を切れば針は使えない。',
                   board='枯響河床で、赤い大蜥蜴に刺された採集係が倒れました。巻き上げた尾の先に毒の針があります。尾を後ろへ引いた時は、背の横から離れてください。'),
    'balkadon': dict(labels=['薄黒皮', '小爪', '若い熾甲', '尾皮', '小骨', '熾片'], quest='石原の熱い肩', client='石原の見張り',
                     summary='伏熱石原に、肩に赤い甲殻を持つ黒い獣が現れた。肩を前へ出した突進と、立ち上がっての叩きつけで噴き出す火に備え、狩猟せよ。',
                     board='伏熱石原に、黒い大きな獣が来ています。肩の赤い甲殻が熱く、ぶつかられた荷車が焦げました。立ち上がった後に前脚を叩きつけると、まわりに火が噴き出します。'),
    # ★4 から ★5 へ上がる緊急（v0.123.0。D-232）
    'murgant': dict(labels=['毛', '茸の欠片', '小さな角', '骨', '胞子袋', '小菌核'], quest='胞子に煙る洞庭', client='狩人組合',
                    summary='冷銅洞庭に、背に茸の甲を負った大きな獣が現れた。甲を揺すって降らす胞子を吸うと、体が痺れる。この獣を狩らなければ、★5 へは上がれない。',
                    board='【緊急】冷銅洞庭の洞が、胞子で白く煙っています。背に茸の甲を負った菌甲獣ムルガントの仕業です。甲を揺すり始めたら離れ、胞子の息の正面に立たないでください。この獣を狩らなければ、★5 の依頼は出せません。'),
}[KEY]
KEYS = INFO['keys']
URGENT = sp.get('urgent', False)   # 初級の依頼が、昇級の緊急（掲示の lane = urgent・星 5）
LABELS = [[f'{T}の{x}' for x in L] for L in [R1INFO['labels']] + INFO['labels']]
QNAME = [R1INFO['quest']] + INFO['quests']
QSUM = [R1INFO['summary']] + INFO['summary']
QCLIENT = [R1INFO['client']] + INFO['client']
QBOARD = [R1INFO['board']] + INFO['board']
mats, loot, quests = [], [], []
for ri, rank in enumerate((1, 2, 3)):
    def mid(k): return f'mat.{KEY}.{k}.r{rank}'
    mats.extend({'id': mid(k), 'name': v, 'rarity': rank + 2 + (k == 'gland')} for k, v in zip(KEYS, LABELS[ri]))

    def pool(items, weights, count): return {'count': count, 'table': [{'itemId': mid(k), 'weight': w} for k, w in zip(items, weights)]}
    tbl = {'id': f'loot.{KEY}' + ('' if rank == 2 else f'.r{rank}'), 'carve': pool(KEYS, [34, 18, 16, 12, 12, 8], 3), 'capture': pool(KEYS, [26, 16, 16, 14, 12, 16], 4),
           'breaks': {pid: pool(it, [70, 30], 1) for pid, it in INFO['breaks'].items()}}
    if 'severed' in INFO: tbl['severed'] = {'tail': pool(INFO['severed'], [55, 30, 15], 1)}
    loot.append(tbl)
    q = dict(id=f'quest.{KEY}.r{rank}', name=QNAME[ri], kind='hunt', summary=QSUM[ri], mapId=f'map.{sp["field"]}.survey', fieldId=f'field.{sp["field"]}',
             targetMonsterId=sp['id'], rankId=f'rank.{rank}',
             # 初級の requires は、掲示の progression が決める（src/data/progression.ts）
             requires=[] if rank == 1 else ['quest.basin.003'] if rank == 2 else ['quest.basin.r2.001', f'quest.{KEY}.r2'],
             monsterSpawn={'x': 900, 'z': 16, 'yaw': math.pi}, timeLimitTicks=[126000, 126000, 162000][ri], fieldTimeLimitTicks=[126000, 126000, 162000][ri],
             maxFaints=3, returnTicks=3600,
             supplies=[{'itemId': i, 'count': c} for i, c in [('item.heal_tonic', 8 if not URGENT else 10), ('item.bind_trap', 1), ('item.calm_orb', 3), ('item.whetstone', 4)] + ([('item.antidote', 3)] if KEY == 'skorva' else [])],
             rewards={'money': sp['money'][rank - 1], 'items': [{'itemId': mid(KEYS[0]), 'count': 2 if rank == 2 else 1}]}, monsterAttackScale=sp['attackScale'][rank - 1])
    quests.append(q)
write(f'items_{KEY}.json', {'schemaVersion': 1, 'items': [], 'materials': mats})
write(f'loot_{KEY}.json', {'schemaVersion': 1, 'tables': loot})
write(f'quests_{KEY}.json', {'schemaVersion': 1, 'quests': quests})

NOTES = P / 'data'
eco = INFO['eco']
size = round(float(max(np.ptp(bind[:, 2]), 1.0)), 1)
species = {'id': sp['id'], 'title': T, 'name': sp['name'], 'class': 'large', 'variant': 'base', 'rank': 'rank.1', 'frame': 'frame.quad_heavy',
           'size': size, 'habitat': sp['fieldName'], 'elements': [EL or 'none'], 'statuses': INFO['statuses'], 'weak': sp['weak'], 'resist': sp['resist'],
           'look': eco['look'], 'organ': eco['organ'], 'moves': eco['moves'], 'parts': INFO['parts'], 'materials': LABELS[0],
           'gear': eco['gear'], 'armorLook': eco['armorLook'], 'ecology': eco['ecology']}
write(f'bestiary_{KEY}.json', {'species': [species]}, NOTES)
write(f'{KEY}_opening_report.json', opening_report, NOTES)
write(f'{KEY}_board.json', [{'questId': q['id'], 'stars': 6 if q['rankId'] == 'rank.3' else 5 if URGENT and i == 0 else 4,
                             'lane': 'urgent' if URGENT and i == 0 else 'free', 'client': QCLIENT[i],
                             'clearMinutes': [[16, 24], [18, 26], [24, 34]][i], 'text': QBOARD[i]} for i, q in enumerate(quests)], NOTES)
print(KEY, 'baked', len(acts), 'actions', len(tracks), 'tracks', len(opening_report), 'openings', len(mats), 'materials', flush=True)
