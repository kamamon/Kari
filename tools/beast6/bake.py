"""★6 の大型（雷套竜ラメルザード・轟管獣オルガノス）の戦闘データ・素材・依頼を、作ったモデル（GLB）の動きから作る
（npm run lamelzard:bake・organos:bake。Kari（Claude）。v0.124.0）。

  tools/out/<種>/<種>_game.glb（npm run <種>:build の出力）
    → public/data/monsters/<種>.json   部位・当たりの形・AI の表
      public/data/actions/<種>.json    技（判定の区間・後隙の反撃の区間・向き直り・突進の制動・地面の判定）
      public/data/tracks/<種>.json     攻撃の判定の軌道（60Hz。骨の位置から）
      public/data/curves_<種>.json     技の移動
      public/data/follow/<種>.json     攻撃を受ける部位の追従の表
      public/data/items_<種>.json・loot_<種>.json・quests_<種>.json  素材 18（初級・中級・上級）・剥ぎ取りと報酬の表・依頼 3
      tools/beast6/data/<種>_opening_report.json  後隙の反撃の区間で測った値
      tools/beast6/data/bestiary_<種>.json        登録簿の行（npm run bestiary:import へ渡す案）

作りは tools/narvarg/bake_narvarg.py と同じ（部位・技・地面の判定・AI の表・文は species/<種>.py の combat と TEXT から読む）。出力は手で編集しない。
値（体力・威力・部位の硬さ・技の間合い）は Kari の仮の値（Claude。v0.124.0）。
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
sys.path.insert(0, str(P.parent))
import importlib  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('--species', required=True)
ap.add_argument('--model', type=Path)
ap.add_argument('--out', type=Path, default=ROOT / 'public/data')
args = ap.parse_args()
KEY = args.species
MOD = importlib.import_module(f'beast6.species.{KEY}')
sp = MOD.SP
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
R = dict(head=gi['head'] * S * 1.3, neck=gi['neck'] * S * 1.05, body=gi['body'] * S * 1.0, tail=gi['tail'][1] * S * 1.2,
         fluke=gi['fluke'] * S * .95, leg=gi['leg'][1] * S * 1.1, crest=gi.get('crest', gi['head']) * S * 1.0)
R_BODY = R['body']
T_ = MOD.combat(B, between, R)
# ---------------------------------------------------------------- 部位
# (id, 名前, 肉質 [斬, 打, 弾], 属性の係数, 壊れるまで, 材質, 形 [(端 a, 端 b, 半径)])
PARTS = T_['parts']
TOPPLE = 'hind'
parts, anchors = [], []
for pid, name, z, ez, bd, mat, shapes in PARTS:
    topple = pid == TOPPLE
    p = dict(id=pid, name=name, hitzone=dict(zip(['cut', 'blunt', 'shot'], z)), elementZone=ez, breakDurability=bd, material=mat,
             flinch=dict(threshold=250 if topple else 190, growth=70, ticks=196 if topple else 56, **({'topple': True} if topple else {})),
             shapes=[{'a': vec(pos(a)), 'b': vec(pos(b)), 'r': round(r, 3)} for a, b, r in shapes])
    if pid == 'head': p['head'] = True
    if bd: p['brokenHitzone'] = dict(zip(['cut', 'blunt', 'shot'], [round(min(.95, x + .12), 2) for x in z]))
    parts.append(p)
    anchors.extend((pid, i, v) for i, v in enumerate(shapes))

# ---------------------------------------------------------------- 技
# 名前 → (威力, 種類, 端 a, 端 b, 半径, 状態異常)
ATTACKS = T_['attacks']
LOOK = T_['look']
# 地面の判定: 名前 → [(区間の何番目, 威力, 数, 半径, 散らばり, 並べ方, 打ち出す所[, 状態異常])]
HAZARDS = T_['hazards']
# 技の移動: 名前 → (距離 m, 向き °, 動き始める tick, 止まる tick)
MOVES = MOD.MOVES
SPINS = T_['spins']
BRAKE = T_['brake']
ORDER = [*ATTACKS, 'turn_l', 'turn_r', 'pivot_l', 'pivot_r', 'roar', 'threat', 'retreat']
OPEN_PARTS = T_['openParts']
ROAR = 'galdros_roar'
SOUND = T_['sound']
VFX = T_['vfx']

acts, tracks, curves, follow, opening_report = [], [], [], {}, []


def follow_grid(f, D):
    ts = [min(i * 6, D - 1) for i in range(math.ceil((D - 1) / 6) + 1)]
    return {'shapes': [{'part': pid, 'i': i, 'd': [np.rint(np.r_[pos(a, f, t) - pos(a), pos(b, f, t) - pos(b)] * 100).astype(int).tolist() for t in ts]} for pid, i, (a, b, r) in anchors]}


def opening_of(name, f, D, last, hazards):
    start = math.ceil((last + 30) / 6) * 6
    end = math.floor((D - 12) / 6) * 6
    start = max(start, math.ceil(max([0] + [h['tick'] + h['warnTicks'] + h['activeTicks'] for h in hazards]) / 6) * 6)
    if end - start < 30: return None
    for pid in [x for x in OPEN_PARTS.get(name, ['head', 'neck', 'mantle', 'body']) if any(y[0] == x for y in PARTS)]:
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
        heavy = name in T_['heavy']
        a['events'] = [{'tick': max(0, wins[0][0] - 16), 'type': 'sound', 'id': 'galdros_warn'}] + [{'tick': s, 'type': 'sound', 'id': 'ground_slam' if heavy else SOUND.get(name, 'galdros_swing')} for s, e in wins]
        if name in VFX: a['events'] += [{'tick': s, 'type': 'vfx', 'id': VFX[name]} for s, e in wins]
    if name in HAZARDS:
        a['hazards'] = []
        for wi, dmg, num, rad, spread, pattern, org, *st in HAZARDS[name]:
            s = wins[wi][0]
            hz = dict(tick=s, count=num, spread=spread, radius=rad, warnTicks=44 if pattern == 'around' else 30, activeTicks=8, baseDamage=dmg,
                      reaction='knockdown' if dmg >= 24 else 'flinch', look=LOOK, pattern=pattern)
            if org: hz.update(origin=vec(pos(org, f, s) * [1, 0, 1] + [0, .5, 0]), peak=1.4)
            if st and st[0]: hz['status'] = st[0]
            a['hazards'].append(hz)
            a['events'].append({'tick': s, 'type': 'sound', 'id': T_['crack']})
    if wins:
        op = opening_of(name, f, D, wins[-1][1], a.get('hazards', []))
        if op is None: raise ValueError(('後隙の反撃の区間が取れない', name))
        a['opening'] = op
        if not name.startswith('shoulder_') and name not in T_['noTurn']:
            a['turning'] = {'untilTick': max(10, wins[0][0] - 10), 'maxDegreesPerSecond': 70}
    if name == 'roar': a['events'] = [{'tick': 20, 'type': 'sound', 'id': ROAR}, {'tick': 30, 'type': 'sound', 'id': 'beast_cry'}]
    if name == 'threat': a['events'] = [{'tick': 24, 'type': 'sound', 'id': 'galdros_warn'}]
    if name == 'retreat': a['events'] = [{'tick': 20, 'type': 'sound', 'id': 'ground_slam'}]
    a['events'].sort(key=lambda e: (e['tick'], e['type']))
    acts.append(a)
    follow[a['actionId']] = follow_grid(f, D)

CHOICES = T_['choices']
choices = []
for nm, lo, hi, ang, w, cd, side, clear, lo_ang in CHOICES:
    c = dict(actionId=BASE + nm, minDist=lo, maxDist=hi, maxAngleDeg=ang, weight=w, cooldownTicks=cd)
    if side: c['side'] = side
    if lo_ang: c['minAngleDeg'] = lo_ang
    if clear: c['clearAhead'] = clear
    choices.append(c)

ch, pe = bind[J['chest']][2], bind[J['pelvis']][2]
monster = dict(
    schemaVersion=1, id=sp['id'], name=f"{sp['title']} {sp['name']}", rigFamily=f'quad_{KEY}', assetId=f'model.monster.{KEY}',
    hp=sp['hp'][0], bodyRadius=round(R_BODY * 1.6, 2), turnDegPerSec=65, moveSpeed=sp['speed'][0], captureAllowed=True,
    element=sp['element'], weak=sp['weak'], resist=sp['resist'],
    lootId=f'loot.{KEY}', lootByRank={'rank.2': f'loot.{KEY}.r2', 'rank.3': f'loot.{KEY}.r3'},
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

# ---------------------------------------------------------------- 素材・剥ぎ取り・依頼（初級 = ★6 が初めての狩り、中級・上級）
T = sp['title']
TX = MOD.TEXT
KEYS = TX['keys']
LABELS = TX['labels']
BREAKS = TX['breaks']
QUEST_NAMES = TX['questNames']
SUMMARY = TX['summary']
mats, loot, quests = [], [], []
for rank in (1, 2, 3):
    def mid(k): return f'mat.{KEY}.{k}.r{rank}'
    mats.extend({'id': mid(k), 'name': v, 'rarity': rank + 2 + (k == KEYS[-1])} for k, v in zip(KEYS, LABELS[rank]))

    def pool(items, weights, count): return {'count': count, 'table': [{'itemId': mid(k), 'weight': w} for k, w in zip(items, weights)]}
    loot.append({'id': f'loot.{KEY}' + ('' if rank == 1 else f'.r{rank}'), 'carve': pool(KEYS, [34, 18, 14, 12, 12, 10], 3), 'capture': pool(KEYS, [26, 16, 16, 14, 10, 18], 4),
                 'breaks': {pid: pool(it, [70, 30], 1) for pid, it in BREAKS.items()}})
    # 初級（★6）: 星と受けられる条件は、依頼の掲示の progression（quest_board.json）が決める（ここの requires は、上書きされる）。
    # 中級・上級: 段の道（ガルドロス）の次の級の始まりと、1 つ下の自分の依頼の後
    q = dict(id=f'quest.{KEY}.r{rank}', name=QUEST_NAMES[rank], kind='hunt', summary=SUMMARY, mapId=f'map.{sp["field"]}.survey', fieldId=f'field.{sp["field"]}',
             targetMonsterId=sp['id'], rankId=f'rank.{rank}',
             requires=['quest.ignavorg.r1'] if rank == 1 else [('quest.basin.003' if rank == 2 else 'quest.basin.r2.001'), f'quest.{KEY}.r{rank - 1}'],
             monsterSpawn={'x': 900, 'z': 16, 'yaw': math.pi}, timeLimitTicks=[108000, 126000, 162000][rank - 1], fieldTimeLimitTicks=[108000, 126000, 162000][rank - 1],
             maxFaints=3, returnTicks=3600,
             supplies=[{'itemId': i, 'count': c} for i, c in [('item.heal_tonic', 8), ('item.bind_trap', 1), ('item.calm_orb', 3), ('item.whetstone', 4)]],
             rewards={'money': sp['money'][rank - 1], 'items': [{'itemId': mid(KEYS[0]), 'count': 2 if rank == 1 else 1}]}, monsterAttackScale=sp['attackScale'][rank - 1])
    quests.append(q)
write(f'items_{KEY}.json', {'schemaVersion': 1, 'items': [], 'materials': mats})
write(f'loot_{KEY}.json', {'schemaVersion': 1, 'tables': loot})
write(f'quests_{KEY}.json', {'schemaVersion': 1, 'quests': quests})

NOTES = P / 'data'
eco = TX['eco']
species = {'id': sp['id'], 'title': T, 'name': sp['name'], 'class': 'large', 'variant': 'base', 'rank': 'rank.1', 'frame': 'frame.quad_heavy',
           'size': round(float(np.ptp(bind[:, 2]) + 1.5), 1), 'habitat': sp['fieldName'], 'elements': [sp['element']],
           'statuses': [sp['status']] if sp['status'] else [], 'weak': sp['weak'], 'resist': sp['resist'],
           'look': eco['look'], 'organ': eco['organ'], 'moves': eco['moves'], 'parts': TX['parts'], 'materials': LABELS[1],
           'gear': eco['gear'], 'armorLook': eco['armorLook'], 'ecology': eco['ecology']}
write(f'bestiary_{KEY}.json', {'species': [species]}, NOTES)
write(f'{KEY}_opening_report.json', opening_report, NOTES)
print(KEY, 'baked', len(acts), 'actions', len(tracks), 'tracks', len(opening_report), 'openings', len(mats), 'materials', flush=True)
