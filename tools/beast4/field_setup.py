"""★4 の 4 種の狩場へ、狩りに要るものを書く（Kari（Claude）。v0.118.0）。作りは tools/wyvern/field_setup.py と同じ。

  python3 tools/beast4/field_setup.py --species durgand    錆星高原（ruststar）
  python3 tools/beast4/field_setup.py --species nazrok     雨裂断崖（raincliff）
  python3 tools/beast4/field_setup.py --species skorva     枯響河床（dryriver）
  python3 tools/beast4/field_setup.py --species balkadon   伏熱石原（buriedheat）
  python3 tools/beast4/field_setup.py --species murgant    冷銅洞庭（coldcopper）
  巡り方は species.py の route（始めのエリア・巡るエリア・巣）。

  ・大型の巡り方 routes
  ・大型が通る出口の印 large と、着く所 arriveLarge（出口から 18m 中へ。外周・岩から離す）

このファイルは、生成器の出力ではない（採取ツアー用の地形として届いたもの）。作りは tools/alvoda/field_setup.py と同じ（水場は無い）。
何度走らせても同じ結果になる。
"""
import argparse, json, math, sys
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(Path(__file__).parent))
from species import SPECIES  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('--species', required=True, choices=sorted(SPECIES))
KEY = ap.parse_args().species
SP = SPECIES[KEY]
FIELD = ROOT / f'public/data/fields/{SP["field"]}.json'
POOLS = {}
ROUTE = SP['route']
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
base['routes'] = {k: v for k, v in base['routes'].items() if k != SP['id']}
areas = {a['id']: a for a in f['areas']}
for aid, pool in POOLS.items():
    areas[aid].pop('pools', None)
    areas[aid]['pools'] = [pool]
f['routes'] = {**f['routes'], SP['id']: ROUTE}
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

n = sum(1 for a in f['areas'] for e in a['exits'] if e.get('large'))
print(SP['field'] + ':', 'route', ROUTE, 'large exits', n)
