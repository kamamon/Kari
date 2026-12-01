"""★3 の緊急の 2 種の戦闘データ・素材・依頼を、作ったモデル（GLB）の動きから作る（npm run veilarn:bake・ignavorg:bake。Kari（Claude）。v0.110.0）。

  tools/out/<種>/<種>_game.glb（npm run <種>:build の出力）
    → public/data/monsters/<種>.json   部位・当たりの形・AI の表
      public/data/actions/<種>.json    技（判定の区間・後隙の反撃の区間・向き直り・突進の制動・地面の判定）
      public/data/tracks/<種>.json     攻撃の判定の軌道（60Hz。骨の位置から）
      public/data/curves_<種>.json     技の移動
      public/data/follow/<種>.json     攻撃を受ける部位の追従の表
      public/data/items_<種>.json・loot_<種>.json・quests_<種>.json  素材 18・剥ぎ取りと報酬の表・依頼 3（緊急 1・中級・上級）
      tools/wyvern/data/<種>_opening_report.json  後隙の反撃の区間で測った値
      tools/wyvern/data/bestiary_<種>.json        登録簿の行（npm run bestiary:import へ渡す案）

作りは tools/grabog/bake_grabog.py と同じ（骨の位置を 60Hz で求め、部位の形と攻撃の判定を骨に付ける）。出力は手で編集しない。
値（体力・威力・部位の硬さ・技の間合い）は Kari の仮の値（Claude。v0.110.0）。種で違う所は、下の SP（種の表）と species.py。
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
from build_wyvern import FLIGHT  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('--species', required=True, choices=sorted(SPECIES))
ap.add_argument('--model', type=Path)
ap.add_argument('--out', type=Path, default=ROOT / 'public/data')
args = ap.parse_args()
KEY = args.species
sp = SPECIES[KEY]
S = sp['S']
PRE = sp['prefix'] + '_'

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
    for c in a['channels']:
        s = a['samplers'][c['sampler']]
        x = acc(s['input']).ravel()
        y = acc(s['output'])
        u = np.clip(t, x[0], x[-1])
        i = c['target']['node']
        if c['target']['path'] == 'rotation': q[:, i] = Slerp(x, Rotation.from_quat(y))(u).as_quat()
        elif c['target']['path'] == 'translation': tr[:, i] = np.stack([np.interp(u, x, y[:, j]) for j in range(3)], 1)
    rot = Rotation.from_quat(q.reshape(-1, 4)).as_matrix().reshape(D + 1, K, 3, 3)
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
R_HEAD, R_NECK, R_BODY, R_TAIL = gi['head'] * S * 1.25, gi['neck'] * S * 1.2, gi['body'] * S * 1.05, gi['tail'][1] * S * 1.3
FIRE = sp['element'] == 'fire'

# ---------------------------------------------------------------- 部位
# (id, 名前, 肉質 [斬, 打, 弾], 属性の係数, 壊れるまで, 材質, 形 [(端 a, 端 b, 半径)])
PARTS = [
    ('head', '頭', [.70, .72, .62], .28, 300, 'hide', [(B('head'), B('snout'), R_HEAD)]),
    ('neck', '首', [.50, .48, .46], .22, None, 'hide', [(B('neck_1'), B('head'), R_NECK)]),
    *[(f'wing_{s}', f'{nm}翼', [.62, .45, .66], .30, 220, 'hide', [
        (B(f'wing_root_{s}'), B(f'wing_wrist_{s}'), .55 * S / 5.6),
        (B(f'wing_wrist_{s}'), between(f'wing_f1_{s}', f'wing_wrist_{s}', -1.0), .9 * S / 5.6),
        (B(f'wing_wrist_{s}'), between(f'wing_f3_{s}', f'wing_wrist_{s}', -.8), .9 * S / 5.6)]) for s, nm in SIDES],
    ('tail', '尾', [.52, .40, .48], .22, 260, 'hide', [(B('tail_2'), B('tail_5'), R_TAIL)]),
    *[(f'arm_{s}', f'{nm}前脚', [.44, .46, .40], .20, None, 'hide', [
        (B(f'fore_shoulder_{s}'), B(f'fore_elbow_{s}'), .55 * S / 5.6), (B(f'fore_elbow_{s}'), B(f'fore_tip_{s}'), .45 * S / 5.6)]) for s, nm in SIDES],
    ('hind', '後脚', [.42, .48, .38], .20, None, 'hide', [
        *[(B(f'hind_hip_{s}'), B(f'hind_knee_{s}'), .75 * S / 5.6) for s, _ in SIDES],
        *[(B(f'hind_knee_{s}'), B(f'hind_foot_{s}'), .5 * S / 5.6) for s, _ in SIDES]]),
    ('body', '胴', [.38 if FIRE else .44, .46, .38], .20, None, 'shell' if FIRE else 'hide', [
        (B('pelvis'), B('chest'), R_BODY), (B('tail_1'), B('pelvis'), R_BODY * .8)]),
]
parts, anchors = [], []
for pid, name, z, ez, bd, mat, shapes in PARTS:
    topple = pid == 'hind'
    p = dict(id=pid, name=name, hitzone=dict(zip(['cut', 'blunt', 'shot'], z)), elementZone=ez, breakDurability=bd, material=mat,
             flinch=dict(threshold=240 if topple else 180, growth=70, ticks=196 if topple else 56, **({'topple': True} if topple else {})),
             shapes=[{'a': vec(pos(a)), 'b': vec(pos(b)), 'r': round(r, 3)} for a, b, r in shapes])
    if pid == 'head': p['head'] = True
    if bd: p['brokenHitzone'] = dict(zip(['cut', 'blunt', 'shot'], [round(min(.95, x + .12), 2) for x in z]))
    parts.append(p)
    anchors.extend((pid, i, v) for i, v in enumerate(shapes))

# ---------------------------------------------------------------- 技
BODY = (B('pelvis'), B('chest'))
SN = B('snout')
STATUS = {'kind': sp['status'], 'power': 28} if sp['status'] else None
f2 = 1.06 if FIRE else 1.0      # 焔殻竜は、重く強い
# 名前 → (威力, 種類, 端 a, 端 b, 半径, 状態異常)
ATTACKS = {
    'bite': (round(24 * f2), 'cut', B('head'), B('snout', 0, -.2, .5), R_HEAD * 1.15, None),
    'tail_spin': (round(22 * f2), 'blunt', B('tail_1'), B('tail_5'), R_TAIL * 1.15, None),
    'charge': (round(27 * f2), 'blunt', *BODY, R_BODY * 1.15, None),
    'breath': (round(14 * f2), 'blunt', SN, B('snout', 0, -.6, 2.0), .7, STATUS),
    'breath_triple': (round(12 * f2), 'blunt', SN, B('snout', 0, -.6, 2.0), .95, STATUS),
    'backstep_breath': (round(12 * f2), 'blunt', SN, B('snout', 0, -.6, 2.0), .6, STATUS),
    'hover_rain': (round(25 * f2), 'blunt', *BODY, R_BODY * 1.05, None),
    'dive': (round(30 * f2), 'blunt', *BODY, R_BODY * 1.3, None),
    'stomp': (round(22 * f2), 'blunt', B('fore_hand_l'), B('fore_hand_r'), .8 * S / 5.6, None),
}
for s, _ in SIDES:
    ATTACKS[f'wing_{s}'] = (round(19 * f2), 'blunt', B(f'wing_elbow_{s}'), between(f'wing_f2_{s}', f'wing_wrist_{s}', -1.0), 1.4 * S / 5.6, None)
LOOK = 'fire' if FIRE else 'mist'
HST = {'status': {'kind': sp['status'], 'power': 34}} if sp['status'] else {}
# 地面の判定: 名前 → [(区間の何番目, 威力, 数, 半径, 散らばり, 並べ方, 打ち出す所)]
HAZARDS = {
    'breath': [(0, round(18 * f2), 4, 1.3, 1.6, 'line', SN)],
    'breath_triple': [(i, round(14 * f2), 3, 1.2, 1.4, 'line', SN) for i in range(3)],
    'backstep_breath': [(0, round(16 * f2), 3, 1.2, 1.4, 'line', SN)],
    'hover_rain': [(None, round(18 * f2), 5, 1.5, 7.0, 'around', None)],
}
HAZARD_TICK = {'hover_rain': 140}
# 技の移動: 名前 → (距離 m, 向き °, 動き始める tick, 止まる tick)
MOVES = {
    'bite': (1.8, 0, 32, 48), 'charge': (19.0 if FIRE else 17.0, 0, 52, 176), 'dive': (18.0, 0, 150, 190),
    'backstep_breath': (7.0, 180, 16, 60), 'retreat': (7.0, 180, 14, 60), 'stomp': (1.2, 0, 66, 80),
}
SPINS = {'turn_l': (90, 6, 72), 'turn_r': (-90, 6, 72), 'pivot_l': (180, 6, 96), 'pivot_r': (-180, 6, 96), 'tail_spin': (360, 56, 100)}
BRAKE = {'charge': (52, 176)}
ORDER = [*ATTACKS, 'turn_l', 'turn_r', 'pivot_l', 'pivot_r', 'roar', 'threat', 'retreat']
OPEN_PARTS = {'tail_spin': ['tail', 'head', 'body'], 'dive': ['head', 'wing_l', 'body'], 'hover_rain': ['head', 'wing_l', 'body']}
ROAR = 'galdros_roar'
SOUND = {'bite': 'galdros_swing', 'wing_l': 'galdros_swing', 'wing_r': 'galdros_swing', 'tail_spin': 'galdros_swing',
         'breath': 'water_jet', 'breath_triple': 'water_jet', 'backstep_breath': 'water_jet'}

acts, tracks, curves, follow, opening_report = [], [], [], {}, []


def follow_grid(f, D):
    ts = [min(i * 6, D - 1) for i in range(math.ceil((D - 1) / 6) + 1)]
    return {'shapes': [{'part': pid, 'i': i, 'd': [np.rint(np.r_[pos(a, f, t) - pos(a), pos(b, f, t) - pos(b)] * 100).astype(int).tolist() for t in ts]} for pid, i, (a, b, r) in anchors]}


def opening_of(name, f, D, last, hazards):
    start = math.ceil((last + 30) / 6) * 6
    end = math.floor((D - 12) / 6) * 6
    start = max(start, math.ceil(max([0] + [h['tick'] + h['warnTicks'] + h['activeTicks'] for h in hazards]) / 6) * 6)
    if end - start < 30: return None
    for pid in OPEN_PARTS.get(name, ['head', 'neck', 'body']):
        shapes = next(x[-1] for x in PARTS if x[0] == pid)
        p = np.array([[np.r_[pos(a, f, t), pos(b, f, t)] for a, b, r in shapes] for t in range(start, end + 1)])
        low = max(min(min(p[t, i, 1], p[t, i, 4]) - shapes[i][2] for i in range(len(shapes))) for t in range(len(p)))
        step = float(np.linalg.norm(np.diff(p, axis=0).reshape(-1, 3), axis=1).max())
        if low <= 1.6 and step <= .02:
            opening_report.append([name, pid, start, end, round(float(low), 3), round(step, 5)])
            return {'partId': pid, 'from': start, 'to': end}
        print('  opening?', name, pid, start, end, round(float(low), 3), round(step, 5), file=sys.stderr)
    return None


for name in ORDER:
    ex = an[name]['extras']
    D = ex['durationTicks']
    wins = ex['hitWindows'] if name in ATTACKS else []
    f = frames(name)
    ph = [{'id': 'startup', 'from': 0, 'to': wins[0][0]}, {'id': 'active', 'from': wins[0][0], 'to': wins[-1][1]}, {'id': 'recovery', 'from': wins[-1][1], 'to': D}] if wins else [{'id': 'startup', 'from': 0, 'to': D}]
    a = dict(schemaVersion=1, actionId=BASE + name, clip=PRE + name, tickRate=60, durationTicks=D, phases=ph, rootMotion={'mode': 'none'}, hitWindows=[], cancelWindows=[], events=[], onFinish='keep')
    if name in MOVES:
        dist, angle, m0, m1 = MOVES[name]
        a['rootMotion'] = {'mode': 'controller', 'curveId': f'{PRE}move_' + name, **({'dirDeg': angle} if angle else {})}
        curves.append({'id': f'{PRE}move_' + name, 'keys': [[0, 0], [m0, 0], [m1, dist], [D, dist]]})
    if name in BRAKE: a['brake'] = {'from': BRAKE[name][0], 'to': BRAKE[name][1]}
    if name in SPINS:
        deg, s0, s1 = SPINS[name]
        a['spin'] = {'from': s0, 'to': s1, 'degrees': deg}
    if name in ATTACKS:
        dmg, kind, aa, bb, rad, status = ATTACKS[name]
        L = float(np.linalg.norm(pos(bb) - pos(aa)))
        tid = f'{PRE}track_' + name
        keys = []
        for t in range(D + 1):
            p0 = pos(aa, f, t)
            v = pos(bb, f, t) - p0
            keys.append({'t': t, 'grip': vec(p0), 'dir': vec(v / max(1e-9, np.linalg.norm(v)))})
        tracks.append({'id': tid, 'radius': round(rad, 3), 'from': 0, 'to': round(L, 5), 'keys': keys})
        for k, (s, e) in enumerate(wins):
            hw = dict(id='strike' + str(k + 1), **{'from': s, 'to': e}, shapeTrack=tid, damageType=kind, damageCoefficient=1, maxHitsPerTarget=1, hitstopTicks=0,
                      baseDamage=dmg, guardable=True, guardCost=dmg + 8, reaction='knockdown' if dmg >= 24 else 'flinch')
            if status: hw['status'] = status
            a['hitWindows'].append(hw)
        heavy = name in ('charge', 'dive', 'hover_rain', 'stomp')
        a['events'] = [{'tick': max(0, wins[0][0] - 16), 'type': 'sound', 'id': 'galdros_warn'}] + [{'tick': s, 'type': 'sound', 'id': 'ground_slam' if heavy else SOUND.get(name, 'galdros_swing')} for s, e in wins]
    if name in HAZARDS:
        a['hazards'] = []
        for wi, dmg, num, rad, spread, pattern, org in HAZARDS[name]:
            s = HAZARD_TICK[name] if wi is None else wins[wi][0]
            hz = dict(tick=s, count=num, spread=spread, radius=rad, warnTicks=44 if pattern == 'around' else 30, activeTicks=8, baseDamage=dmg,
                      reaction='knockdown' if dmg >= 24 else 'flinch', look=LOOK, pattern=pattern, **HST)
            if org: hz.update(origin=vec(pos(org, f, s) * [1, 0, 1] + [0, .5, 0]), peak=1.4)
            a['hazards'].append(hz)
            a['events'].append({'tick': s, 'type': 'sound', 'id': 'water_plunge' if not FIRE else 'ground_slam'})
    if wins:
        op = opening_of(name, f, D, wins[-1][1], a.get('hazards', []))
        if op is None: raise ValueError(('後隙の反撃の区間が取れない', name))
        a['opening'] = op
        if not name.startswith('wing_') and name not in ('tail_spin', 'stomp', 'hover_rain'):
            a['turning'] = {'untilTick': max(10, wins[0][0] - 10), 'maxDegreesPerSecond': 75}
    if name == 'roar': a['events'] = [{'tick': 20, 'type': 'sound', 'id': ROAR}, {'tick': 30, 'type': 'sound', 'id': 'beast_cry'}]
    if name == 'threat': a['events'] = [{'tick': 24, 'type': 'sound', 'id': 'galdros_warn'}]
    if name == 'retreat': a['events'] = [{'tick': 14, 'type': 'sound', 'id': 'ground_slam'}]
    a['events'].sort(key=lambda e: e['tick'])
    acts.append(a)
    follow[a['actionId']] = follow_grid(f, D)

# (技, 近, 遠, 角度, 重み, 待ち tick, 側, 前の空き m, 角度の下限)。種で重みを変える（霧翼竜 = 息と空から、焔殻竜 = 突進と踏みつけ）
W = (lambda a, b: b) if FIRE else (lambda a, b: a)
CHOICES = [
    ('bite', 0, 7.5, 35, 3.0, 180, None, 0, 0),
    ('tail_spin', 0, 9.5, 180, 1.0, 720, None, 0, 0),
    ('wing_l', 0, 8.0, 115, 2.2, 220, 'left', 0, 25), ('wing_r', 0, 8.0, 115, 2.2, 220, 'right', 0, 25),
    ('charge', 9, 28, 25, W(1.4, 2.6), 520, None, 16, 0),
    ('breath', 8, 22, 30, W(2.6, 1.8), 300, None, 0, 0),
    ('breath_triple', 10, 24, 35, W(1.6, 2.0), 620, None, 0, 0),
    ('hover_rain', 5, 20, 60, W(1.3, .8), 900, None, 0, 0),
    ('dive', 12, 28, 30, W(1.6, 1.0), 720, None, 18, 0),
    ('stomp', 0, 7.0, 50, W(.6, .9), 900, None, 0, 0),
    ('backstep_breath', 0, 6.0, 40, .5, 1200, None, 0, 0),
    ('threat', 7, 16, 65, .5, 800, None, 0, 0),
    ('retreat', 0, 4.0, 60, .7, 480, None, 0, 0),
]
choices = []
for nm, lo, hi, ang, w, cd, side, clear, lo_ang in CHOICES:
    c = dict(actionId=BASE + nm, minDist=lo, maxDist=hi, maxAngleDeg=ang, weight=w, cooldownTicks=cd)
    if side: c['side'] = side
    if lo_ang: c['minAngleDeg'] = lo_ang
    if clear: c['clearAhead'] = clear
    choices.append(c)

ch, pe = bind[J['chest']][2], bind[J['pelvis']][2]
monster = dict(
    schemaVersion=1, id=sp['id'], name=f"{sp['title']} {sp['name']}", rigFamily=f'wyvern_{KEY}', assetId=f'model.monster.{KEY}',
    hp=sp['hp'][0], bodyRadius=round(R_BODY * 1.6, 2), turnDegPerSec=75 if not FIRE else 65, moveSpeed=sp['speed'][0], captureAllowed=True,
    element=sp['element'], weak=sp['weak'], resist=sp['resist'],
    lootId=f'loot.{KEY}', lootByRank={'rank.2': f'loot.{KEY}.r2', 'rank.3': f'loot.{KEY}.r3'},
    capture={'hpRatio': .22, 'tranqNeeded': 2, 'tranqDecayTicks': 900}, respawnTicks=None, breakStaggerTicks=84,
    collision=[{'z': round(float(ch), 2), 'r': round(R_BODY * 1.15, 2)}, {'z': round(float(pe), 2), 'r': round(R_BODY * 1.25, 2)}],
    approach={'stopDist': 6.0, 'faceDeg': 50},
    turnSteps={'faceDeg': 50, 'backDeg': 130, 'left': BASE + 'turn_l', 'right': BASE + 'turn_r', 'backLeft': BASE + 'pivot_l', 'backRight': BASE + 'pivot_r'},
    discover={'range': 24, 'fovDeg': 150, 'closeRange': 8, 'actionId': BASE + 'roar'},
    rage={'threshold': 560, 'durationTicks': 1800, 'actionId': BASE + 'roar', 'speedScale': 1.12, 'damageScale': 1.15, 'cooldownScale': .8},
    # 飛んでエリアを移る（v0.111.0。D-220）。時間は動き takeoff・land の長さと、build_wyvern.py の FLIGHT
    flight={'takeoffTicks': an['takeoff']['extras']['durationTicks'], **{k: FLIGHT[k] for k in ('outTicks', 'inTicks')},
            'landTicks': an['land']['extras']['durationTicks'], **{k: FLIGHT[k] for k in ('hover', 'climb', 'cruise', 'inDist')}},
    parts=parts, ai={'aggroRange': 200, 'cooldownTicks': [32, 64], 'choices': choices})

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

# ---------------------------------------------------------------- 素材・剥ぎ取り・依頼
T = sp['title']
if FIRE:
    KEYS = ['scale', 'claw', 'membrane', 'shell', 'tail', 'gland']
    LABELS = [[f'{T}の鱗', f'{T}の爪', f'{T}の翼膜', f'{T}の焔殻', f'{T}の尾', f'{T}の火炎嚢'],
              [f'{T}の上鱗', f'{T}の鋭爪', f'{T}の上翼膜', f'{T}の灼殻', f'{T}の剛尾', f'{T}の爆炎嚢'],
              [f'{T}の厚鱗', f'{T}の重爪', f'{T}の厚翼膜', f'{T}の獄殻', f'{T}の極尾', f'{T}の極炎嚢']]
    BREAKS = {'head': ['shell', 'scale'], 'wing_l': ['membrane', 'claw'], 'wing_r': ['membrane', 'claw'], 'tail': ['tail', 'shell']}
    QUEST_NAMES = ['燠脈を焦がす焔殻', '焔殻竜、台地を焼く', '燠火に棲む王']
    SUMMARY = '燠脈台地に焔殻竜が現れた。火の息と突進を見極め、頭と翼を狙え。'
    CLIENT = '台地の見張り番'
else:
    KEYS = ['scale', 'claw', 'membrane', 'horn', 'tail', 'gland']
    LABELS = [[f'{T}の鱗', f'{T}の爪', f'{T}の翼膜', f'{T}の冠角', f'{T}の尾', f'{T}の霧腺'],
              [f'{T}の上鱗', f'{T}の鋭爪', f'{T}の上翼膜', f'{T}の鋭冠角', f'{T}の剛尾', f'{T}の濃霧腺'],
              [f'{T}の厚鱗', f'{T}の重爪', f'{T}の厚翼膜', f'{T}の天冠角', f'{T}の極尾', f'{T}の極霧腺']]
    BREAKS = {'head': ['horn', 'scale'], 'wing_l': ['membrane', 'claw'], 'wing_r': ['membrane', 'claw'], 'tail': ['tail', 'scale']}
    QUEST_NAMES = ['重霧の白き翼', '霧翼竜、環谷を覆う', '白霧の王の翼']
    SUMMARY = '重霧環谷に霧翼竜が現れた。眠りを誘う霧の息と、空からの急降下に備えよ。'
    CLIENT = '環谷の調査班'
# ★3 の緊急（2 種の初級）: 初級の最後（グラボッグ）と ★3 の 2 頭の狩猟の後に開く。★4 の依頼は、どれも 2 つの緊急の両方の後（D-219）
URGENT_REQUIRES = ['quest.grabog.r1', 'quest.spinegale.r1.twin']
URGENT = ['quest.veilarn.r1', 'quest.ignavorg.r1']
mats, loot, quests = [], [], []
for rank in range(1, 4):
    def mid(k): return f'mat.{KEY}.{k}.r{rank}'
    mats.extend({'id': mid(k), 'name': v, 'rarity': rank + 2 + (k == 'gland')} for k, v in zip(KEYS, LABELS[rank - 1]))

    def pool(items, weights, count): return {'count': count, 'table': [{'itemId': mid(k), 'weight': w} for k, w in zip(items, weights)]}
    loot.append({'id': f'loot.{KEY}' + ('' if rank == 1 else f'.r{rank}'), 'carve': pool(KEYS, [34, 18, 16, 12, 10, 10], 3), 'capture': pool(KEYS, [26, 16, 16, 14, 10, 18], 4),
                 'breaks': {pid: pool(it, [70, 30], 1) for pid, it in BREAKS.items()}})
    q = dict(id=f'quest.{KEY}.r{rank}', name=QUEST_NAMES[rank - 1], kind='hunt', summary=SUMMARY, mapId=f'map.{sp["field"]}.survey', fieldId=f'field.{sp["field"]}',
             targetMonsterId=sp['id'], rankId=f'rank.{rank}',
             requires=URGENT_REQUIRES if rank == 1 else ['quest.basin.003', *URGENT] if rank == 2 else ['quest.basin.r2.001', f'quest.{KEY}.r2'],
             monsterSpawn={'x': 900, 'z': 16, 'yaw': math.pi}, timeLimitTicks=[108000, 126000, 162000][rank - 1], fieldTimeLimitTicks=[108000, 126000, 162000][rank - 1],
             maxFaints=3, returnTicks=3600,
             supplies=[{'itemId': i, 'count': c} for i, c in [('item.heal_tonic', 8), ('item.bind_trap', 1), ('item.calm_orb', 3), ('item.whetstone', 4)]],
             rewards={'money': sp['money'][rank - 1], 'items': [{'itemId': mid('scale'), 'count': 2 if rank == 1 else 1}]}, monsterAttackScale=sp['attackScale'][rank - 1])
    quests.append(q)
write(f'items_{KEY}.json', {'schemaVersion': 1, 'items': [], 'materials': mats})
write(f'loot_{KEY}.json', {'schemaVersion': 1, 'tables': loot})
write(f'quests_{KEY}.json', {'schemaVersion': 1, 'quests': quests})

NOTES = P / 'data'
if FIRE:
    eco = dict(look='赤茶の焔殻に覆われた、太い四肢と大きな翼を持つ竜。背と尾に棘が並び、腹は白い。',
               organ='喉の奥の火炎嚢に可燃の油をため、牙で火花を起こして吐く。焔殻は熱を蓄えて、怒ると赤く光る。',
               moves=['噛みつき', '尾の回転', '翼の打ち払い', '突進', '火の息・三連の火球・退きながらの息', '空からの火の雨', '急降下', '前脚の踏みつけ'],
               gear='火属性の武器と、火に強い防具。', armorLook='赤茶の殻板を重ね、肩と腰に翼膜の垂れを付ける。',
               ecology={'diet': '台地の大きな獣を、火で弱らせてから食べる。', 'behavior': '晶脈の温い割れ目に腹を付けて熱を取り、近づく物を突進で追い払う。',
                        'territory': '割れ目の多い燠脈台地の高い段。', 'rhythm': '冷える夜明けに翼を広げて体を温める。',
                        'nest': '熱い割れ目の上の窪みに、尾で体を巻いて眠る。', 'relations': '霧翼竜とは住む所を分ける。', 'juvenile': '幼体の殻は薄く、火を吐けない。', 'signs': '焦げた草と、割れた岩に残る爪の跡。'})
else:
    eco = dict(look='白から真珠色に光る鱗と、冠のような角を持つ細身の竜。大きな翼膜は薄く透ける。',
               organ='喉の霧腺で冷たい霧を作り、吸った獣を眠らせる。鱗は霧の粒で光を散らし、霧の中で見えにくい。',
               moves=['噛みつき', '尾の回転', '翼の打ち払い', '突進', '眠りの霧の息・三連の霧玉・退きながらの息', '空からの霧の雨', '急降下', '前脚の踏みつけ'],
               gear='霧属性の武器と、霧と氷に強い防具。', armorLook='真珠色の鱗を細かく重ね、背に薄い翼膜の外套。',
               ecology={'diet': '霧で眠らせた獣を、空から運んで食べる。', 'behavior': '霧の濃い朝に低く飛び、尾根から谷を見下ろす。',
                        'territory': '霧の溜まる環状の谷と、岩棚の上。', 'rhythm': '霧の濃い朝と夕に動く。',
                        'nest': '尾根の岩棚で、翼で体を包んで眠る。', 'relations': '焔殻竜とは住む所を分ける。', 'juvenile': '幼体の冠角は短く、霧は薄い。', 'signs': '濡れた岩に残る白い鱗と、草を押し倒した翼の跡。'})
species = {'id': sp['id'], 'title': T, 'name': sp['name'], 'class': 'large', 'variant': 'base', 'rank': 'rank.1', 'frame': 'frame.quad_heavy',
           'size': round(float(S * 1.785 if not FIRE else S * 1.68), 1), 'habitat': sp['fieldName'], 'elements': [sp['element']],
           'statuses': ['sleep'] if sp['status'] == 'sleep' else [], 'weak': sp['weak'], 'resist': sp['resist'],
           'look': eco['look'], 'organ': eco['organ'], 'moves': eco['moves'], 'parts': ['頭', '左翼', '右翼', '尾'], 'materials': LABELS[0],
           'gear': eco['gear'], 'armorLook': eco['armorLook'], 'ecology': eco['ecology']}
write(f'bestiary_{KEY}.json', {'species': [species]}, NOTES)
write(f'{KEY}_opening_report.json', opening_report, NOTES)
print(KEY, 'baked', len(acts), 'actions', len(tracks), 'tracks', len(opening_report), 'openings', len(mats), 'materials', flush=True)
