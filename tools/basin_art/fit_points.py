# 風礫盆地の形を設定図に合わせた後（v0.120.0。docs/spec.md の 54 章）、採取点・納品箱・池が、新しい外周・岩・出口の決まりを
# 満たさなくなった所だけを、いちばん近い置ける所へ動かす（満たしている点は動かさない。何度走らせても同じ）。
# 決まりは src/data/validators.ts の validateGather と src/data/fieldGathering.ts（外周 1.6m・岩 1.2m・出口 4m・同じ依頼の点どうし 4m）。
# ここでは、それより少し広く取る（外周 2.2m・岩 1.6m・出口 4.6m・ほかの点 4.5m）。使い方: python3 tools/basin_art/fit_points.py
import json, math, os
import numpy as np
D = os.path.join(os.path.dirname(__file__), '..', '..', 'public', 'data')
field = json.load(open(os.path.join(D, 'fields', 'basin.json'), encoding='utf8'))
A = {a['id']: a for a in field['areas']}
EDGE, ROCK, EXIT, APART = 2.2, 1.6, 4.6, 4.5

def inside(poly, x, z):
    c = False
    for i in range(len(poly)):
        xi, zi = poly[i]; xj, zj = poly[i - 1]
        if (zi > z) != (zj > z) and x < (xj - xi) * (z - zi) / (zj - zi) + xi: c = not c
    return c
def wd(poly, x, z):
    P = np.array(poly); b = np.roll(P, -1, 0); ex, ez = b[:, 0] - P[:, 0], b[:, 1] - P[:, 1]
    t = np.clip(((x - P[:, 0]) * ex + (z - P[:, 1]) * ez) / (ex * ex + ez * ez), 0, 1)
    d = float(np.hypot(x - (P[:, 0] + ex * t), z - (P[:, 1] + ez * t)).min())
    return d if inside(poly, x, z) else -d

def ok(aid, x, z, others, edge=EDGE):
    a = A[aid]
    if wd(a['shape'], x, z) < edge: return False
    if any(math.hypot(x - o['x'], z - o['z']) < o['r'] + ROCK for o in a['rocks']): return False
    if any(math.hypot(x - e['x'], z - e['z']) < e['r'] + EXIT for e in a['exits']): return False
    if any(math.hypot(x - q['x'], z - q['z']) < (q['r'] + ROCK if 'r' in q else 0) for q in a.get('platforms_c', [])): return False
    if any(oa == aid and math.hypot(x - ox, z - oz) < APART for oa, ox, oz in others): return False
    return True

def platforms_ok(aid, x, z):
    return not any(p['minX'] - 1 < x < p['maxX'] + 1 and p['minZ'] - 1 < z < p['maxZ'] + 1 for p in A[aid]['platforms'])

def nearest(aid, x0, z0, others, edge=EDGE):
    for rad in np.arange(0.5, 60, 0.5):
        best = None
        for k in range(int(8 + rad * 4)):
            t = 2 * math.pi * k / int(8 + rad * 4)
            x, z = round((x0 + rad * math.cos(t)) * 2) / 2, round((z0 + rad * math.sin(t)) * 2) / 2
            if ok(aid, x, z, others, edge) and platforms_ok(aid, x, z):
                return x, z
    raise SystemExit(f'{aid} ({x0}, {z0}) の近くに置ける所が無い')

gp = os.path.join(D, 'field_gathering.json'); ep = os.path.join(D, 'quests_errands.json')
g = json.load(open(gp, encoding='utf8')); e = json.load(open(ep, encoding='utf8'))
moved = {}
# 池: 外周から 半径 + 1.5m。だめなら、設定図の涸れ沢の窪み（骨組みの h）へ寄せる。岸は池の縁から 1m 外、いちばん広い向き
p = g['pond']; a5 = A[p['areaId']]
if math.hypot(p['x'] - a5['center']['x'], p['z'] - a5['center']['z']) < p['radius'] + p['terrainBlendM'] + 6 or wd(a5['shape'], p['x'], p['z']) < p['radius'] + 1.5 or any(math.hypot(p['x'] - o['x'], p['z'] - o['z']) < o['r'] + p['radius'] + 1 for o in a5['rocks']):
    nav = a5['nav']
    cands = sorted(nav, key=lambda q: -wd(a5['shape'], q[0], q[1]))
    best = None
    for x in np.arange(a5['bounds']['minX'], a5['bounds']['maxX'], 0.5):
        for z in np.arange(a5['bounds']['minZ'], a5['bounds']['maxZ'], 0.5):
            d = wd(a5['shape'], x, z)
            if d < p['radius'] + p['terrainBlendM'] + 0.5: continue  # 池の縁の削りが、外周の坂にかからない
            if any(math.hypot(x - o['x'], z - o['z']) < o['r'] + p['radius'] + 1.5 for o in a5['rocks']): continue
            if any(math.hypot(x - ex['x'], z - ex['z']) < ex['r'] + p['radius'] + 6 for ex in a5['exits']): continue
            # 中心（平らに残す戦う床）からは離す。設定図の涸れ沢の窪み（骨組みの h = 道しるべの 3 つ目）にいちばん近い所
            if math.hypot(x - a5['center']['x'], z - a5['center']['z']) < p['radius'] + p['terrainBlendM'] + 6: continue
            hx, hz = a5['nav'][2]
            s = math.hypot(x - hx, z - hz)
            if best is None or s < best[0]: best = (s, float(x), float(z))
    assert best, '池を置ける所が無い'
    _, px, pz = best
    old_bank = (p['bank']['x'], p['bank']['z'])
    bx, bz = max(((px + (p['radius'] + 1.2) * math.cos(t), pz + (p['radius'] + 1.2) * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 24, endpoint=False)),
                 key=lambda q: wd(a5['shape'], q[0], q[1]))
    p['x'], p['z'] = px, pz
    p['bank'] = dict(x=round(bx, 2), z=round(bz, 2))
    moved[(p['areaId'], old_bank[0], old_bank[1])] = (p['bank']['x'], p['bank']['z'])
    print('池', (px, pz), '岸', p['bank'])
pond_c = (g['pond']['areaId'], g['pond']['x'], g['pond']['z'], g['pond']['radius'])

def fix(nodes, depot=None, shared=()):
    pts = [(n['areaId'], n['x'], n['z']) for n in nodes] + ([(depot['areaId'], depot['x'], depot['z'])] if depot else [])
    items = list(nodes) + ([depot] if depot else [])
    for i, n in enumerate(items):
        key = (n['areaId'], n['x'], n['z'])
        if key in moved:
            n['x'], n['z'] = moved[key]; pts[i] = (n['areaId'], n['x'], n['z']); continue
        if n.get('kind') == 'fish': continue
        others = [q for j, q in enumerate(pts) if j != i] + [q for q in shared if q != key]
        if pond_c[0] == n['areaId']: others = others + [(pond_c[0], pond_c[1] + dx, pond_c[2] + dz) for dx, dz in ((0, 0), (2, 0), (-2, 0), (0, 2), (0, -2))]
        if ok(n['areaId'], n['x'], n['z'], others) and platforms_ok(n['areaId'], n['x'], n['z']): continue
        nx, nz = nearest(n['areaId'], n['x'], n['z'], others)
        moved[key] = (nx, nz)
        print('動かした', n.get('id', '納品箱'), key, '→', (nx, nz))
        n['x'], n['z'] = nx, nz; pts[i] = (n['areaId'], nx, nz)

fix(g['nodes'])
for n in g['nodes']:
    if n['kind'] == 'fish': n['x'], n['z'] = g['pond']['bank']['x'], g['pond']['bank']['z']
# 依頼の点は、狩場の採取点（同じ所を使う点は除く）からも離す
catalog = [(n['areaId'], n['x'], n['z']) for n in g['nodes']]
for q in e['quests']: fix(q['gather']['nodes'], q['gather']['depot'], catalog)

def write(path, obj, src):
    # 元の書き方（字下げ 2）を保つ
    open(path, 'w', encoding='utf8').write(json.dumps(obj, ensure_ascii=False, indent=2) + '\n')
write(gp, g, None); write(ep, e, None)
