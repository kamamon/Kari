"""紡嵐蛛アラグネルの戦闘データ・素材・依頼を、作ったモデル（GLB）の動きから作る（npm run aragnel:bake。Kari（Claude）。v0.112.0）。

  tools/out/aragnel/aragnel_game.glb（npm run aragnel:build の出力）
    → public/data/monsters/aragnel.json   部位・当たりの形・AI の表
      public/data/actions/aragnel.json    技（判定の区間・後隙の反撃の区間・向き直り・突進の制動・地面の判定）
      public/data/tracks/aragnel.json     攻撃の判定の軌道（60Hz。骨の位置から）
      public/data/curves_aragnel.json     技の移動
      public/data/follow/aragnel.json     攻撃を受ける部位の追従の表
      public/data/items_aragnel.json・loot_aragnel.json・quests_aragnel.json  素材 12・剥ぎ取りと報酬の表・依頼 2（★4 中級・★6 上級）
      tools/aragnel/data/aragnel_opening_report.json  後隙の反撃の区間で測った値
      tools/aragnel/data/bestiary_aragnel.json        登録簿の行（npm run bestiary:import へ渡す案）

作りは tools/wyvern/bake_wyvern.py と同じ（骨の位置を 60Hz で求め、部位の形と攻撃の判定を骨に付ける）。出力は手で編集しない。
値（体力・威力・部位の硬さ・技の間合い）は Kari の仮の値（Claude。v0.112.0）。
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
from species import SP as sp  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('--model', type=Path)
ap.add_argument('--out', type=Path, default=ROOT / 'public/data')
args = ap.parse_args()
KEY = sp['key']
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
R_HEAD, R_BODY, R_ABD, R_LEG = gi['head'] * S * 1.3, gi['body'] * S * 1.1, gi['abd'][1] * S * 1.0, gi['leg'][0] * S * 1.6
CAP_END = between('abd_3', 'abd_2', -.9)   # 漏斗の先（腹の先から、さらに先へ）

# ---------------------------------------------------------------- 部位
# (id, 名前, 肉質 [斬, 打, 弾], 属性の係数, 壊れるまで, 材質, 形 [(端 a, 端 b, 半径)])
PARTS = [
    ('head', '頭', [.68, .70, .60], .26, 280, 'shell', [(B('head'), B('head', 0, -.1, .9), R_HEAD)]),
    ('body', '頭胸部', [.40, .46, .36], .18, None, 'shell', [(B('body', 0, 0, -1.2), B('head'), R_BODY)]),
    ('abdomen', '腹', [.60, .52, .58], .26, None, 'hide', [(B('abd_1'), B('abd_2'), R_ABD)]),
    ('cap', '風嚢', [.66, .58, .64], .30, 260, 'hide', [(B('abd_2'), CAP_END, R_ABD * 1.05)]),
    *[(f'arm_{s}', f'{nm}前脚', [.44, .40, .42], .18, None, 'shell', [
        (B(f'leg1_hip_{s}'), B(f'leg1_knee_{s}'), R_LEG), (B(f'leg1_knee_{s}'), B(f'leg1_tip_{s}'), R_LEG * .8),
        (B(f'leg2_hip_{s}'), B(f'leg2_knee_{s}'), R_LEG), (B(f'leg2_knee_{s}'), B(f'leg2_tip_{s}'), R_LEG * .8)]) for s, nm in SIDES],
    ('legs', '後脚', [.42, .44, .38], .18, None, 'shell', [
        *[(B(f'leg{i}_hip_{s}'), B(f'leg{i}_knee_{s}'), R_LEG) for i in (3, 4, 5) for s, _ in SIDES],
        *[(B(f'leg{i}_knee_{s}'), B(f'leg{i}_foot_{s}'), R_LEG * .8) for i in (3, 4, 5) for s, _ in SIDES]]),
]
parts, anchors = [], []
for pid, name, z, ez, bd, mat, shapes in PARTS:
    topple = pid == 'legs'
    p = dict(id=pid, name=name, hitzone=dict(zip(['cut', 'blunt', 'shot'], z)), elementZone=ez, breakDurability=bd, material=mat,
             flinch=dict(threshold=260 if topple else 180, growth=70, ticks=196 if topple else 56, **({'topple': True} if topple else {})),
             shapes=[{'a': vec(pos(a)), 'b': vec(pos(b)), 'r': round(r, 3)} for a, b, r in shapes])
    if pid == 'head': p['head'] = True
    if bd: p['brokenHitzone'] = dict(zip(['cut', 'blunt', 'shot'], [round(min(.95, x + .12), 2) for x in z]))
    parts.append(p)
    anchors.extend((pid, i, v) for i, v in enumerate(shapes))

# ---------------------------------------------------------------- 技
BODY = (B('body', 0, 0, -1.2), B('head'))
HEAD = B('head')
POISON = {'kind': 'poison', 'power': 26}
# 風の筋: 頭の前の地面の近くを、前へまっすぐ（判定の形。風の見た目は地面の判定）
GUST = (B('head', 0, -1.0, .6), B('head', 0, -1.4, 7.0))
# 名前 → (威力, 種類, 端 a, 端 b, 半径, 状態異常)
ATTACKS = {
    'bite': (22, 'cut', HEAD, B('head', 0, -.5, 1.6), R_HEAD * 1.1, POISON),
    'pounce': (28, 'blunt', *BODY, R_BODY * 1.3, None),
    'abd_slam': (30, 'blunt', B('abd_2'), CAP_END, R_ABD * 1.15, None),
    'gust': (18, 'blunt', *GUST, 1.2, None),
    'silk_triple': (14, 'blunt', *GUST, .9, None),
    'backstep_gust': (16, 'blunt', *GUST, 1.0, None),
    'web_rain': (12, 'blunt', B('abd_1'), CAP_END, R_ABD, None),
    'spin': (22, 'blunt', B('leg3_hip_l'), B('leg3_tip_l'), R_LEG * 1.5, None),
    'charge': (27, 'blunt', *BODY, R_BODY * 1.2, None),
    'stomp': (24, 'blunt', B('leg1_foot_l'), B('leg1_foot_r'), .9, None),
}
for s, _ in SIDES:
    ATTACKS[f'leg_{s}'] = (20, 'cut', B(f'leg1_knee_{s}'), B(f'leg1_tip_{s}'), R_LEG * 1.6, None)
# 地面の判定: 名前 → [(区間の何番目, 威力, 数, 半径, 散らばり, 並べ方, 打ち出す所)]。見た目は灰白（糸と風）
LOOK = 'ash'
HAZARDS = {
    'gust': [(0, 16, 5, 1.5, 1.6, 'line', B('head', 0, 0, .8))],
    'silk_triple': [(i, 13, 3, 1.2, 1.5, 'line', B('head', 0, 0, .8)) for i in range(3)],
    'backstep_gust': [(0, 14, 4, 1.3, 1.5, 'line', B('head', 0, 0, .8))],
    'web_rain': [(None, 15, 6, 1.5, 7.5, 'around', None)],
}
HAZARD_TICK = {'web_rain': 150}
# 技の移動: 名前 → (距離 m, 向き °, 動き始める tick, 止まる tick)
MOVES = {
    'bite': (2.0, 0, 30, 46), 'pounce': (13.0, 0, 58, 86), 'charge': (18.0, 0, 50, 172), 'abd_slam': (1.0, 0, 86, 100),
    'backstep_gust': (7.0, 180, 14, 52), 'retreat': (7.5, 180, 16, 54), 'stomp': (1.0, 0, 70, 80),
}
SPINS = {'turn_l': (90, 6, 72), 'turn_r': (-90, 6, 72), 'pivot_l': (180, 6, 96), 'pivot_r': (-180, 6, 96), 'spin': (360, 58, 94)}
BRAKE = {'charge': (50, 172)}
ORDER = [*ATTACKS, 'turn_l', 'turn_r', 'pivot_l', 'pivot_r', 'roar', 'threat', 'retreat']
OPEN_PARTS = {'abd_slam': ['cap', 'head', 'body'], 'web_rain': ['head', 'body'], 'spin': ['head', 'body']}
ROAR = 'galdros_roar'
SOUND = {'bite': 'galdros_swing', 'leg_l': 'galdros_swing', 'leg_r': 'galdros_swing', 'spin': 'galdros_swing',
         'gust': 'water_jet', 'silk_triple': 'water_jet', 'backstep_gust': 'water_jet', 'web_rain': 'water_jet'}

acts, tracks, curves, follow, opening_report = [], [], [], {}, []


def follow_grid(f, D):
    ts = [min(i * 6, D - 1) for i in range(math.ceil((D - 1) / 6) + 1)]
    return {'shapes': [{'part': pid, 'i': i, 'd': [np.rint(np.r_[pos(a, f, t) - pos(a), pos(b, f, t) - pos(b)] * 100).astype(int).tolist() for t in ts]} for pid, i, (a, b, r) in anchors]}


def opening_of(name, f, D, last, hazards):
    start = math.ceil((last + 32) / 6) * 6
    end = math.floor((D - 12) / 6) * 6
    start = max(start, math.ceil(max([0] + [h['tick'] + h['warnTicks'] + h['activeTicks'] for h in hazards]) / 6) * 6)
    if end - start < 30: return None
    for pid in OPEN_PARTS.get(name, ['head', 'body']):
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
        heavy = name in ('charge', 'pounce', 'abd_slam', 'stomp')
        a['events'] = [{'tick': max(0, wins[0][0] - 16), 'type': 'sound', 'id': 'galdros_warn'}] + [{'tick': s, 'type': 'sound', 'id': 'ground_slam' if heavy else SOUND.get(name, 'galdros_swing')} for s, e in wins]
    if name in HAZARDS:
        a['hazards'] = []
        for wi, dmg, num, rad, spread, pattern, org in HAZARDS[name]:
            s = HAZARD_TICK[name] if wi is None else wins[wi][0]
            hz = dict(tick=s, count=num, spread=spread, radius=rad, warnTicks=44 if pattern == 'around' else 30, activeTicks=8, baseDamage=dmg,
                      reaction='knockdown' if dmg >= 24 else 'flinch', look=LOOK, pattern=pattern)
            if org: hz.update(origin=vec(pos(org, f, s) * [1, 0, 1] + [0, .5, 0]), peak=1.2)
            a['hazards'].append(hz)
            a['events'].append({'tick': s, 'type': 'sound', 'id': 'water_plunge'})
    if wins:
        op = opening_of(name, f, D, wins[-1][1], a.get('hazards', []))
        if op is None: raise ValueError(('後隙の反撃の区間が取れない', name))
        a['opening'] = op
        if not name.startswith('leg_') and name not in ('spin', 'stomp', 'web_rain'):
            a['turning'] = {'untilTick': max(10, wins[0][0] - 10), 'maxDegreesPerSecond': 80}
    if name == 'roar': a['events'] = [{'tick': 20, 'type': 'sound', 'id': ROAR}, {'tick': 30, 'type': 'sound', 'id': 'beast_cry'}]
    if name == 'threat': a['events'] = [{'tick': 24, 'type': 'sound', 'id': 'galdros_warn'}]
    if name == 'retreat': a['events'] = [{'tick': 16, 'type': 'sound', 'id': 'ground_slam'}]
    a['events'].sort(key=lambda e: e['tick'])
    acts.append(a)
    follow[a['actionId']] = follow_grid(f, D)

# (技, 近, 遠, 角度, 重み, 待ち tick, 側, 前の空き m, 角度の下限)
CHOICES = [
    ('bite', 0, 7.0, 35, 2.6, 200, None, 0, 0),
    ('leg_l', 0, 7.5, 110, 2.2, 220, 'left', 0, 20), ('leg_r', 0, 7.5, 110, 2.2, 220, 'right', 0, 20),
    ('spin', 0, 8.5, 180, 1.1, 640, None, 0, 0),
    ('stomp', 0, 6.5, 50, .9, 800, None, 0, 0),
    ('abd_slam', 2, 8.0, 40, 1.4, 600, None, 0, 0),
    ('pounce', 8, 18, 25, 1.8, 520, None, 12, 0),
    ('charge', 10, 28, 25, 1.4, 620, None, 16, 0),
    ('gust', 6, 20, 30, 2.4, 300, None, 0, 0),
    ('silk_triple', 9, 24, 35, 1.8, 560, None, 0, 0),
    ('web_rain', 4, 20, 70, 1.2, 900, None, 0, 0),
    ('backstep_gust', 0, 6.0, 40, .6, 1100, None, 0, 0),
    ('threat', 7, 16, 65, .5, 800, None, 0, 0),
    ('retreat', 0, 4.0, 60, .6, 480, None, 0, 0),
]
choices = []
for nm, lo, hi, ang, w, cd, side, clear, lo_ang in CHOICES:
    c = dict(actionId=BASE + nm, minDist=lo, maxDist=hi, maxAngleDeg=ang, weight=w, cooldownTicks=cd)
    if side: c['side'] = side
    if lo_ang: c['minAngleDeg'] = lo_ang
    if clear: c['clearAhead'] = clear
    choices.append(c)

bz, hz_ = bind[J['body']][2], bind[J['head']][2]
monster = dict(
    schemaVersion=1, id=sp['id'], name=f"{sp['title']} {sp['name']}", rigFamily='arachnid_aragnel', assetId=f'model.monster.{KEY}',
    hp=sp['hp'][1], bodyRadius=round(R_BODY * 2.4, 2), turnDegPerSec=85, moveSpeed=sp['speed'][1], captureAllowed=True,
    element=sp['element'], weak=sp['weak'], resist=sp['resist'],
    lootId=f'loot.{KEY}', lootByRank={'rank.3': f'loot.{KEY}.r3'},
    capture={'hpRatio': .22, 'tranqNeeded': 2, 'tranqDecayTicks': 900}, respawnTicks=None, breakStaggerTicks=84,
    collision=[{'z': round(float(hz_), 2), 'r': round(R_BODY * 1.2, 2)}, {'z': round(float(bz - .2 * S), 2), 'r': round(R_BODY * 1.6, 2)}],
    approach={'stopDist': 5.5, 'faceDeg': 50},
    turnSteps={'faceDeg': 50, 'backDeg': 130, 'left': BASE + 'turn_l', 'right': BASE + 'turn_r', 'backLeft': BASE + 'pivot_l', 'backRight': BASE + 'pivot_r'},
    discover={'range': 24, 'fovDeg': 160, 'closeRange': 8, 'actionId': BASE + 'roar'},
    rage={'threshold': 600, 'durationTicks': 1800, 'actionId': BASE + 'roar', 'speedScale': 1.15, 'damageScale': 1.15, 'cooldownScale': .8},
    parts=parts, ai={'aggroRange': 200, 'cooldownTicks': [30, 60], 'choices': choices})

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

# ---------------------------------------------------------------- 素材・剥ぎ取り・依頼（★4 = 中級と、★6 = 上級。D-221）
T = sp['title']
KEYS = ['shell', 'fang', 'leg', 'silk', 'cap', 'gland']
LABELS = {2: [f'{T}の甲殻', f'{T}の毒牙', f'{T}の節脚', f'{T}の風糸', f'{T}の風嚢膜', f'{T}の毒腺'],
          3: [f'{T}の重甲殻', f'{T}の猛毒牙', f'{T}の剛節脚', f'{T}の嵐糸', f'{T}の嵐嚢膜', f'{T}の猛毒腺']}
BREAKS = {'head': ['fang', 'shell'], 'cap': ['cap', 'silk']}
QUEST_NAMES = {2: '灰繭を紡ぐ影', 3: '嵐を紡ぐ大蜘蛛'}
SUMMARY = '灰繭窪地に、腹を立てた大きな蜘蛛が巣を張った。毒の牙と、腹の漏斗から吹く風と糸に備えよ。'
CLIENT = '窪地の繭採り'
mats, loot, quests = [], [], []
for rank in (2, 3):
    def mid(k): return f'mat.{KEY}.{k}.r{rank}'
    mats.extend({'id': mid(k), 'name': v, 'rarity': rank + 2 + (k == 'gland')} for k, v in zip(KEYS, LABELS[rank]))

    def pool(items, weights, count): return {'count': count, 'table': [{'itemId': mid(k), 'weight': w} for k, w in zip(items, weights)]}
    loot.append({'id': f'loot.{KEY}' + ('' if rank == 2 else f'.r{rank}'), 'carve': pool(KEYS, [32, 16, 18, 14, 10, 10], 3), 'capture': pool(KEYS, [24, 16, 16, 16, 12, 16], 4),
                 'breaks': {pid: pool(it, [70, 30], 1) for pid, it in BREAKS.items()}})
    q = dict(id=f'quest.{KEY}.r{rank}', name=QUEST_NAMES[rank], kind='hunt', summary=SUMMARY, mapId=f'map.{sp["field"]}.survey', fieldId=f'field.{sp["field"]}',
             targetMonsterId=sp['id'], rankId=f'rank.{rank}',
             requires=['quest.basin.003'] if rank == 2 else ['quest.basin.r2.001', f'quest.{KEY}.r2'],
             monsterSpawn={'x': 900, 'z': 16, 'yaw': math.pi}, timeLimitTicks={2: 126000, 3: 162000}[rank], fieldTimeLimitTicks={2: 126000, 3: 162000}[rank],
             maxFaints=3, returnTicks=3600,
             supplies=[{'itemId': i, 'count': c} for i, c in [('item.heal_tonic', 8), ('item.bind_trap', 1), ('item.calm_orb', 3), ('item.whetstone', 4)]],
             rewards={'money': sp['money'][rank - 1], 'items': [{'itemId': mid('shell'), 'count': 1}]}, monsterAttackScale=sp['attackScale'][rank - 1])
    quests.append(q)
write(f'items_{KEY}.json', {'schemaVersion': 1, 'items': [], 'materials': mats})
write(f'loot_{KEY}.json', {'schemaVersion': 1, 'tables': loot})
write(f'quests_{KEY}.json', {'schemaVersion': 1, 'quests': quests})

NOTES = P / 'data'
eco = dict(look='灰褐の甲殻に橙の筋が走る、10 本脚の大蜘蛛。毛に覆われた白と橙の腹を高く立て、腹の先は、ひだの縁取りのある漏斗になっている。',
           organ='腹の漏斗（風嚢）に空気をため、筋肉で押し出して風と糸を吹く。牙の付け根に毒腺がある。',
           moves=['毒の噛みつき', '前脚の薙ぎ払い・踏みつけ', '跳びかかり・突進', '腹の叩きつけ', '風の吹き付け・退きながらの風', '糸玉の三連射', '空からの糸の雨', '回転の薙ぎ払い'],
           gear='風属性の武器と、風に強く毒に備える防具。', armorLook='灰褐の甲殻を節ごとに重ね、背に白と橙の毛の外套。',
           ecology={'diet': '繭の木に集まる獣を、風で巻いた糸で絡めて捕らえる。', 'behavior': '腹を立てて風を読み、繭木の間に糸を張る。獲物が掛かると、糸を伝って一気に跳びかかる。',
                    'territory': '灰繭窪地の繭木の輪と、繭根の巣。', 'rhythm': '風の強い夕方に糸を張り直す。',
                    'nest': '繭根の巣の奥に、糸で包んだ寝床を作る。', 'relations': '窪地の小さな獣の天敵。繭採りの人も、風の強い日は近づかない。',
                    'juvenile': '幼体は腹が小さく、風に糸を乗せて遠くへ散る。', 'signs': '繭木に張られた灰白の糸と、地面に残る 10 本の細い脚の跡。'})
species = {'id': sp['id'], 'title': T, 'name': sp['name'], 'class': 'large', 'variant': 'base', 'rank': 'rank.2', 'frame': 'frame.crust_many',
           'size': round(float(S * 1.41), 1), 'habitat': sp['fieldName'], 'elements': [sp['element']],
           'statuses': ['poison'], 'weak': sp['weak'], 'resist': sp['resist'],
           'look': eco['look'], 'organ': eco['organ'], 'moves': eco['moves'], 'parts': ['頭', '風嚢'], 'materials': LABELS[2],
           'gear': eco['gear'], 'armorLook': eco['armorLook'], 'ecology': eco['ecology']}
write(f'bestiary_{KEY}.json', {'species': [species]}, NOTES)
write(f'{KEY}_opening_report.json', opening_report, NOTES)
print(KEY, 'baked', len(acts), 'actions', len(tracks), 'tracks', len(opening_report), 'openings', len(mats), 'materials', flush=True)
