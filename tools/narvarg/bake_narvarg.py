"""★4 の大型 = 氷鬚獣ナルヴァーグの戦闘データ・素材・依頼を、作ったモデル（GLB）の動きから作る（npm run narvarg:bake。Kari（Claude）。v0.113.0）。

  tools/out/narvarg/narvarg_game.glb（npm run narvarg:build の出力）
    → public/data/monsters/narvarg.json   部位・当たりの形・AI の表
      public/data/actions/narvarg.json    技（判定の区間・後隙の反撃の区間・向き直り・突進の制動・地面の判定）
      public/data/tracks/narvarg.json     攻撃の判定の軌道（60Hz。骨の位置から）
      public/data/curves_narvarg.json     技の移動
      public/data/follow/narvarg.json     攻撃を受ける部位の追従の表
      public/data/items_narvarg.json・loot_narvarg.json・quests_narvarg.json  素材 12（中級・上級）・剥ぎ取りと報酬の表・依頼 2（★4 の中級・★6 の上級）
      tools/narvarg/data/opening_report.json  後隙の反撃の区間で測った値
      tools/narvarg/data/bestiary_narvarg.json 登録簿の行（npm run bestiary:import へ渡す案）

作りは tools/wyvern/bake_wyvern.py と同じ（骨の位置を 60Hz で求め、部位の形と攻撃の判定を骨に付ける）。出力は手で編集しない。
値（体力・威力・部位の硬さ・技の間合い）は Kari の仮の値（Claude。v0.113.0）。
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
from spec import SP as sp  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('--model', type=Path)
ap.add_argument('--out', type=Path, default=ROOT / 'public/data')
args = ap.parse_args()
KEY = 'narvarg'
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
R_HEAD, R_NECK, R_BODY, R_TAIL = gi['head'] * S * 1.3, gi['neck'] * S * 1.05, gi['body'] * S * 1.0, gi['tail'][1] * S * 1.2
R_FLUKE = gi['fluke'] * S * .95
R_LEG = gi['leg'][1] * S * 1.1
FLUKE_END = between('fluke', 'tail_5', -.5)   # 尾びれの先（尾びれの骨から、尾の先と反対へ）

# ---------------------------------------------------------------- 部位
# (id, 名前, 肉質 [斬, 打, 弾], 属性の係数, 壊れるまで, 材質, 形 [(端 a, 端 b, 半径)])
PARTS = [
    ('head', '頭', [.72, .74, .64], .30, 300, 'hide', [(B('head'), B('snout'), R_HEAD)]),
    ('neck', '首の鬣', [.48, .46, .44], .22, None, 'hide', [(B('neck_1'), B('head'), R_NECK)]),
    ('fluke', '尾びれ', [.60, .42, .62], .28, 240, 'hide', [(B('tail_5'), FLUKE_END, R_FLUKE)]),
    ('tail', '尾', [.50, .40, .46], .22, None, 'hide', [(B('tail_1'), B('tail_3'), R_TAIL * 1.2), (B('tail_3'), B('tail_5'), R_TAIL)]),
    *[(f'arm_{s}', f'{nm}前脚', [.44, .48, .40], .20, None, 'hide', [
        (B(f'fore_shoulder_{s}'), B(f'fore_elbow_{s}'), R_LEG * 1.15), (B(f'fore_elbow_{s}'), B(f'fore_tip_{s}'), R_LEG)]) for s, nm in SIDES],
    ('hind', '後脚', [.42, .48, .38], .20, None, 'hide', [
        *[(B(f'hind_hip_{s}'), B(f'hind_knee_{s}'), R_LEG * 1.15) for s, _ in SIDES],
        *[(B(f'hind_knee_{s}'), B(f'hind_foot_{s}'), R_LEG) for s, _ in SIDES]]),
    ('body', '胴', [.36, .44, .36], .18, None, 'hide', [(B('pelvis'), B('chest'), R_BODY)]),
]
parts, anchors = [], []
for pid, name, z, ez, bd, mat, shapes in PARTS:
    topple = pid == 'hind'
    p = dict(id=pid, name=name, hitzone=dict(zip(['cut', 'blunt', 'shot'], z)), elementZone=ez, breakDurability=bd, material=mat,
             flinch=dict(threshold=250 if topple else 190, growth=70, ticks=196 if topple else 56, **({'topple': True} if topple else {})),
             shapes=[{'a': vec(pos(a)), 'b': vec(pos(b)), 'r': round(r, 3)} for a, b, r in shapes])
    if pid == 'head': p['head'] = True
    if bd: p['brokenHitzone'] = dict(zip(['cut', 'blunt', 'shot'], [round(min(.95, x + .12), 2) for x in z]))
    parts.append(p)
    anchors.extend((pid, i, v) for i, v in enumerate(shapes))

# ---------------------------------------------------------------- 技
BODY = (B('pelvis'), B('chest'))
SN = B('snout')
# 名前 → (威力, 種類, 端 a, 端 b, 半径, 状態異常)
ATTACKS = {
    'bite': (23, 'cut', B('head'), B('snout', 0, -.2, .5), R_HEAD * 1.15, None),
    'fluke_sweep': (23, 'blunt', B('tail_2'), FLUKE_END, R_TAIL * 1.25, None),
    'charge': (28, 'blunt', *BODY, R_BODY * 1.15, None),
    'breath': (15, 'blunt', SN, B('snout', 0, -.6, 2.0), .75, None),
    'breath_triple': (12, 'blunt', SN, B('snout', 0, -.6, 2.0), .95, None),
    'backstep_breath': (13, 'blunt', SN, B('snout', 0, -.6, 2.0), .65, None),
    'fluke_slam': (30, 'blunt', B('tail_4'), FLUKE_END, R_FLUKE * 1.2, None),
    'belly_slide': (29, 'blunt', *BODY, R_BODY * 1.25, None),
    'body_press': (26, 'blunt', B('fore_hand_l'), B('fore_hand_r'), R_LEG * 1.6, None),
}
for s, _ in SIDES:
    # 横への体当たり: 胸から、その側の肩の外へ 1.2m
    side = 1 if s == 'l' else -1
    ATTACKS[f'shoulder_{s}'] = (22, 'blunt', B('chest'), B(f'fore_shoulder_{s}', side * 1.2, 0, 0), R_BODY * .9, None)
LOOK = 'ice'
# 地面の判定: 名前 → [(区間の何番目, 威力, 数, 半径, 散らばり, 並べ方, 打ち出す所)]
HAZARDS = {
    'breath': [(0, 18, 4, 1.3, 1.6, 'line', SN)],
    'breath_triple': [(i, 14, 3, 1.2, 1.4, 'line', SN) for i in range(3)],
    'backstep_breath': [(0, 13, 3, 1.2, 1.4, 'line', SN)],
    'fluke_slam': [(0, 16, 6, 1.4, 6.5, 'around', None)],
}
# 技の移動: 名前 → (距離 m, 向き °, 動き始める tick, 止まる tick)
MOVES = {
    'bite': (1.8, 0, 32, 48), 'charge': (16.0, 0, 52, 176), 'belly_slide': (20.0, 0, 104, 196),
    'backstep_breath': (6.0, 180, 18, 56), 'retreat': (6.0, 180, 20, 56), 'body_press': (1.4, 0, 66, 80),
}
SPINS = {'turn_l': (90, 6, 72), 'turn_r': (-90, 6, 72), 'pivot_l': (180, 6, 96), 'pivot_r': (-180, 6, 96), 'fluke_sweep': (360, 56, 100)}
BRAKE = {'charge': (52, 176), 'belly_slide': (104, 196)}
ORDER = [*ATTACKS, 'turn_l', 'turn_r', 'pivot_l', 'pivot_r', 'roar', 'threat', 'retreat']
OPEN_PARTS = {'fluke_sweep': ['head', 'tail', 'body'], 'fluke_slam': ['fluke', 'tail', 'head', 'body'], 'belly_slide': ['head', 'body']}
ROAR = 'galdros_roar'
SOUND = {'bite': 'galdros_swing', 'shoulder_l': 'galdros_swing', 'shoulder_r': 'galdros_swing', 'fluke_sweep': 'galdros_swing',
         'breath': 'gust', 'breath_triple': 'gust', 'backstep_breath': 'gust'}
VFX = {'breath': 'frost_breath', 'breath_triple': 'frost_breath', 'backstep_breath': 'frost_breath', 'fluke_slam': 'ice_ring', 'body_press': 'ice_ring'}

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
        heavy = name in ('charge', 'belly_slide', 'fluke_slam', 'body_press')
        a['events'] = [{'tick': max(0, wins[0][0] - 16), 'type': 'sound', 'id': 'galdros_warn'}] + [{'tick': s, 'type': 'sound', 'id': 'ground_slam' if heavy else SOUND.get(name, 'galdros_swing')} for s, e in wins]
        if name in VFX: a['events'] += [{'tick': s, 'type': 'vfx', 'id': VFX[name]} for s, e in wins]
    if name in HAZARDS:
        a['hazards'] = []
        for wi, dmg, num, rad, spread, pattern, org in HAZARDS[name]:
            s = wins[wi][0]
            hz = dict(tick=s, count=num, spread=spread, radius=rad, warnTicks=44 if pattern == 'around' else 30, activeTicks=8, baseDamage=dmg,
                      reaction='knockdown' if dmg >= 24 else 'flinch', look=LOOK, pattern=pattern)
            if org: hz.update(origin=vec(pos(org, f, s) * [1, 0, 1] + [0, .5, 0]), peak=1.4)
            a['hazards'].append(hz)
            a['events'].append({'tick': s, 'type': 'sound', 'id': 'ice_crack'})
    if wins:
        op = opening_of(name, f, D, wins[-1][1], a.get('hazards', []))
        if op is None: raise ValueError(('後隙の反撃の区間が取れない', name))
        a['opening'] = op
        if not name.startswith('shoulder_') and name not in ('fluke_sweep', 'body_press', 'fluke_slam'):
            a['turning'] = {'untilTick': max(10, wins[0][0] - 10), 'maxDegreesPerSecond': 70}
    if name == 'roar': a['events'] = [{'tick': 20, 'type': 'sound', 'id': ROAR}, {'tick': 30, 'type': 'sound', 'id': 'beast_cry'}]
    if name == 'threat': a['events'] = [{'tick': 24, 'type': 'sound', 'id': 'galdros_warn'}]
    if name == 'retreat': a['events'] = [{'tick': 20, 'type': 'sound', 'id': 'ground_slam'}]
    a['events'].sort(key=lambda e: (e['tick'], e['type']))
    acts.append(a)
    follow[a['actionId']] = follow_grid(f, D)

# (技, 近, 遠, 角度, 重み, 待ち tick, 側, 前の空き m, 角度の下限)。重い体で、近くでは尾と体当たり、離れると息と腹滑り
CHOICES = [
    ('bite', 0, 7.5, 35, 2.4, 180, None, 0, 0),
    ('fluke_sweep', 0, 9.5, 180, 1.2, 720, None, 0, 0),
    ('shoulder_l', 0, 7.5, 115, 2.2, 220, 'left', 0, 25), ('shoulder_r', 0, 7.5, 115, 2.2, 220, 'right', 0, 25),
    ('charge', 9, 26, 25, 1.6, 520, None, 15, 0),
    ('breath', 8, 22, 30, 2.4, 300, None, 0, 0),
    ('breath_triple', 10, 24, 35, 1.6, 620, None, 0, 0),
    ('fluke_slam', 0, 10, 180, 1.2, 900, None, 0, 70),   # 横か後ろに居る時だけ（尾びれは後ろへ叩きつける）
    ('belly_slide', 12, 28, 25, 1.6, 720, None, 18, 0),
    ('body_press', 0, 7.0, 50, .9, 900, None, 0, 0),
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
    schemaVersion=1, id=sp['id'], name=f"{sp['title']} {sp['name']}", rigFamily='quad_narvarg', assetId='model.monster.narvarg',
    hp=sp['hp'][1], bodyRadius=round(R_BODY * 1.6, 2), turnDegPerSec=65, moveSpeed=sp['speed'][1], captureAllowed=True,
    element=sp['element'], weak=sp['weak'], resist=sp['resist'],
    lootId=f'loot.{KEY}', lootByRank={'rank.3': f'loot.{KEY}.r3'},
    capture={'hpRatio': .22, 'tranqNeeded': 2, 'tranqDecayTicks': 900}, respawnTicks=None, breakStaggerTicks=84,
    collision=[{'z': round(float(ch), 2), 'r': round(R_BODY * 1.15, 2)}, {'z': round(float(pe), 2), 'r': round(R_BODY * 1.2, 2)}],
    approach={'stopDist': 6.0, 'faceDeg': 50},
    turnSteps={'faceDeg': 50, 'backDeg': 130, 'left': BASE + 'turn_l', 'right': BASE + 'turn_r', 'backLeft': BASE + 'pivot_l', 'backRight': BASE + 'pivot_r'},
    discover={'range': 24, 'fovDeg': 150, 'closeRange': 8, 'actionId': BASE + 'roar'},
    rage={'threshold': 600, 'durationTicks': 1800, 'actionId': BASE + 'roar', 'speedScale': 1.12, 'damageScale': 1.15, 'cooldownScale': .8},
    parts=parts, ai={'aggroRange': 200, 'cooldownTicks': [34, 66], 'choices': choices})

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

# ---------------------------------------------------------------- 素材・剥ぎ取り・依頼（中級 = ★4 が初めての狩り、上級 = ★6）
T = sp['title']
KEYS = ['fur', 'claw', 'whisker', 'fluke', 'tail', 'gland']
LABELS = {2: [f'{T}の毛皮', f'{T}の爪', f'{T}の氷鬚', f'{T}の尾びれ', f'{T}の尾', f'{T}の凍結袋'],
          3: [f'{T}の厚毛皮', f'{T}の重爪', f'{T}の天氷鬚', f'{T}の厚尾びれ', f'{T}の極尾', f'{T}の極凍結袋']}
BREAKS = {'head': ['whisker', 'fur'], 'fluke': ['fluke', 'tail']}
QUEST_NAMES = {2: '鉛雲を渡る氷鬚', 3: '凍てる高地の主'}
SUMMARY = '鉛雲高地に氷鬚獣が現れた。尾びれの叩きつけと腹滑りに備え、頭と尾びれを狙え。'
mats, loot, quests = [], [], []
for rank in (2, 3):
    def mid(k): return f'mat.{KEY}.{k}.r{rank}'
    mats.extend({'id': mid(k), 'name': v, 'rarity': rank + 3 + (k == 'gland')} for k, v in zip(KEYS, LABELS[rank]))

    def pool(items, weights, count): return {'count': count, 'table': [{'itemId': mid(k), 'weight': w} for k, w in zip(items, weights)]}
    loot.append({'id': f'loot.{KEY}' + ('' if rank == 2 else f'.r{rank}'), 'carve': pool(KEYS, [34, 18, 14, 12, 12, 10], 3), 'capture': pool(KEYS, [26, 16, 16, 14, 10, 18], 4),
                 'breaks': {pid: pool(it, [70, 30], 1) for pid, it in BREAKS.items()}})
    q = dict(id=f'quest.{KEY}.r{rank}', name=QUEST_NAMES[rank], kind='hunt', summary=SUMMARY, mapId=f'map.{sp["field"]}.survey', fieldId=f'field.{sp["field"]}',
             targetMonsterId=sp['id'], rankId=f'rank.{rank}',
             # ★4（中級）: ガルドロスの段の道の初級の後（★3 の緊急 2 件は、掲示の星の関所が読み込みで足す）。★6（上級）: 段の道の中級と、自分の中級の後
             requires=['quest.basin.003'] if rank == 2 else ['quest.basin.r2.001', f'quest.{KEY}.r2'],
             monsterSpawn={'x': 900, 'z': 16, 'yaw': math.pi}, timeLimitTicks={2: 126000, 3: 162000}[rank], fieldTimeLimitTicks={2: 126000, 3: 162000}[rank],
             maxFaints=3, returnTicks=3600,
             supplies=[{'itemId': i, 'count': c} for i, c in [('item.heal_tonic', 8), ('item.bind_trap', 1), ('item.calm_orb', 3), ('item.whetstone', 4)]],
             rewards={'money': sp['money'][rank - 1], 'items': [{'itemId': mid('fur'), 'count': 2 if rank == 2 else 1}]}, monsterAttackScale=sp['attackScale'][rank - 1])
    quests.append(q)
write(f'items_{KEY}.json', {'schemaVersion': 1, 'items': [], 'materials': mats})
write(f'loot_{KEY}.json', {'schemaVersion': 1, 'tables': loot})
write(f'quests_{KEY}.json', {'schemaVersion': 1, 'quests': quests})

NOTES = P / 'data'
eco = dict(look='灰青に黄土の斑が入る、厚くたるんだ皮の重い四足の獣。口の周りに霜の付いた硬い鬚が垂れ、首の後ろに焦げ茶の鬣が立つ。尾は左へ曲がって高く巻き上がり、先に鯨のような淡い桃色の尾びれを持つ。',
           organ='胸の奥の凍結袋で冷気を溜め、鬚を通して白い息に変えて吐く。尾びれは厚い脂と軟骨で、雪の地面を叩くと氷が突き出る。',
           moves=['噛みつき', '尾びれの薙ぎ払い', '肩からの体当たり', '突進', '凍える息・三連の氷の息・跳び退きながらの息', '尾びれの叩きつけ', '腹滑り', 'のしかかり'],
           gear='氷属性の武器と、氷と水に強い防具。', armorLook='灰青の厚い革を重ね、肩に焦げ茶の鬣、腰に桃色の尾びれの垂れを付ける。',
           ecology={'diet': '高地の窪みに残る霜の下の苔と、凍った沼の魚を、腹で滑って探す。', 'behavior': '雲の下りる高地を群れずに渡り、寒い朝は尾びれで雪を叩いて縄張りを示す。',
                    'territory': '霜の残る窪みと、風を避けられる岩塔の陰。', 'rhythm': '雲が低い寒い日に動き、晴れると巣で眠る。',
                    'nest': '風避けの窪みに、尾びれで自分を覆うようにして眠る。', 'relations': 'ほかの大型とは高地を分け、近づく物を体当たりで追い払う。',
                    'juvenile': '幼体の鬚は短く、尾びれは丸い。', 'signs': '雪の上の長い腹滑りの跡と、叩かれて割れた氷の輪。'})
species = {'id': sp['id'], 'title': T, 'name': sp['name'], 'class': 'large', 'variant': 'base', 'rank': 'rank.2', 'frame': 'frame.quad_heavy',
           'size': round(float(S * 1.555), 1), 'habitat': sp['fieldName'], 'elements': [sp['element']],
           'statuses': [], 'weak': sp['weak'], 'resist': sp['resist'],
           'look': eco['look'], 'organ': eco['organ'], 'moves': eco['moves'], 'parts': ['頭', '首の鬣', '尾', '尾びれ'], 'materials': LABELS[2],
           'gear': eco['gear'], 'armorLook': eco['armorLook'], 'ecology': eco['ecology']}
write(f'bestiary_{KEY}.json', {'species': [species]}, NOTES)
write('opening_report.json', opening_report, NOTES)
print(KEY, 'baked', len(acts), 'actions', len(tracks), 'tracks', len(opening_report), 'openings', len(mats), 'materials', flush=True)
