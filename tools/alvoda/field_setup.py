"""銅苔段丘（public/data/fields/copperterrace.json と、1 つの狩場の地図 maps/copperterrace_survey.json）へ、アルヴォーダの狩りに要るものを書く（Claude。v0.89.0）。

  ・エリア 3（銅筋の床）の深い水場 pools（位置と大きさは、ChatGPT の Pull Request #60 の案: 中心 (906, −21)・半径 11m・岸 (906, −7)）
  ・v0.93.0（Claude）: 巡るほかのエリアのうち、エリア 2（湧水の段）とエリア 7（冷泉の縁）にも水場（半径 10m）。
    位置は、外周・岩・出口・着く所・採取点・エリアの中心（道しるべ）と、出口から中心への道から離れた所を探して決めた。
    エリア 4（丸い苔棚）には置かない（水場の無い所では給水できない = 地上の技だけで戦う所を残す）
  ・大型の巡り方 routes（エリア 3 から、3 → 2 → 4 → 7。巣は 9）
  ・大型が通る出口の印 large と、着く所 arriveLarge（出口から 18m 中へ。外周・岩・水場から離す）

この 2 つのファイルは、生成器の出力ではない（採取ツアー用の地形として届いたもの）。ここは、何を足したかの記録を兼ねた道具で、
何度走らせても同じ結果になる（python3 tools/alvoda/field_setup.py）。
"""
import json, math
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
FIELD = ROOT / 'public/data/fields/copperterrace.json'
MAP = ROOT / 'public/data/maps/copperterrace_survey.json'
POOL = dict(id='pool.copperterrace.a3', x=906, z=-21, r=11, shore=dict(x=906, z=-7, yaw=round(math.pi, 4)))
POOLS = {
    'a3': POOL,
    # 岸は、どれも縁から 3m 外（潜る動きの、体が沈み切っている間に、水場の円の中に居る遠さ）
    'a2': dict(id='pool.copperterrace.a2', x=632, z=4, r=10, shore=dict(x=620.1, z=-1.24, yaw=1.156)),
    # エリア 7 の岸は、水場の南東（採取点の草 2 つから 9m 以上。真南は、草の採取点まで 4m で、岸に立つ体と重なる）
    'a7': dict(id='pool.copperterrace.a7', x=897, z=323, r=10, shore=dict(x=907.65, z=315.54, yaw=-0.9598)),
}
ROUTE = dict(start='a3', roam=['a3', 'a2', 'a4', 'a7'], nest='a9')
ARRIVE_IN, EDGE, ROCK_GAP, POOL_GAP = 18.0, 8.0, 4.5, 6.0
C = dict(ensure_ascii=False, separators=(',', ':'))


def dump_field(f):
    out = ['{']
    keys = [k for k in f if k != 'areas']
    for k in keys:
        out.append(f'  {json.dumps(k)}: {json.dumps(f[k], **C)},')
    out.append('  "areas": [')
    out += [f'    {json.dumps(a, **C)}' + (',' if i < len(f['areas']) - 1 else '') for i, a in enumerate(f['areas'])]
    out += ['  ]', '}']
    return '\n'.join(out) + '\n'


def edge_dist(shape, x, z):
    """外周までの距離（中なら正）"""
    best, inside = 1e9, False
    n = len(shape)
    for i in range(n):
        (ax, az), (bx, bz) = shape[i], shape[(i + 1) % n]
        if (az > z) != (bz > z) and x < ax + (bx - ax) * (z - az) / (bz - az):
            inside = not inside
        vx, vz = bx - ax, bz - az
        t = max(0, min(1, ((x - ax) * vx + (z - az) * vz) / max(vx * vx + vz * vz, 1e-9)))
        best = min(best, math.hypot(x - ax - vx * t, z - az - vz * t))
    return best if inside else -best


text = FIELD.read_text()
f = json.loads(text)
# 足す前の形で書き直して、同じになることを確かめる（書式を崩さない）
base = json.loads(text)
for a in base['areas']:
    a.pop('pools', None)
    for e in a['exits']:
        e.pop('large', None); e.pop('arriveLarge', None)
base['routes'] = {k: v for k, v in base['routes'].items() if k != 'monster.alvoda'}
areas = {a['id']: a for a in f['areas']}
for aid, pool in POOLS.items():
    areas[aid].pop('pools', None)
    areas[aid]['pools'] = [pool]
f['routes'] = {**f['routes'], 'monster.alvoda': ROUTE}
for a in f['areas']:
    for e in a['exits']:
        b = areas[e['to']]
        e.pop('large', None); e.pop('arriveLarge', None)
        if not (a['large'] and b['large']) or 'camp' in (a['id'], b['id']):
            continue
        back = next(x for x in b['exits'] if x['to'] == a['id'])
        cx, cz = b['center']['x'], b['center']['z']
        dx, dz = cx - back['x'], cz - back['z']
        L = math.hypot(dx, dz)
        ok = None
        for d in [ARRIVE_IN + 2 * k for k in range(0, 40)]:
            if d > L:
                break
            x, z = back['x'] + dx / L * d, back['z'] + dz / L * d
            if edge_dist(b['shape'], x, z) < EDGE:
                continue
            if any(math.hypot(x - r['x'], z - r['z']) < r['r'] + ROCK_GAP for r in b['rocks']):
                continue
            if any(math.hypot(x - p['x'], z - p['z']) < p['r'] + POOL_GAP for p in b.get('pools', [])):
                continue
            ok = (x, z)
            break
        if ok is None:
            ok = (cx, cz)
        e['large'] = True
        e['arriveLarge'] = dict(x=round(ok[0], 3), z=round(ok[1], 3), yaw=e['arrive']['yaw'])
# 鍵の並び: pools は、毎回同じ所（エリアの最後）へ
for aid in POOLS:
    areas[aid]['pools'] = areas[aid].pop('pools')
assert dump_field(base) == dump_field(json.loads(dump_field(base)))
FIELD.write_text(dump_field(f))

m = json.loads(MAP.read_text())
m['pools'] = [POOL]
MAP.write_text(json.dumps(m, ensure_ascii=False, indent=2) + '\n')
n = sum(1 for a in f['areas'] for e in a['exits'] if e.get('large'))
print('copperterrace: pools', [p['id'] for p in POOLS.values()], 'route', ROUTE, 'large exits', n)
