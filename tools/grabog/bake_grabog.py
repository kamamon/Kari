"""沼呑蛙グラボッグの戦闘データ・素材・依頼を、作ったモデル（GLB）の動きから作る（npm run grabog:bake。Kari（Claude）。v0.109.0）。

  tools/out/grabog/grabog_game.glb（npm run grabog:build の出力）
    → public/data/monsters/grabog.json   部位・当たりの形・AI の表
      public/data/actions/grabog.json    技（判定の区間・後隙の反撃の区間・向き直り・突進の制動・地面の判定）
      public/data/tracks/grabog.json     攻撃の判定の軌道（60Hz。骨の位置から）
      public/data/curves_grabog.json     技の移動
      public/data/follow/grabog.json     攻撃を受ける部位の追従の表（技・転倒・怯み・気絶・眠り）
      public/data/items_grabog.json・loot_grabog.json・quests_grabog.json  素材 18・剥ぎ取りと報酬の表・依頼 3
      tools/grabog/data/opening_report.json  後隙の反撃の区間で測った値
      tools/grabog/data/bestiary_grabog.json 登録簿の行（npm run bestiary:import へ渡す案）

戦闘は、この表だけを読む（描画の骨を、戦闘の正本にしない）。出力は手で編集しない。
作り方は tools/borgam/bake_combat.py と同じ: 骨の位置を 60Hz で求めて、部位の形と攻撃の判定を骨に付ける。
値（体力・威力・部位の硬さ・技の間合い）は、Kari の仮の値（Claude。v0.109.0）。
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
ap.add_argument('--model', type=Path, default=ROOT / 'tools/out/grabog/grabog_game.glb')
ap.add_argument('--out', type=Path, default=ROOT / 'public/data')
args = ap.parse_args()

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
an = {x['name'][3:]: x for x in g['animations']}


def acc(i):
    a = g['accessors'][i]
    v = g['bufferViews'][a['bufferView']]
    c = {'SCALAR': 1, 'VEC3': 3, 'VEC4': 4}[a['type']]
    return np.frombuffer(buf, dtype='<f4', offset=v.get('byteOffset', 0) + a.get('byteOffset', 0), count=a['count'] * c).reshape(-1, c).astype(float)


@lru_cache(None)
def frames(name):
    """動き name の、tick ごとの骨の位置と向き（向きは拡大を含む 3×3）"""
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
        path = c['target']['path']
        if path == 'rotation': q[:, i] = Slerp(x, Rotation.from_quat(y))(u).as_quat()
        elif path == 'translation': tr[:, i] = np.stack([np.interp(u, x, y[:, j]) for j in range(3)], 1)
        else: sc[:, i] = np.stack([np.interp(u, x, y[:, j]) for j in range(3)], 1)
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


SIDES = [('l', '左'), ('r', '右')]
BASE = 'monster.grabog.'

# ---------------------------------------------------------------- 部位
# (id, 名前, 肉質 [斬, 打, 弾], 属性の係数, 壊れるまで, 材質, 形 [(端 a, 端 b, 半径)])
PARTS = [
    ('head', '頭', [.66, .70, .58], .26, 260, 'hide', [(B('head', 0, .15, .05), B('snout', 0, -.15, -.25), .95)]),
    ('throat', '鳴き袋', [.72, .62, .66], .30, 230, 'hide', [(B('throat', 0, 0, -.25), B('throat', 0, -.1, .4), 1.0)]),
    ('back', '背の角', [.34, .44, .40], .20, 320, 'shell', [(B('chest', 0, 1.05, -.2), B('pelvis', 0, 1.0, .3), .85)]),
    *[(f'arm_{s}', f'{nm}前脚', [.50, .50, .44], .22, None, 'hide', [
        (B(f'fore_shoulder_{s}'), B(f'fore_elbow_{s}'), .5), (B(f'fore_elbow_{s}'), B(f'fore_wrist_{s}'), .45),
        (B(f'fore_wrist_{s}'), B(f'fore_tip_{s}'), .4)]) for s, nm in SIDES],
    ('hind', '後脚', [.46, .52, .42], .22, None, 'hide', [
        *[(B(f'hind_hip_{s}'), B(f'hind_knee_{s}'), .75) for s, _ in SIDES],
        *[(B(f'hind_knee_{s}'), B(f'hind_ankle_{s}'), .55) for s, _ in SIDES]]),
    ('body', '胴', [.42, .48, .40], .20, None, 'hide', [
        (B('pelvis', 0, .05, -.2), B('chest', 0, .05, .2), 1.55),
        (B('body', -1.05, .1, 0), B('body', 1.05, .1, 0), 1.35)]),
]
parts, anchors = [], []
for pid, name, z, ez, bd, mat, shapes in PARTS:
    topple = pid == 'hind'
    p = dict(id=pid, name=name, hitzone=dict(zip(['cut', 'blunt', 'shot'], z)), elementZone=ez, breakDurability=bd, material=mat,
             flinch=dict(threshold=220 if topple else 170, growth=70, ticks=196 if topple else 56, **({'topple': True} if topple else {})),
             shapes=[{'a': vec(pos(a)), 'b': vec(pos(b)), 'r': r} for a, b, r in shapes])
    if pid == 'head': p['head'] = True
    # 鳴き袋を壊すと、やわらかくなる（+0.15）。頭・背の角は +0.10
    if bd: p['brokenHitzone'] = dict(zip(['cut', 'blunt', 'shot'], [round(min(.95, x + (.15 if pid == 'throat' else .10)), 2) for x in z]))
    parts.append(p)
    anchors.extend((pid, i, v) for i, v in enumerate(shapes))

# ---------------------------------------------------------------- 技
BODY = (B('pelvis', 0, -.1, -.1), B('chest', 0, -.1, .35))
TONGUE = (B('tongue_1'), B('tongue_4', 0, 0, .2))
# 名前 → (威力, 種類, 端 a, 端 b, 半径, 状態異常)
ATTACKS = {
    'bite': (22, 'cut', B('head', 0, -.25, .3), B('lip', 0, .05, .3), 1.15, None),
    'tongue': (16, 'blunt', *TONGUE, .55, {'kind': 'para', 'power': 40}),
    'tongue_l': (18, 'blunt', *TONGUE, .6, {'kind': 'para', 'power': 30}),
    'tongue_r': (18, 'blunt', *TONGUE, .6, {'kind': 'para', 'power': 30}),
    'kick': (24, 'blunt', B('pelvis', -1.7, -.55, -2.1), B('pelvis', 1.7, -.55, -2.1), 1.3, None),  # 腰の後ろ（後脚と尻で後ろを打つ）
    'hop_crush': (26, 'blunt', *BODY, 2.2, None),
    'leap': (29, 'blunt', *BODY, 2.3, None),
    'belly_flop': (27, 'blunt', B('body', -1.2, -.4, 0), B('body', 1.2, -.4, 0), 2.6, None),
    'spin': (21, 'blunt', B('hind_foot_l'), B('hind_foot_r'), 1.0, None),
    'spit': (12, 'blunt', B('snout', 0, -.2, 0), B('lip', 0, 0, .9), .9, None),
    'croak_blast': (16, 'blunt', B('chest'), B('throat', 0, 0, .6), 3.4, None),
    'hop_rush': (22, 'blunt', *BODY, 2.0, None),
}
for s, _ in SIDES:
    ATTACKS[f'slap_{s}'] = (19, 'blunt', B(f'fore_elbow_{s}'), B(f'fore_tip_{s}'), .8, None)
# 地面の判定（泥の雨・泥水の吐きかけ）: 名前 → (威力, 数, 半径, 散らばり, 並べ方, 打ち出す所)
HAZARDS = {
    'leap': (18, 6, 1.6, 5.5, 'around', None),
    'spit': (17, 5, 1.4, 1.6, 'line', B('snout', 0, -.2, .2)),
}
# 技の移動: 名前 → (距離 m, 向き °, 動き始める tick, 止まる tick)
MOVES = {
    'bite': (1.4, 0, 30, 46), 'slap_l': (.4, 0, 32, 44), 'slap_r': (.4, 0, 32, 44),
    'hop_crush': (8.0, 0, 56, 84), 'leap': (11.0, 0, 88, 128), 'hop_rush': (13.5, 0, 34, 176),
    'retreat': (5.0, 180, 14, 58),
}
# 向きを変える動き: 名前 → (回る °（左が +）, 始め, 終わり)
SPINS = {'turn_l': (90, 6, 72), 'turn_r': (-90, 6, 72), 'pivot_l': (180, 6, 96), 'pivot_r': (-180, 6, 96), 'spin': (360, 58, 98)}
# 長く跳び続ける技の制動（突進の制動と同じ扱い。D-163）
BRAKE = {'hop_rush': (52, 184)}
ORDER = [*ATTACKS, 'turn_l', 'turn_r', 'pivot_l', 'pivot_r', 'roar', 'threat', 'retreat']
# 後隙の反撃で狙う部位の順（技ごとに変える所だけ）
OPEN_PARTS = {'kick': ['hind', 'body'], 'spin': ['hind', 'body', 'head']}
SOUND = {'bite': 'galdros_swing', 'slap_l': 'galdros_swing', 'slap_r': 'galdros_swing', 'kick': 'galdros_swing', 'tongue': 'water_jet', 'tongue_l': 'water_jet', 'tongue_r': 'water_jet', 'spit': 'water_jet', 'croak_blast': 'galdros_roar'}

acts, tracks, curves, follow, opening_report = [], [], [], {}, []


def follow_grid(f, D):
    ts = [min(i * 6, D - 1) for i in range(math.ceil((D - 1) / 6) + 1)]
    return {'shapes': [{'part': pid, 'i': i, 'd': [np.rint(np.r_[pos(a, f, t) - pos(a), pos(b, f, t) - pos(b)] * 100).astype(int).tolist() for t in ts]} for pid, i, (a, b, r) in anchors]}


def opening_of(name, f, D, last, hazards):
    start = math.ceil((last + 28) / 6) * 6
    end = math.floor((D - 12) / 6) * 6
    start = max(start, math.ceil(max([0] + [h['tick'] + h['warnTicks'] + h['activeTicks'] for h in hazards]) / 6) * 6)
    if end - start < 30: return None
    for pid in OPEN_PARTS.get(name, ['head', 'throat', 'body']):
        shapes = next(x[-1] for x in PARTS if x[0] == pid)
        p = np.array([[np.r_[pos(a, f, t), pos(b, f, t)] for a, b, r in shapes] for t in range(start, end + 1)])
        low = max(min(min(p[t, i, 1], p[t, i, 4]) - shapes[i][2] for i in range(len(shapes))) for t in range(len(p)))
        step = float(np.linalg.norm(np.diff(p, axis=0).reshape(-1, 3), axis=1).max())
        if low <= 1.6 and step <= .016:
            opening_report.append([name, pid, start, end, round(float(low), 3), round(step, 5)])
            return {'partId': pid, 'from': start, 'to': end}
    return None


for name in ORDER:
    ex = an[name]['extras']
    D = ex['durationTicks']
    wins = ex['hitWindows'] if name in ATTACKS else []
    f = frames(name)
    ph = [{'id': 'startup', 'from': 0, 'to': wins[0][0]}, {'id': 'active', 'from': wins[0][0], 'to': wins[-1][1]}, {'id': 'recovery', 'from': wins[-1][1], 'to': D}] if wins else [{'id': 'startup', 'from': 0, 'to': D}]
    a = dict(schemaVersion=1, actionId=BASE + name, clip='gb_' + name, tickRate=60, durationTicks=D, phases=ph, rootMotion={'mode': 'none'}, hitWindows=[], cancelWindows=[], events=[], onFinish='keep')
    if name in MOVES:
        dist, angle, m0, m1 = MOVES[name]
        a['rootMotion'] = {'mode': 'controller', 'curveId': 'gb_move_' + name, **({'dirDeg': angle} if angle else {})}
        curves.append({'id': 'gb_move_' + name, 'keys': [[0, 0], [m0, 0], [m1, dist], [D, dist]]})
    if name in BRAKE: a['brake'] = {'from': BRAKE[name][0], 'to': BRAKE[name][1]}
    if name in SPINS:
        deg, s0, s1 = SPINS[name]
        a['spin'] = {'from': s0, 'to': s1, 'degrees': deg}
    if name in ATTACKS:
        dmg, kind, aa, bb, rad, status = ATTACKS[name]
        # 長さ: 舌は、判定の区間の中で最も伸びた長さ（区間の間は伸び切っている）。ほかは、基準の姿の長さ
        L = max(float(np.linalg.norm(pos(bb, f, t) - pos(aa, f, t))) for s, e in wins for t in range(s, e + 1)) if name.startswith('tongue') else float(np.linalg.norm(pos(bb) - pos(aa)))
        tid = 'gb_track_' + name
        keys = []
        for t in range(D + 1):
            p0 = pos(aa, f, t)
            v = pos(bb, f, t) - p0
            keys.append({'t': t, 'grip': vec(p0), 'dir': vec(v / max(1e-9, np.linalg.norm(v)))})
        tracks.append({'id': tid, 'radius': rad, 'from': 0, 'to': round(L, 5), 'keys': keys})
        for k, (s, e) in enumerate(wins):
            hw = dict(id='strike' + str(k + 1), **{'from': s, 'to': e}, shapeTrack=tid, damageType=kind, damageCoefficient=1, maxHitsPerTarget=1, hitstopTicks=0,
                      baseDamage=dmg, guardable=True, guardCost=dmg + 8, reaction='knockdown' if dmg >= 23 else 'flinch')
            if status: hw['status'] = status
            a['hitWindows'].append(hw)
        heavy = name in ('hop_crush', 'leap', 'belly_flop', 'hop_rush')
        a['events'] = [{'tick': max(0, wins[0][0] - 14), 'type': 'sound', 'id': 'galdros_warn'}] + [{'tick': s, 'type': 'sound', 'id': 'ground_slam' if heavy else SOUND.get(name, 'galdros_swing')} for s, e in wins]
    if name in HAZARDS:
        dmg, num, rad, spread, pattern, org = HAZARDS[name]
        s = wins[-1][0] if name != 'spit' else wins[0][0]
        hz = dict(tick=s, count=num, spread=spread, radius=rad, warnTicks=42 if pattern == 'around' else 34, activeTicks=8, baseDamage=dmg, reaction='knockdown' if dmg >= 23 else 'flinch', look='mud', pattern=pattern)
        if org: hz.update(origin=vec(pos(org, f, s) * [1, 0, 1] + [0, .5, 0]), peak=1.2)
        a['hazards'] = [hz]
        a['events'].append({'tick': s, 'type': 'sound', 'id': 'water_plunge'})
    if wins:
        op = opening_of(name, f, D, wins[-1][1], a.get('hazards', []))
        if op is None: raise ValueError(('後隙の反撃の区間が取れない', name))
        a['opening'] = op
        if not name.startswith(('slap_', 'tongue_')) and name not in ('kick', 'spin', 'belly_flop', 'croak_blast'):
            a['turning'] = {'untilTick': wins[0][0] - 8, 'maxDegreesPerSecond': 70}
    if name == 'roar': a['events'] = [{'tick': 18, 'type': 'sound', 'id': 'galdros_roar'}, {'tick': 26, 'type': 'sound', 'id': 'beast_cry'}]
    if name == 'threat': a['events'] = [{'tick': 24, 'type': 'sound', 'id': 'galdros_warn'}]
    if name == 'retreat': a['events'] = [{'tick': 14, 'type': 'sound', 'id': 'water_plunge'}]
    a['events'].sort(key=lambda e: e['tick'])
    acts.append(a)
    follow[a['actionId']] = follow_grid(f, D)

# (技, 近, 遠, 角度, 重み, 待ち tick, 側, 前の空き m, 角度の下限)
CHOICES = [
    ('bite', 0, 6.5, 35, 3.0, 180, None, 0, 0),
    ('tongue', 4, 11.5, 20, 2.6, 240, None, 0, 0),
    ('tongue_l', 2, 9.5, 100, 2.2, 300, 'left', 0, 15), ('tongue_r', 2, 9.5, 100, 2.2, 300, 'right', 0, 15),
    ('slap_l', 0, 5.2, 110, 2.6, 170, 'left', 0, 20), ('slap_r', 0, 5.2, 110, 2.6, 170, 'right', 0, 20),
    ('kick', 0, 7.0, 180, 2.6, 220, None, 0, 125),
    ('hop_crush', 5, 12, 30, 2.2, 320, None, 8, 0),
    ('leap', 9, 18, 35, 1.6, 520, None, 11, 0),
    ('belly_flop', 0, 7.0, 180, 1.6, 480, None, 0, 0),
    ('spin', 0, 7.5, 180, 1.8, 420, None, 0, 0),
    ('spit', 6, 16, 30, 1.8, 360, None, 0, 0),
    ('croak_blast', 0, 6.5, 180, 1.3, 600, None, 0, 0),
    ('hop_rush', 8, 20, 25, 1.8, 500, None, 12, 0),
    ('threat', 6.5, 15, 65, .5, 800, None, 0, 0),
    ('retreat', 0, 3.6, 60, .7, 480, None, 0, 0),
]
choices = []
for nm, lo, hi, ang, w, cd, side, clear, lo_ang in CHOICES:
    c = dict(actionId=BASE + nm, minDist=lo, maxDist=hi, maxAngleDeg=ang, weight=w, cooldownTicks=cd)
    if side: c['side'] = side
    if lo_ang: c['minAngleDeg'] = lo_ang
    if clear: c['clearAhead'] = clear
    choices.append(c)

monster = dict(
    schemaVersion=1, id='monster.grabog', name='沼呑蛙 グラボッグ', rigFamily='frog_grabog', assetId='model.monster.grabog',
    hp=2500, bodyRadius=2.4, turnDegPerSec=70, moveSpeed=2.6, captureAllowed=True,
    element='water', weak=['fire', 'thunder'], resist=['water'],
    lootId='loot.grabog', lootByRank={'rank.2': 'loot.grabog.r2', 'rank.3': 'loot.grabog.r3'},
    capture={'hpRatio': .24, 'tranqNeeded': 2, 'tranqDecayTicks': 900}, respawnTicks=None, breakStaggerTicks=84,
    collision=[{'z': 1.2, 'r': 1.8}, {'z': -.9, 'r': 2.2}],
    approach={'stopDist': 5.0, 'faceDeg': 50},
    turnSteps={'faceDeg': 50, 'backDeg': 130, 'left': BASE + 'turn_l', 'right': BASE + 'turn_r', 'backLeft': BASE + 'pivot_l', 'backRight': BASE + 'pivot_r'},
    discover={'range': 20, 'fovDeg': 150, 'closeRange': 7, 'actionId': BASE + 'roar'},
    rage={'threshold': 540, 'durationTicks': 1800, 'actionId': BASE + 'roar', 'speedScale': 1.12, 'damageScale': 1.14, 'cooldownScale': .82},
    parts=parts, ai={'aggroRange': 200, 'cooldownTicks': [34, 66], 'choices': choices})

states = {k: {'ticks': an[cl]['extras']['durationTicks'], **follow_grid(frames(cl), an[cl]['extras']['durationTicks'])} for k, cl in [('topple', 'topple'), ('flinch', 'flinch_body'), ('stun', 'stun')]}


def write(rel, v, root=None):
    p = (root or args.out) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(v, ensure_ascii=False, separators=(',', ':')) + '\n')


write('monsters/grabog.json', monster)
write('actions/grabog.json', {'schemaVersion': 1, 'actions': acts})
write('tracks/grabog.json', {'schemaVersion': 1, 'tracks': tracks})
write('curves_grabog.json', {'schemaVersion': 1, 'curves': curves})
write('follow/grabog.json', {'schemaVersion': 1, 'monsterId': monster['id'], 'step': 6, 'actions': follow, 'states': states, 'poses': {'sleep': follow_grid(frames('sleep'), 1)}})

# ---------------------------------------------------------------- 素材・剥ぎ取り・依頼
KEYS = ['hide', 'horn', 'tongue', 'sac', 'web', 'gland']
LABELS = [['沼呑蛙の皮', '沼呑蛙の背角', '沼呑蛙の舌', '沼呑蛙の鳴き袋', '沼呑蛙の水かき', '沼呑蛙の痺れ腺'],
          ['沼呑蛙の上皮', '沼呑蛙の鋭背角', '沼呑蛙の長舌', '沼呑蛙の上鳴き袋', '沼呑蛙の上水かき', '沼呑蛙の濃痺れ腺'],
          ['沼呑蛙の厚皮', '沼呑蛙の重背角', '沼呑蛙の剛舌', '沼呑蛙の大鳴き袋', '沼呑蛙の厚水かき', '沼呑蛙の極痺れ腺']]
QUEST_NAMES = ['濁り沢の大口', '沈根を呑む鳴き声', '沢を揺らす大跳躍']
SUMMARY = '沈根沢地の沼呑蛙を狩猟せよ。長い舌と跳びかかりを見極め、膨らんだ鳴き袋を狙え。'
mats, loot, quests = [], [], []
for rank in range(1, 4):
    def mid(k): return f'mat.grabog.{k}.r{rank}'
    mats.extend({'id': mid(k), 'name': v, 'rarity': rank + 1 + (k == 'gland')} for k, v in zip(KEYS, LABELS[rank - 1]))

    def pool(items, weights, count): return {'count': count, 'table': [{'itemId': mid(k), 'weight': w} for k, w in zip(items, weights)]}
    loot.append({'id': 'loot.grabog' + ('' if rank == 1 else f'.r{rank}'), 'carve': pool(KEYS, [34, 14, 14, 12, 20, 6], 3), 'capture': pool(KEYS, [26, 13, 14, 16, 19, 12], 4),
                 'breaks': {'head': pool(['horn', 'hide'], [60, 40], 1), 'throat': pool(['sac', 'gland'], [75, 25], 1), 'back': pool(['horn', 'hide'], [70, 30], 1)}})
    quests.append(dict(id=f'quest.grabog.r{rank}', name=QUEST_NAMES[rank - 1], kind='hunt', summary=SUMMARY, mapId='map.sunkenroot.survey', fieldId='field.sunkenroot',
                       targetMonsterId='monster.grabog', rankId=f'rank.{rank}',
                       requires=['quest.gravants.r1'] if rank == 1 else [('quest.basin.003' if rank == 2 else 'quest.basin.r2.001'), f'quest.grabog.r{rank - 1}'],
                       monsterSpawn={'x': 900, 'z': 16, 'yaw': math.pi}, timeLimitTicks=[90000, 126000, 162000][rank - 1], fieldTimeLimitTicks=[90000, 126000, 162000][rank - 1],
                       maxFaints=3, returnTicks=3600,
                       supplies=[{'itemId': i, 'count': c} for i, c in [('item.heal_tonic', 5), ('item.bind_trap', 1), ('item.calm_orb', 3), ('item.whetstone', 3)]],
                       rewards={'money': [1300, 2600, 4100][rank - 1], 'items': [{'itemId': mid('hide'), 'count': 1}]}, monsterAttackScale=[1, 1.18, 1.36][rank - 1]))
write('items_grabog.json', {'schemaVersion': 1, 'items': [], 'materials': mats})
write('loot_grabog.json', {'schemaVersion': 1, 'tables': loot})
write('quests_grabog.json', {'schemaVersion': 1, 'quests': quests})

NOTES = P / 'data'
species = {'id': 'monster.grabog', 'title': '沼呑蛙', 'name': 'グラボッグ', 'class': 'large', 'variant': 'base', 'rank': 'rank.1', 'frame': 'frame.quad_heavy', 'size': 5.5,
           'habitat': '沈根沢地', 'elements': ['water'], 'statuses': ['paralysis'], 'weak': ['fire', 'thunder'], 'resist': ['water'],
           'look': '苔色の背にいぼ状の角が並ぶ、平たく巨大な角蛙。喉に白い鳴き袋。',
           'organ': '喉の鳴き袋に泥水と空気をため、吐きかけと衝撃の鳴き声に使う。舌の付け根の腺から痺れる粘液を出す。',
           'moves': ['丸呑みの噛みつき', '舌打ち・舌の横薙ぎ', '前脚の払い・後ろ蹴り', '跳びかかり・連続跳び', '大跳躍と泥の雨', '腹打ち・回転', '泥水の吐きかけ', '鳴き袋の衝撃'],
           'parts': ['頭', '鳴き袋', '背の角'], 'materials': LABELS[0],
           'gear': '水属性の武器と、水への耐性と麻痺への備えを持つ防具。', 'armorLook': '苔色の革にいぼの角を並べ、喉元を白い袋状の革で包む。',
           'ecology': {'diet': '沢に入った獲物を、長い舌で巻き取って丸呑みにする。', 'behavior': '泥に半ば埋もれて待ち伏せし、近づいた物へ跳びかかる。',
                       'territory': '濁った水の溜まる根の間と、泡の浅瀬。', 'rhythm': '雨の後と夕方に鳴き、鳴き声で縄張りを示す。',
                       'nest': '根に囲まれた泥の窪みに体を沈めて眠る。', 'relations': '単独で暮らす。人を獲物とはしないが、近づく物には容赦しない。',
                       'juvenile': '幼体は背の角が無く、浅瀬の虫を舌で捕る。', 'signs': '泥に残る大きな腹の跡と、四本指の水かきの足跡。'}}
write('bestiary_grabog.json', {'species': [species]}, NOTES)
write('opening_report.json', opening_report, NOTES)
print('baked', len(acts), 'actions', len(tracks), 'tracks', len(opening_report), 'openings', len(mats), 'materials', flush=True)
