"""雷腕獣ボルガムの戦闘データを、作ったモデル（GLB）の動きから作る（npm run borgam:bake）。

  tools/out/borgam/borgam_game.glb（npm run borgam:build の出力）
    → public/data/monsters/borgam.json   部位・当たりの形・AI の表
      public/data/actions/borgam.json    技（判定の区間・後隙の反撃の区間・向き直り・突進の制動）
      public/data/tracks/borgam.json     攻撃の判定の軌道（60Hz。骨の位置から）
      public/data/curves_borgam.json     技の移動
      public/data/follow/borgam.json     攻撃を受ける部位の追従の表（技・転倒・怯み・気絶・眠り）
      tools/borgam/data/opening_report.json  後隙の反撃の区間で測った値

戦闘は、この表だけを読む（描画の骨を、戦闘の正本にしない）。出力は手で編集しない。
作り方は tools/venolka/bake_combat.py（ChatGPT。#56）と同じ: 骨の位置を 60Hz で求めて、部位の形と攻撃の判定を骨に付ける。
値（体力・威力・部位の硬さ・技の間合い）は、Kari の仮の値（Claude。v0.86.0）。
"""
import argparse
import json
import math
import struct
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation, Slerp

P = Path(__file__).parent
ROOT = P.parent.parent
ap = argparse.ArgumentParser()
ap.add_argument('--model', type=Path, default=ROOT / 'tools/out/borgam/borgam_game.glb')
ap.add_argument('--out', type=Path, default=ROOT / 'public/data')
ap.add_argument('--sheet', type=Path, help='動きの確認用の棒の絵（PNG）を書く所')
args = ap.parse_args()

# ---------------------------------------------------------------- GLB を読む
raw = args.model.read_bytes()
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
# 体の大きさ（骨と皮の親の拡大。V2 の Borgam_size）。骨の位置に掛ける
SIZE = np.array(next((x['scale'] for x in g['nodes'] if x.get('name') == 'Borgam_size'), [1, 1, 1]), float)
an = {x['name'][3:]: x for x in g['animations']}


def acc(i):
    a = g['accessors'][i]
    v = g['bufferViews'][a['bufferView']]
    c = {'SCALAR': 1, 'VEC3': 3, 'VEC4': 4}[a['type']]
    return np.frombuffer(buf, dtype='<f4', offset=v.get('byteOffset', 0) + a.get('byteOffset', 0), count=a['count'] * c).reshape(-1, c).astype(float)


@lru_cache(None)
def frames(name):
    """動き name の、tick ごとの骨の位置と向き（体の大きさを掛ける前）"""
    a = an[name]
    D = a['extras']['durationTicks']
    t = np.arange(D + 1) / 60
    tr = np.tile(rest, (D + 1, 1, 1))
    q = np.zeros((D + 1, K, 4))
    q[:, :, 3] = 1
    for c in a['channels']:
        s = a['samplers'][c['sampler']]
        x = acc(s['input']).ravel()
        y = acc(s['output'])
        u = np.clip(t, x[0], x[-1])
        i = c['target']['node']
        if c['target']['path'] == 'rotation': q[:, i] = Slerp(x, Rotation.from_quat(y))(u).as_quat()
        else: tr[:, i] = np.stack([np.interp(u, x, y[:, j]) for j in range(3)], 1)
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
    """骨に付けた点（骨の座標でのずれ。体の大きさを掛ける前の m）"""
    return (name, [x, y, z])


def pos(a, f=None, t=0):
    i = J[a[0]]
    v = np.array(a[1], float)
    return (bind[i] + v if f is None else f[0][t, i] + f[1][t, i] @ v) * SIZE


def vec(x):
    return np.round(x, 5).tolist()


SIDES = [('l', '左'), ('r', '右')]
BASE = 'monster.borgam.'

# ---------------------------------------------------------------- 部位（当たりの形を骨に付ける）
# (id, 名前, 肉質 [斬, 打, 弾], 属性の係数, 壊れるまで, 材質, 形 [(端 a, 端 b, 半径)])
PARTS = [
    ('head', '頭', [.62, .74, .55], .26, 240, 'hide', [(B('head', 0, .02, -.10), B('nose', 0, -.14, -.12), .56)]),
    *[(f'arm_{s}', f'{n}腕', [.36, .42, .32], .12, 230, 'shell', [
        (B(f'fore_upper_{s}'), B(f'fore_elbow_{s}'), .50),
        (B(f'fore_elbow_{s}'), B(f'fore_wrist_{s}'), .50),
        (B(f'fore_wrist_{s}'), B(f'fore_palm_{s}', 0, .05, .22), .46)]) for s, n in SIDES],
    ('back', '背', [.36, .40, .50], .30, 250, 'shell', [
        (B('chest', 0, .34, .10), B('spine_01', 0, .46, -.10), .50),
        (B('spine_01', 0, .44, -.35), B('pelvis', 0, .46, .15), .42)]),
    ('hind', '後脚', [.52, .52, .42], .22, None, 'hide', [
        *[(B(f'hind_hip_{s}'), B(f'hind_knee_{s}'), .46) for s, _ in SIDES],
        *[(B(f'hind_knee_{s}'), B(f'hind_hock_{s}'), .32) for s, _ in SIDES]]),
    ('tail', '尾', [.56, .48, .50], .22, None, 'hide', [(B('tail_01'), B('tail_03', 0, -.04, -.18), .30)]),
    ('body', '胴', [.44, .46, .40], .20, None, 'hide', [
        (B('pelvis', 0, .02, .25), B('chest', 0, -.22, -.25), .90),
        (B('chest', 0, -.05, .15), B('neck', 0, -.10, 0), .66)]),
]
parts = []
anchors = []
for pid, name, z, ez, bd, mat, shapes in PARTS:
    topple = pid == 'hind'
    p = dict(id=pid, name=name, hitzone=dict(zip(['cut', 'blunt', 'shot'], z)), elementZone=ez, breakDurability=bd, material=mat,
             flinch=dict(threshold=210 if pid.startswith('arm_') or topple else 165, growth=70, ticks=196 if topple else 56, **({'topple': True} if topple else {})),
             shapes=[{'a': vec(pos(a)), 'b': vec(pos(b)), 'r': r} for a, b, r in shapes])
    if pid == 'head': p['head'] = True
    # 腕の結晶を壊すと、腕がやわらかくなる（+0.20）。牙・背の結晶は +0.08・+0.12
    if bd: p['brokenHitzone'] = dict(zip(['cut', 'blunt', 'shot'], [round(min(.95, x + (.20 if pid.startswith('arm_') else .12 if pid == 'back' else .08)), 2) for x in z]))
    parts.append(p)
    anchors.extend((pid, i, v) for i, v in enumerate(shapes))

# ---------------------------------------------------------------- 技
# 攻撃の判定: 名前 → (威力, 種類, 端 a, 端 b, 半径)
FISTS = (B('fore_palm_l', 0, .05, .20), B('fore_palm_r', 0, .05, .20))
ATTACKS = {
    'slam': (26, 'blunt', *FISTS, .72),
    'double_slam': (23, 'blunt', *FISTS, .72),
    'thunder_slam': (27, 'blunt', *FISTS, .76),
    'thunder_burst': (20, 'blunt', *FISTS, .72),
    'jump': (29, 'blunt', *FISTS, .90),
    'charge': (26, 'blunt', B('chest', 0, -.2, 0), B('head', 0, -.1, .3), 1.05),
    'tackle': (23, 'blunt', B('chest', 0, -.2, 0), B('head', 0, -.1, .3), 1.00),
    'bite': (19, 'cut', B('head', 0, -.1, 0), B('nose', 0, -.2, .05), .55),
}
for s, _ in SIDES:
    arm = (B(f'fore_elbow_{s}'), B(f'fore_palm_{s}', 0, .05, .32))
    fist = (B(f'fore_wrist_{s}', 0, .15, 0), B(f'fore_palm_{s}', 0, .05, .36))
    ATTACKS[f'hook_{s}'] = (20, 'blunt', *arm, .56)
    ATTACKS[f'backhand_{s}'] = (21, 'blunt', *arm, .58)
    ATTACKS[f'pound_{s}'] = (23, 'blunt', *fist, .64)
    ATTACKS[f'shock_{s}'] = (17, 'blunt', *fist, .62)
# 雷（地面の判定）: 名前 → (威力, 数, 半径, 散らばり, 並べ方, 打ち出す所)。帯電（src/game/monster.ts の borgam）を使う
# 予告は長め（周り 42 tick・一列 34 tick）: 1 つ目は狩人の居る所へ落ちるので、歩いて外へ出られる長さにする（v0.86.0 の通しの検査で、30 / 24 tick では近接がほぼ避けられなかった）
HAZARDS = {
    'thunder_burst': (20, 5, 1.35, 5.2, 'around', None),
    'thunder_slam': (22, 5, 1.3, 1.5, 'line', FISTS),
    'shock_l': (16, 4, 1.1, 1.1, 'line', (B('fore_palm_l', 0, .05, .30),) * 2),
    'shock_r': (16, 4, 1.1, 1.1, 'line', (B('fore_palm_r', 0, .05, .30),) * 2),
}
# 技の移動: 名前 → (距離 m, 向き °, 動き始める tick, 止まる tick)。走る動きは、その場で脚が回る（位置は、ここの曲線で動かす）
MOVES = {
    'charge': (12.5, 0, 38, 112), 'tackle': (5.2, 0, 34, 90), 'jump': (7.0, 0, 36, 100), 'bite': (.7, 0, 24, 40),
    'slam': (.6, 0, 50, 70), 'thunder_slam': (.6, 0, 58, 80), 'double_slam': (1.0, 0, 40, 120),
    'hook_l': (.6, 0, 26, 46), 'hook_r': (.6, 0, 26, 46), 'pound_l': (.5, 0, 30, 48), 'pound_r': (.5, 0, 30, 48),
    'retreat': (4.6, 180, 12, 58),
}
# 向きを変える動き: 名前 → (回る °（左が +）, 始め, 終わり)。向き直り 4 つと、振り向きざまの裏拳
SPINS = {'turn_l': (90, 6, 72), 'turn_r': (-90, 6, 72), 'pivot_l': (180, 6, 96), 'pivot_r': (-180, 6, 96), 'backhand_l': (105, 30, 62), 'backhand_r': (-105, 30, 62)}
# 技の名前 → 動き（GLB の clip。bg_ を付ける）。書いていなければ同じ名前
CLIP = {'threat': 'rear_up', 'recharge': 'thunder_charge'}
SIDE_MOVES = ('hook_', 'backhand_', 'pound_', 'shock_')
ORDER = [*ATTACKS, 'turn_l', 'turn_r', 'pivot_l', 'pivot_r', 'roar', 'threat', 'retreat', 'recharge']

acts, tracks, curves, follow, opening_report = [], [], [], {}, []


def follow_grid(f, D):
    ts = [min(i * 6, D - 1) for i in range(math.ceil((D - 1) / 6) + 1)]
    return {'shapes': [{'part': pid, 'i': i, 'd': [np.rint(np.r_[pos(a, f, t) - pos(a), pos(b, f, t) - pos(b)] * 100).astype(int).tolist() for t in ts]} for pid, i, (a, b, r) in anchors]}


def opening_of(name, f, D, last, hazards):
    """後隙の中で、狙える部位が低い所でほとんど動かない区間（docs/spec.md の 32.39）。無ければ None"""
    # 動きの後隙（しゃがんで頭を下げる）は、最後の判定の 28 tick 後から、終わりの 12 tick 前まで（build_borgam.py の recovery）
    start = math.ceil((last + 28) / 6) * 6
    end = math.floor((D - 12) / 6) * 6
    start = max(start, math.ceil(max([0] + [h['tick'] + h['warnTicks'] + h['activeTicks'] for h in hazards]) / 6) * 6)
    if end - start < 30: return None
    for pid in ['head', 'arm_l', 'arm_r', 'hind', 'body']:
        shapes = next(x[-1] for x in PARTS if x[0] == pid)
        p = np.array([[np.r_[pos(a, f, t), pos(b, f, t)] for a, b, r in shapes] for t in range(start, end + 1)])
        low = max(min(min(p[t, i, 1], p[t, i, 4]) - shapes[i][2] for i in range(len(shapes))) for t in range(len(p)))
        step = float(np.linalg.norm(np.diff(p, axis=0).reshape(-1, 3), axis=1).max())
        if low <= 1.6 and step <= .016:
            opening_report.append([name, pid, start, end, round(float(low), 3), round(step, 5)])
            return {'partId': pid, 'from': start, 'to': end}
    return None


for name in ORDER:
    clip = CLIP.get(name, name)
    ex = an[clip]['extras']
    D = ex['durationTicks']
    wins = ex['hitWindows'] if name in ATTACKS else []
    f = frames(clip)
    ph = [{'id': 'startup', 'from': 0, 'to': wins[0][0]}, {'id': 'active', 'from': wins[0][0], 'to': wins[-1][1]}, {'id': 'recovery', 'from': wins[-1][1], 'to': D}] if wins else [{'id': 'startup', 'from': 0, 'to': D}]
    a = dict(schemaVersion=1, actionId=BASE + name, clip='bg_' + clip, tickRate=60, durationTicks=D, phases=ph, rootMotion={'mode': 'none'}, hitWindows=[], cancelWindows=[], events=[], onFinish='keep')
    if name in MOVES:
        dist, angle, m0, m1 = MOVES[name]
        a['rootMotion'] = {'mode': 'controller', 'curveId': 'bg_move_' + name, **({'dirDeg': angle} if angle else {})}
        curves.append({'id': 'bg_move_' + name, 'keys': [[0, 0], [m0, 0], [m1, dist], [D, dist]]})
    # 長く走る突進（11m 以上）には、突進の制動（走る区間の中。D-163）
    if name == 'charge': a['brake'] = {'from': wins[0][0], 'to': wins[-1][1]}
    if name in SPINS:
        deg, s0, s1 = SPINS[name]
        a['spin'] = {'from': s0, 'to': s1, 'degrees': deg}
    if name in ATTACKS:
        dmg, kind, aa, bb, rad = ATTACKS[name]
        L = float(np.linalg.norm(pos(bb) - pos(aa)))
        tid = 'bg_track_' + name
        keys = []
        for t in range(D + 1):
            p = pos(aa, f, t)
            v = pos(bb, f, t) - p
            keys.append({'t': t, 'grip': vec(p), 'dir': vec(v / max(1e-9, np.linalg.norm(v)))})
        tracks.append({'id': tid, 'radius': rad, 'from': 0, 'to': round(L, 5), 'keys': keys})
        for k, (s, e) in enumerate(wins):
            a['hitWindows'].append(dict(id='strike' + str(k + 1), **{'from': s, 'to': e}, shapeTrack=tid, damageType=kind, damageCoefficient=1, maxHitsPerTarget=1, hitstopTicks=0,
                                        baseDamage=dmg, guardable=True, guardCost=dmg + 8, reaction='knockdown' if dmg >= 23 else 'flinch'))
        ground = name in ('slam', 'double_slam', 'thunder_slam', 'thunder_burst', 'jump') or name.startswith(('pound_', 'shock_'))
        a['events'] = [{'tick': max(0, wins[0][0] - 14), 'type': 'sound', 'id': 'galdros_warn'}] + [{'tick': s, 'type': 'sound', 'id': 'ground_slam' if ground else 'galdros_swing'} for s, e in wins]
        if name == 'charge': a['events'].append({'tick': 30, 'type': 'sound', 'id': 'galdros_charge'})
    if name in HAZARDS:
        dmg, num, rad, spread, pattern, org = HAZARDS[name]
        s = wins[-1][0]
        hz = dict(tick=s, count=num, spread=spread, radius=rad, warnTicks=42 if pattern == 'around' else 34, activeTicks=8, baseDamage=dmg, reaction='knockdown' if dmg >= 23 else 'flinch', look='spark', pattern=pattern)
        if org: hz.update(origin=vec((pos(org[0], f, s) + pos(org[1], f, s)) / 2 * [1, 0, 1] + [0, .3, 0]), peak=.4)
        a['hazards'] = [hz]
        a['events'].append({'tick': s, 'type': 'sound', 'id': 'zap'})
    if wins:
        op = opening_of(name, f, D, wins[-1][1], a.get('hazards', []))
        if op is None: raise ValueError(('後隙の反撃の区間が取れない', name))
        a['opening'] = op
        # 正面へ出す技は、構えの間、狩人の方へ向く（横・後ろへ出す技と、回る技は向かない）
        if not name.startswith(('hook_', 'backhand_')): a['turning'] = {'untilTick': wins[0][0] - 8, 'maxDegreesPerSecond': 70}
    if name == 'roar': a['events'] = [{'tick': 16, 'type': 'sound', 'id': 'galdros_roar'}, {'tick': 22, 'type': 'sound', 'id': 'beast_cry'}]
    if name == 'threat': a['events'] = [{'tick': 24, 'type': 'sound', 'id': 'galdros_warn'}]
    if name == 'recharge': a['events'] = [{'tick': 30, 'type': 'sound', 'id': 'galdros_rumble'}, {'tick': 120, 'type': 'sound', 'id': 'zap'}]
    a['events'].sort(key=lambda e: e['tick'])
    acts.append(a)
    follow[a['actionId']] = follow_grid(f, D)

# ---------------------------------------------------------------- AI の表（間合い・角度・重み・待ち）
# (技, 近, 遠, 角度, 重み, 待ち tick, 側, 前の空き m, 角度の下限)
CHOICES = [
    ('hook_l', 0, 5.8, 100, 3.0, 150, 'left', 0, 10), ('hook_r', 0, 5.8, 100, 3.0, 150, 'right', 0, 10),
    ('pound_l', 2.6, 6.4, 55, 2.4, 200, 'left', 0, 0), ('pound_r', 2.6, 6.4, 55, 2.4, 200, 'right', 0, 0),
    ('backhand_l', 0, 6.2, 180, 2.4, 220, 'left', 0, 75), ('backhand_r', 0, 6.2, 180, 2.4, 220, 'right', 0, 75),
    ('bite', 0, 5.2, 28, 2.2, 160, None, 0, 0),
    ('slam', 3.0, 7.0, 35, 3.0, 240, None, 0, 0),
    ('double_slam', 3.0, 7.6, 40, 1.6, 420, None, 0, 0),
    ('tackle', 4.6, 9.5, 30, 2.0, 300, None, 5, 0),
    ('charge', 8.5, 19, 25, 2.0, 480, None, 11, 0),
    ('jump', 7.0, 13.5, 30, 1.8, 420, None, 6, 0),
    ('thunder_burst', 0, 9.5, 180, 1.4, 600, None, 0, 0),
    ('thunder_slam', 4.5, 12.5, 40, 1.6, 520, None, 0, 0),
    ('shock_l', 5.5, 14.5, 50, 1.5, 380, 'left', 0, 0), ('shock_r', 5.5, 14.5, 50, 1.5, 380, 'right', 0, 0),
    ('threat', 6.5, 15, 65, .5, 800, None, 0, 0),
    ('retreat', 0, 3.4, 60, .7, 480, None, 0, 0),
]
choices = []
for nm, lo, hi, ang, w, cd, side, clear, lo_ang in CHOICES:
    c = dict(actionId=BASE + nm, minDist=lo, maxDist=hi, maxAngleDeg=ang, weight=w, cooldownTicks=cd)
    if side: c.update(side=side, minAngleDeg=lo_ang)
    if clear: c['clearAhead'] = clear
    choices.append(c)

monster = dict(
    schemaVersion=1, id='monster.borgam', name='雷腕獣 ボルガム', rigFamily='quad_arm', assetId='model.monster.borgam',
    hp=2100, bodyRadius=1.7, turnDegPerSec=80, moveSpeed=2.9, captureAllowed=True,
    element='thunder', weak=['ice', 'water'], resist=['thunder'],
    lootId='loot.borgam', lootByRank={'rank.2': 'loot.borgam.r2', 'rank.3': 'loot.borgam.r3'},
    capture={'hpRatio': .24, 'tranqNeeded': 2, 'tranqDecayTicks': 900}, respawnTicks=None, breakStaggerTicks=84,
    collision=[{'z': 2.3, 'r': 1.75}, {'z': .4, 'r': 1.45}, {'z': -1.7, 'r': 1.2}],
    approach={'stopDist': 4.8, 'faceDeg': 50},
    turnSteps={'faceDeg': 50, 'backDeg': 130, 'left': BASE + 'turn_l', 'right': BASE + 'turn_r', 'backLeft': BASE + 'pivot_l', 'backRight': BASE + 'pivot_r'},
    discover={'range': 20, 'fovDeg': 140, 'closeRange': 7, 'actionId': BASE + 'roar'},
    rage={'threshold': 520, 'durationTicks': 1800, 'actionId': BASE + 'roar', 'speedScale': 1.12, 'damageScale': 1.14, 'cooldownScale': .8},
    parts=parts, ai={'aggroRange': 200, 'cooldownTicks': [34, 64], 'choices': choices}, borgamRank=1)

states = {k: {'ticks': D, **follow_grid(frames(cl), D)} for k, cl, D in [('topple', 'topple', 196), ('flinch', 'flinch_body', 56), ('stun', 'stun', 144)]}
out = args.out
for rel, v in [
    ('monsters/borgam.json', monster),
    ('actions/borgam.json', {'schemaVersion': 1, 'actions': acts}),
    ('tracks/borgam.json', {'schemaVersion': 1, 'tracks': tracks}),
    ('curves_borgam.json', {'schemaVersion': 1, 'curves': curves}),
    ('follow/borgam.json', {'schemaVersion': 1, 'monsterId': monster['id'], 'step': 6, 'actions': follow, 'states': states, 'poses': {'sleep': follow_grid(frames('sleep'), 1)}}),
]:
    (out / rel).parent.mkdir(parents=True, exist_ok=True)
    (out / rel).write_text(json.dumps(v, ensure_ascii=False, separators=(',', ':')) + '\n')
(P / 'data').mkdir(exist_ok=True)
(P / 'data/opening_report.json').write_text(json.dumps(opening_report, ensure_ascii=False, separators=(',', ':')) + '\n')
print('baked', len(acts), 'actions', len(tracks), 'tracks', len(opening_report), 'openings', 'size', SIZE.tolist(), flush=True)

# ---------------------------------------------------------------- 確認用の棒の絵（横・上から）
if args.sheet:
    from PIL import Image, ImageDraw
    names = [n for n in ORDER] + ['limp', 'topple', 'stun', 'sleep', 'death']
    cols, W, H = 6, 300, 230
    img = Image.new('RGB', (cols * W, len(names) * H), (24, 26, 30))
    d = ImageDraw.Draw(img)
    links = [(i, par[i]) for i in range(K) if i in par]
    for r, name in enumerate(names):
        clip = CLIP.get(name, name)
        D = an[clip]['extras']['durationTicks']
        wins = an[clip]['extras']['hitWindows']
        f = frames(clip)
        ticks = sorted({0, *(w for win in wins for w in win), *(round(D * k / 5) for k in range(1, 6))})[:cols] if wins else [round(D * k / (cols - 1)) for k in range(cols)]
        for c, t in enumerate(ticks):
            ox, oy = c * W, r * H
            w = f[0][t] * SIZE
            for view, (cx, cy, ax, ay, sx, sy) in enumerate([(ox + 150, oy + 130, 2, 1, 26, -26), (ox + 150, oy + 185, 2, 0, 9, 9)]):
                if view == 0: d.line([ox + 5, cy, ox + W - 5, cy], fill=(70, 70, 70))
                for i, j in links:
                    col = (255, 190, 80) if 'fore' in N[i]['name'] else (120, 200, 255) if 'hind' in N[i]['name'] else (220, 220, 220)
                    d.line([cx + w[i, ax] * sx, cy + w[i, ay] * sy, cx + w[j, ax] * sx, cy + w[j, ay] * sy], fill=col, width=2 if view == 0 else 1)
                if name in ATTACKS and any(s <= t <= e for s, e in wins):
                    tr = tracks[[x['id'] for x in tracks].index('bg_track_' + name)]
                    k = tr['keys'][t]
                    p0 = np.array(k['grip']); p1 = p0 + np.array(k['dir']) * tr['to']
                    d.line([cx + p0[ax] * sx, cy + p0[ay] * sy, cx + p1[ax] * sx, cy + p1[ay] * sy], fill=(255, 60, 60), width=4)
            d.text((ox + 6, oy + 4), f'{name} t{t}/{D}', fill=(255, 255, 255))
    img.save(args.sheet)
    print('sheet', args.sheet, img.size)
