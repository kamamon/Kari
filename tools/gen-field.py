# フィールド（エリアに分かれた狩場）のデータを作る。使い方: python3 tools/gen-field.py
# 風礫盆地: 野営地 + 10 エリア。エリアは 1 つの座標の中に 240m おきに離して置く（離れているので、別のエリアの相手とは当たらない）。
# エリア 3 は、これまでの狩場（maps/basin_training.json）と同じ形・同じ位置（原点）にしてある。
# v0.120.0: ほかのエリアの形は、設定図（art-source/env/basin_areas/）の上の骨組み ART から作る。形を変えたら tools/basin_art/fit_points.py で採取点を合わせる。
import json, math, os, random
import numpy as np
from scipy import ndimage
from skimage import measure

ROOT = os.path.join(os.path.dirname(__file__), '..', 'public', 'data')
PITCH = 240.0
legacy = json.load(open(os.path.join(ROOT, 'maps', 'basin_training.json'), encoding='utf8'))

# id, 番号, 名前, 種類, 大型が入れるか, マス（列, 行。行は北が大きい）, 幅, 奥行き
AREAS = [
    ('camp', 0, '野営地', 'camp', False, (0, 0), 36, 28),
    ('a1', 1, '礫の坂', 'path', False, (1, 0), 56, 44),
    ('a2', 2, '風の草原', 'hunt', True, (0, 1), 84, 64),
    ('a3', 3, '岩原', 'hunt', True, (1, 1), 80, 60),
    ('a4', 4, '立ち岩の丘', 'hunt', True, (0, 2), 72, 60),
    ('a5', 5, '涸れ沢', 'path', False, (2, 0), 60, 44),
    ('a6', 6, '晶脈の露頭', 'hunt', True, (2, 1), 88, 66),
    ('a7', 7, '北の台地', 'hunt', True, (1, 2), 84, 62),
    ('a8', 8, '崩れ谷', 'path', False, (3, 0), 52, 48),
    ('a9', 9, '西の礫原', 'hunt', True, (3, 1), 80, 64),
    ('a10', 10, '晶の窪地', 'nest', True, (2, 2), 70, 58),
]
# エリアの色合いと風の音（v0.51.0。#19 の F06「色と音の作り分け」と、04 のエリアの表。描画と音だけで、当たりには関わらない。Kari の仮の値）。
# ground = 地面の色に掛ける倍率（赤・緑・青。礫は暖かく、草原は緑、涸れ沢は砂の色、晶の所は冷たく、崩れ谷は暗く）。
# wind = 風の音の大きさ（1 = v0.50.0 まで。広く開けた原と台地は強く、狭い谷・沢と巣は弱く。敵の声を埋めない 1.6 まで）
AREA_LOOK = {
    'camp': dict(ground=[1.0, 1.0, 1.0], wind=0.7),
    'a1': dict(ground=[1.02, 0.99, 0.94], wind=0.8),
    'a2': dict(ground=[0.96, 1.04, 0.94], wind=1.4),
    'a3': dict(ground=[1.0, 1.0, 1.0], wind=1.0),
    'a4': dict(ground=[1.03, 1.01, 0.92], wind=1.15),
    'a5': dict(ground=[1.07, 0.99, 0.86], wind=0.5),
    'a6': dict(ground=[0.95, 0.99, 1.05], wind=0.95),
    'a7': dict(ground=[1.04, 1.04, 0.94], wind=1.6),
    'a8': dict(ground=[0.92, 0.9, 0.86], wind=0.45),
    'a9': dict(ground=[1.02, 0.99, 0.94], wind=1.05),
    'a10': dict(ground=[0.94, 0.97, 1.05], wind=0.6),
}
EDGES = [('camp', 'a1'), ('a1', 'a5'), ('a5', 'a8'), ('a1', 'a3'), ('a5', 'a6'), ('a8', 'a9'), ('a2', 'a3'), ('a3', 'a6'), ('a6', 'a9'),
         ('a2', 'a4'), ('a3', 'a7'), ('a6', 'a10'), ('a4', 'a7'), ('a7', 'a10')]
ORIGIN = (1, 1)  # エリア 3 のマスを原点に置く
EXIT_R, ARRIVE, ARRIVE_LARGE, INSET = 3.2, 8.0, 15.0, 2.0

info = {a[0]: a for a in AREAS}
def center(aid):
    c, r = info[aid][5]
    return ((c - ORIGIN[0]) * PITCH, (r - ORIGIN[1]) * PITCH)
def r1(v): return round(v, 2)

# ---- 自然な形のエリア（v0.20.0。docs/spec.md の 18.4）----
# エリアの形は、骨組み（中心と半径を持つ点を、線でつないだもの）のまわりの「膨らみ」で決める。
# 骨組みの線ごとに、半径を線に沿って変えた太い筒を考え、どれかの筒の中なら歩ける。そこへ、ゆるい起伏の雑音を足し、
# なめらかにしてから、境目の線（外周）を取り出す。出口は、骨組みの端（口）の先に開ける。
# 点の座標は、エリアの中心からの (x, z 北, 半径)。口の向きは、隣のエリアの方角（E = +X / W = -X / N / S）。
# v0.42.0（D-133）: 上から見ると +X は西（北を上にした地図の左）。E/W の印と、マス目の列（+X ほど大きい）は、これまでどおり +X / -X の意味。
# 名前だけを上から見た向きに合わせた（エリア 9 は、+X の端なので「西の礫原」。これまでは「東の礫原」）。
SKELETON = {
    # 野営地: 小さな林間の空き地
    'camp': dict(size='narrow', nodes=dict(c=(0, 0, 13), w=(-8, 3, 9), mE=(22, 0, 6.5)), segs=[('c', 'w'), ('c', 'mE')], noise=1.0),
    # 1 礫の坂: T の字の狭い谷（幅 13〜17m）
    'a1': dict(size='narrow', nodes=dict(mW=(-34, 0, 6.5), w=(-20, 3, 7.5), c=(-4, 1, 8.5), e=(14, -4, 7), mE=(34, 0, 6.5), n=(0, 14, 6.5), mN=(2, 30, 6.5)),
               segs=[('mW', 'w'), ('w', 'c'), ('c', 'e'), ('e', 'mE'), ('c', 'n'), ('n', 'mN')], noise=0.8),
    # 2 風の草原: 広い原（約 105 × 95m）。戦いやすい
    'a2': dict(size='wide', nodes=dict(c=(0, 0, 34), sw=(-22, -18, 22), ne=(20, 20, 24), se=(24, -20, 18), nw=(-24, 18, 16), mE=(52, 0, 9), mN=(0, 50, 9)),
               segs=[('c', 'sw'), ('c', 'ne'), ('c', 'se'), ('c', 'nw'), ('c', 'mE'), ('c', 'mN')], noise=1.6),
    # 3 岩原: 岩の位置は、これまでの狩場のまま。出口も同じ位置（口の先が、これまでの外周の線）
    'a3': dict(size='medium', nodes=dict(c=(0, 0, 24), w=(-20, 2, 19), e=(20, -2, 16), n=(-4, 14, 14), s=(4, -14, 14), se=(18, -14, 10), sw=(-18, -12, 10), ne=(10, 16, 11),
                                       mS=(0, -22, 8), mW=(-32, 0, 8), mE=(32, 0, 8), mN=(0, 22, 8)),
               segs=[('c', 'w'), ('c', 'e'), ('c', 'n'), ('c', 's'), ('e', 'se'), ('w', 'sw'), ('n', 'ne'), ('s', 'mS'), ('w', 'mW'), ('e', 'mE'), ('n', 'mN')], noise=1.2),
    # 4 立ち岩の丘: 2 つの丘が、幅 16m ほどのくびれでつながる
    'a4': dict(size='medium', nodes=dict(a=(-14, -8, 17), m=(1, 2, 8), b=(16, 12, 18), mS=(-14, -34, 8), mE=(42, 12, 8)),
               segs=[('a', 'm'), ('m', 'b'), ('a', 'mS'), ('b', 'mE')], noise=1.2),
    # 5 涸れ沢: 曲がりくねった、狭い沢（幅 12〜16m）
    'a5': dict(size='narrow', nodes=dict(mW=(-34, 2, 6), w=(-20, -4, 7), c=(-4, 2, 8), e=(14, 8, 6.5), mE=(34, 2, 6), n=(-2, 16, 6), mN=(0, 30, 6.5)),
               segs=[('mW', 'w'), ('w', 'c'), ('c', 'e'), ('e', 'mE'), ('c', 'n'), ('n', 'mN')], noise=0.8),
    # 6 晶脈の露頭: 広い原（約 105 × 95m）
    'a6': dict(size='wide', nodes=dict(c=(0, 0, 32), w=(-22, 6, 18), e=(22, -6, 20), n=(6, 22, 16), s=(-6, -22, 16), ne=(24, 16, 12),
                                     mS=(0, -44, 9), mW=(-50, 4, 9), mE=(52, -2, 9), mN=(4, 46, 9)),
               segs=[('c', 'w'), ('c', 'e'), ('c', 'n'), ('c', 's'), ('c', 'ne'), ('s', 'mS'), ('w', 'mW'), ('e', 'mE'), ('n', 'mN')], noise=1.6),
    # 7 北の台地: 広い原（約 110 × 90m）
    'a7': dict(size='wide', nodes=dict(c=(0, 0, 33), w=(-24, -4, 20), e=(24, 4, 20), nw=(-14, 20, 16), se=(12, -20, 14), mS=(4, -44, 9), mW=(-52, -2, 9), mE=(52, 4, 9)),
               segs=[('c', 'w'), ('c', 'e'), ('c', 'nw'), ('c', 'se'), ('se', 'mS'), ('w', 'mW'), ('e', 'mE')], noise=1.6),
    # 8 崩れ谷: L の字の、狭い谷（幅 12〜16m）
    'a8': dict(size='narrow', nodes=dict(mW=(-30, -2, 6), w=(-14, 2, 7.5), c=(-2, 6, 8), n=(6, 18, 6), mN=(4, 30, 6)),
               segs=[('mW', 'w'), ('w', 'c'), ('c', 'n'), ('n', 'mN')], noise=0.8),
    # 9 西の礫原: そら豆の形の原（約 85 × 75m。v0.41.0 までの名前は「東の礫原」）
    'a9': dict(size='medium', nodes=dict(c=(0, 0, 22), a=(-16, 10, 16), b=(16, -8, 18), d=(14, 16, 12), mS=(8, -36, 8), mW=(-44, 8, 8)),
               segs=[('c', 'a'), ('c', 'b'), ('c', 'd'), ('b', 'mS'), ('a', 'mW')], noise=1.4),
    # 10 晶の窪地: 丸い窪地（巣）
    'a10': dict(size='medium', nodes=dict(c=(0, 0, 27), l=(8, 10, 14), mS=(0, -36, 8), mW=(-38, 0, 8)),
                segs=[('c', 'l'), ('c', 'mS'), ('c', 'mW')], noise=1.2),
}

# ---- 設定図から作る骨組み（利用者の絵 2026-12-02「フィールド生成「風礫盆地」」。art-source/env/basin_areas/。docs/spec.md の 54 章）----
# エリア 3 のほかは、上の SKELETON（種から作った仮の形）を、設定図の上で決めた骨組みで置き換える。
# 大きさ: 横の広がり（点の x ± 半径）が、これまでの骨組みと同じになる縮尺（m / 画素）。縦は、斜めに見下ろした絵の縮み ART_SQUASH で戻す。
ART_FILES = {'camp': '01_camp', 'a1': '02_a1_gravel_slope', 'a2': '03_a2_wind_meadow', 'a3': '04_a3_rock_plain_v2', 'a4': '05_a4_split_rock_hill',
             'a5': '06_a5_dry_stream_v2', 'a6': '07_a6_mineral_outcrop', 'a7': '08_a7_north_plateau', 'a8': '09_a8_collapse_gorge',
             'a9': '10_a9_west_gravel', 'a10': '11_a10_crystal_hollow'}
ART_CX, ART_CY, ART_SQUASH = 768.0, 520.0, 1.55
ART = {
 'camp': dict(nodes=dict(c=(720,560,280), t=(1000,400,170), w=(430,480,220), p=(220,340,140), mE=(60,300,130), b=(620,700,250)),
              segs=[('c','t'),('c','w'),('w','p'),('p','mE'),('c','b'),('w','b')]),
 'a1': dict(nodes=dict(mN=(765,90,80), n1=(745,260,100), n2=(800,430,105), c=(850,590,110), e1=(330,560,110), mE=(60,500,85),
                       w1=(1180,500,105), mW=(1470,465,85), g=(640,760,100)),
            segs=[('mN','n1'),('n1','n2'),('n2','c'),('c','e1'),('e1','mE'),('c','w1'),('w1','mW'),('c','g'),('g','e1')]),
 'a2': dict(nodes=dict(c=(760,570,330), l=(440,520,250), r=(1110,560,290), b=(760,770,240), t=(730,330,210), e1=(220,450,120), mE=(60,430,75), mN=(725,100,70),
                       nw=(450,350,200), ne=(1050,360,220), sw=(450,700,220), se=(1080,720,230)),
            segs=[('c','l'),('c','r'),('c','b'),('c','t'),('l','e1'),('e1','mE'),('t','mN'),('c','nw'),('c','ne'),('c','sw'),('c','se')]),
 'a4': dict(nodes=dict(b=(440,250,200), b2=(270,360,155), mE=(50,390,70), m=(650,440,110), a=(860,650,250), a2=(1150,570,150), s1=(830,850,110), mS=(830,975,70)),
            segs=[('b','b2'),('b2','mE'),('b','m'),('m','a'),('a','a2'),('a','s1'),('s1','mS')]),
 'a5': dict(nodes=dict(mE=(40,480,85), e1=(260,500,85), h=(560,585,175), c=(800,500,95), w1=(1100,470,90), mW=(1490,420,85), n1=(765,250,80), mN=(760,70,80), low=(1060,640,110)),
            segs=[('mE','e1'),('e1','h'),('h','c'),('c','w1'),('w1','mW'),('c','n1'),('n1','mN'),('w1','low')]),
 'a6': dict(nodes=dict(c=(760,520,350), l=(410,480,210), r=(1110,470,220), t=(760,260,170), b=(760,760,180), mN=(760,70,75), mS=(745,985,75), mE=(45,460,75), mW=(1490,450,75),
                       nw=(460,340,150), ne=(1070,330,150), sw=(460,690,150), se=(1080,700,170)),
            segs=[('c','l'),('c','r'),('c','t'),('c','b'),('t','mN'),('b','mS'),('l','mE'),('r','mW'),('c','nw'),('c','ne'),('c','sw'),('c','se')]),
 'a7': dict(nodes=dict(c=(780,520,340), l=(430,430,230), r=(1150,500,250), b=(760,770,190), t=(770,290,180), mE=(45,390,65), mW=(1500,500,65), mS=(750,985,60),
                       nw=(500,330,150), ne=(1050,330,170), sw=(480,640,200), se=(1080,680,200)),
            segs=[('c','l'),('c','r'),('c','b'),('c','t'),('l','mE'),('r','mW'),('b','mS'),('c','nw'),('c','ne'),('c','sw'),('c','se')]),
 'a8': dict(scale=0.058, nodes=dict(mN=(440,70,115), n1=(440,300,120), c=(480,600,135), m=(760,680,130), h=(910,560,115), w1=(1200,660,120), mW=(1500,640,115)),
            segs=[('mN','n1'),('n1','c'),('c','m'),('m','h'),('m','w1'),('w1','mW')]),
 'a9': dict(nodes=dict(c=(850,520,290), l=(460,500,200), t=(850,270,180), r=(1200,430,200), b=(780,760,170), mW=(1500,430,65), mS=(740,985,60), sw=(520,690,150), se=(1060,700,170)),
            segs=[('c','l'),('c','t'),('c','r'),('c','b'),('r','mW'),('b','mS'),('c','sw'),('c','se')]),
 'a10': dict(nodes=dict(c=(705,400,330), l=(730,600,280), r=(1150,450,200), b=(690,780,160), mW=(1490,370,90), mS=(680,985,85), w=(440,560,190)),
             segs=[('c','l'),('c','r'),('c','b'),('r','mW'),('b','mS'),('c','w')]),
}

ART_SCALE = {}
def art_to_m(aid, px, py):
    s = ART_SCALE[aid]
    return (-(px - ART_CX) * s, -(py - ART_CY) * s * ART_SQUASH)
for _aid, _sk in ART.items():
    old = SKELETON[_aid]['nodes'].values(); new = _sk['nodes'].values()
    ow = max(x + r for x, z, r in old) - min(x - r for x, z, r in old)
    nw = max(x + r for x, y, r in new) - min(x - r for x, y, r in new)
    ART_SCALE[_aid] = _sk.get('scale', ow / nw)  # 細い谷（崩れ谷）は、絵の谷幅のままだと歩けない幅になるので、縮尺を決めて書く
    nodes = {}
    for k, (px, py, pr) in _sk['nodes'].items():
        x, z = art_to_m(_aid, px, py)
        nodes[k] = (round(x, 2), round(z, 2), round(pr * ART_SCALE[_aid], 2))
    SKELETON[_aid] = dict(size=SKELETON[_aid]['size'], nodes=nodes, segs=_sk['segs'], noise=SKELETON[_aid]['noise'] * 0.6, art=ART_FILES[_aid])

GRID_M = 0.5        # 形を作る時のます目（m）
RESAMPLE_M = 1.6    # 外周の点の間隔（m）
EXIT_IN = 2.0       # 出口（入ると移る円の中心）を、口の先から内側へ
DIRS = {'E': (1, 0), 'W': (-1, 0), 'N': (0, 1), 'S': (0, -1)}

def seg_dist(px, pz, ax, az, bx, bz):
    ex, ez = bx - ax, bz - az
    l2 = ex * ex + ez * ez
    t = np.clip(((px - ax) * ex + (pz - az) * ez) / l2, 0, 1) if l2 > 0 else np.zeros_like(px)
    return np.hypot(px - (ax + ex * t), pz - (az + ez * t)), t

def make_shape(aid, sk, cx, cz):
    """骨組みから外周を作る。返すのは (外周の点, 膨らみの場, ます目の原点)"""
    nodes = sk['nodes']
    xs = [x for x, z, r in nodes.values()]; zs = [z for x, z, r in nodes.values()]
    pad = max(r for _, _, r in nodes.values()) + 10
    x0, x1 = min(xs) - pad, max(xs) + pad
    z0, z1 = min(zs) - pad, max(zs) + pad
    gx = np.arange(x0, x1, GRID_M); gz = np.arange(z0, z1, GRID_M)
    X, Z = np.meshgrid(gx, gz)
    f = np.full(X.shape, -1e9)
    for a, b in sk['segs']:
        ax, az, ar = nodes[a]; bx, bz, br = nodes[b]
        d, t = seg_dist(X, Z, ax, az, bx, bz)
        f = np.maximum(f, ar + (br - ar) * t - d)
    # ゆるい起伏（14m ほどの波）と、細かな起伏（4m ほど）。口のまわりは、出口の形を崩さないように弱める
    rng = np.random.default_rng(5000 + info[aid][1])
    def wave(spacing, amp):
        n = rng.normal(size=(int(np.ceil((z1 - z0) / spacing)) + 3, int(np.ceil((x1 - x0) / spacing)) + 3))
        up = ndimage.zoom(n, spacing / GRID_M, order=3)[:X.shape[0], :X.shape[1]]
        return up / (up.std() + 1e-9) * amp
    noise = wave(14, sk['noise']) + wave(4, sk['noise'] * 0.35)
    calm = np.ones_like(f)
    for k, (mx, mz, mr) in nodes.items():
        if k.startswith('m'):
            calm = np.minimum(calm, np.clip((np.hypot(X - mx, Z - mz) - mr) / 10, 0, 1))
    field = ndimage.gaussian_filter(f + noise * calm, 1.5 / GRID_M)
    cs = measure.find_contours(field, 0.0)
    c = max(cs, key=len)
    pts = np.column_stack([x0 + c[:, 1] * GRID_M, z0 + c[:, 0] * GRID_M])
    # 間隔をそろえる
    seg = np.hypot(*np.diff(pts, axis=0).T)
    s = np.concatenate([[0], np.cumsum(seg)])
    L = s[-1]
    k = max(12, int(L / RESAMPLE_M))
    u = np.linspace(0, L, k, endpoint=False)
    rs = np.column_stack([np.interp(u, s, pts[:, 0]), np.interp(u, s, pts[:, 1])])
    # 向き: x → z の向きに回る（面積が正）
    area2 = np.sum(rs[:, 0] * np.roll(rs[:, 1], -1) - np.roll(rs[:, 0], -1) * rs[:, 1])
    if area2 < 0: rs = rs[::-1]
    return rs, field, (x0, z0)

def field_at(field, origin, x, z):
    x0, z0 = origin
    return ndimage.map_coordinates(field, [[(z - z0) / GRID_M], [(x - x0) / GRID_M]], order=1, mode='nearest')[0]

def inside_poly(poly, x, z):
    c = False
    n = len(poly)
    for i in range(n):
        xi, zi = poly[i]; xj, zj = poly[i - 1]
        if (zi > z) != (zj > z) and x < (xj - xi) * (z - zi) / (zj - zi) + xi: c = not c
    return c

def wall_dist(poly, x, z):
    """外周までの距離（中なら正）"""
    a = poly; b = np.roll(poly, -1, axis=0)
    ex, ez = b[:, 0] - a[:, 0], b[:, 1] - a[:, 1]
    t = np.clip(((x - a[:, 0]) * ex + (z - a[:, 1]) * ez) / (ex * ex + ez * ez), 0, 1)
    d = np.hypot(x - (a[:, 0] + ex * t), z - (a[:, 1] + ez * t)).min()
    return d if inside_poly(poly, x, z) else -d

areas = {}
shapes = {}
for aid, no, name, kind, large, grid, w, d in AREAS:
    cx, cz = center(aid)
    sk = SKELETON[aid]
    poly, fld, org = make_shape(aid, sk, 0.0, 0.0)
    poly = poly + np.array([cx, cz])
    shapes[aid] = (poly, fld, (org[0] + cx, org[1] + cz))
    ncx, ncz, _ = sk['nodes'].get('c', next(iter(sk['nodes'].values())))
    areas[aid] = dict(id=aid, no=no, name=name, kind=kind, large=large, grid=list(grid), size=sk['size'],
                      bounds=dict(minX=r1(poly[:, 0].min()), maxX=r1(poly[:, 0].max()), minZ=r1(poly[:, 1].min()), maxZ=r1(poly[:, 1].max())),
                      center=dict(x=r1(cx + ncx), z=r1(cz + ncz)),
                      shape=[[r1(x), r1(z)] for x, z in poly],
                      nav=[[r1(cx + x), r1(cz + z)] for x, z, r in sk['nodes'].values()],
                      stepUp=0.35, look=AREA_LOOK[aid], rocks=[], platforms=[], exits=[])

def mouth(aid, other):
    """aid の、other へ向かう口: 出口の位置（口の先から EXIT_IN 内側）と、外向きの向き"""
    (c0, r0), (c1, r1_) = info[aid][5], info[other][5]
    dc, dr = c1 - c0, r1_ - r0
    assert abs(dc) + abs(dr) == 1, (aid, other)
    key = 'E' if dc > 0 else 'W' if dc < 0 else 'N' if dr > 0 else 'S'
    ux, uz = DIRS[key]
    cx, cz = center(aid)
    mx, mz, mr = SKELETON[aid]['nodes']['m' + key]
    poly, fld, org = shapes[aid]
    if aid == 'a3':
        # エリア 3 の出口は、これまでの狩場と同じ位置（これまでの外周 ±40 / ±30 の 2m 内側）
        b = legacy['bounds']
        tip = (b['maxX'] if ux > 0 else b['minX'] if ux < 0 else 0.0, b['maxZ'] if uz > 0 else b['minZ'] if uz < 0 else 0.0)
        assert abs(field_at(fld, org, tip[0] - ux * 0.3, tip[1] - uz * 0.3)) < 1.5, ('a3 の口の先が、これまでの外周からずれている', key)
        return (tip[0] - ux * EXIT_IN, tip[1] - uz * EXIT_IN), (ux, uz)
    # 口の点から外へ、外周を越えるまで進む
    t = 0.0
    while field_at(fld, org, cx + mx + ux * t, cz + mz + uz * t) > 0: t += 0.05
    tip = (cx + mx + ux * t, cz + mz + uz * t)
    return (tip[0] - ux * EXIT_IN, tip[1] - uz * EXIT_IN), (ux, uz)

for a, b in EDGES:
    for src, dst in ((a, b), (b, a)):
        (x, z), _ = mouth(src, dst)
        (tx, tz), (ux, uz) = mouth(dst, src)
        nx, nz = -ux, -uz  # 行き先の口から、内向き
        yaw = math.atan2(nx, nz)
        e = dict(to=dst, x=r1(x), z=r1(z), r=EXIT_R, arrive=dict(x=r1(tx + nx * ARRIVE), z=r1(tz + nz * ARRIVE), yaw=round(yaw, 4)))
        if info[src][4] and info[dst][4]:
            e['large'] = True
            e['arriveLarge'] = dict(x=r1(tx + nx * ARRIVE_LARGE), z=r1(tz + nz * ARRIVE_LARGE), yaw=round(yaw, 4))
        areas[src]['exits'].append(e)

# 岩と段差。エリア 3 の岩は、これまでの狩場のまま（段差は、ほかのエリアと同じように作る）
areas['a3']['rocks'] = [dict(o) for o in legacy['rocks']]
# エリア 3 は岩の位置を変えられないので、着く場所の方を、岩を避けて横へずらす
def nudge(p, margin):
    horiz = abs(math.sin(p['yaw'])) > 0.5  # ±X の向きに入ってくるなら、±Z へずらす
    for off in (0, -2, 2, -4, 4, -6, 6, -8, 8):
        x, z = (p['x'], p['z'] + off) if horiz else (p['x'] + off, p['z'])
        if all(math.hypot(x - o['x'], z - o['z']) > o['r'] + margin for o in legacy['rocks']) and wall_dist(shapes['a3'][0], x, z) > margin + 1:
            p['x'], p['z'] = r1(x), r1(z)
            return
    raise SystemExit('着く場所を空けられない')
for other in areas.values():
    for e in other['exits']:
        if e['to'] == 'a3':
            nudge(e['arrive'], 2.0)
            if 'arriveLarge' in e: nudge(e['arriveLarge'], 4.5)
for o in legacy['rocks']:
    assert wall_dist(shapes['a3'][0], o['x'], o['z']) > o['r'] + 2.5, ('a3 の岩が外周に近い', o)
for p in (legacy['spawn'], legacy['monsterSpawn']):
    assert wall_dist(shapes['a3'][0], p['x'], p['z']) > 4, ('a3 の出発地点が外周に近い', p)

# 登攀の棚を置くエリアと、棚の高さ（v0.44.0。設計の relative_rise_m）
CLIMB_SHELVES = {'a4': 3.0, 'a9': 3.0}
# 目印の立ち岩（v0.48.0。#19 の 04 の 3 章「各エリアは少なくとも一つ、入口から見える固有の目印を持つ」と、a4「割れた立ち岩が分岐の目印」・
# a7「高い岩柱で位置を読む」）。依頼 10 の立ち岩の図 R-16（これまで使っていなかった）を、当たりの円柱として置く。
# a4 は 2 つの丘をつなぐくびれ（骨組みの m）の真ん中に、割れた 2 本。a7 は外周寄りに 2 本の高い柱
LANDMARK_ART = 'R-16'
# 低い岩棚（v0.49.0。#19 の H07 の低棚と、04 のエリアの表の a4「縁に低棚」・a10「周囲を囲む低い棚」）。設計の高さの候補 0.8〜1.2m の中の 1.1m
# （Kari の仮の値。歩いて出ると降下になる高さ: src/game/player.ts の DROP_MIN）。外周寄りの低い段を低い岩棚にし、a10 はもう 1 つ足す。
# 縁のうち、前に 2.5m の地面があり、岩にかからない辺に、乗り越える帯（vaults）を置く
LOW_LEDGE_H = 1.1
LOW_LEDGES = {'a4': 1, 'a10': 2}
VAULT_FACE = 1.0   # 帯の真ん中から縁の面まで（faceDist）
VAULT_REACH = 0.9  # src/game/world.ts と同じ
VAULT_IN = 0.6     # src/game/player.ts と同じ

def keep_zones(aid, a):
    cx, cz = a['center']['x'], a['center']['z']
    keep = [(e['x'], e['z'], 11.0) for e in a['exits']] + [(cx, cz, 9.0)]
    if aid == 'a5':
        # 設定図（v0.120.0）: 沢の窪み（骨組みの h。釣りの池 field_gathering.json の pond を置く所）は空けておく
        hx_, hz_, _ = SKELETON['a5']['nodes']['h']; ax_, az_ = center(aid)
        keep.append((ax_ + hx_, az_ + hz_, 8.0))
    if aid == 'a10':
        # 設定図（v0.120.0）: 窪地の奥の、輪の跡の付いた寝床（巣）は空けておく（段・棚・岩を置かない）
        nx_, nz_ = art_to_m('a10', 700, 320); ax_, az_ = center(aid)
        keep.append((ax_ + nx_, az_ + nz_, 9.0))
    for other in areas.values():
        for e in other['exits']:
            if e['to'] == aid:
                keep.append((e['arrive']['x'], e['arrive']['z'], 6.0))
                if 'arriveLarge' in e: keep.append((e['arriveLarge']['x'], e['arriveLarge']['z'], 9.0))
    return keep

def near_arm(aid, x, z, pad):
    """口へ向かう骨組みの線（出口への通り道）に近い"""
    cx, cz = center(aid)
    nodes = SKELETON[aid]['nodes']
    for a_, b_ in SKELETON[aid]['segs']:
        if not (a_.startswith('m') or b_.startswith('m')): continue
        ax, az, _ = nodes[a_]; bx, bz, _ = nodes[b_]
        d, _t = seg_dist(np.array(x - cx), np.array(z - cz), ax, az, bx, bz)
        if float(d) < pad: return True
    return False

for aid, a in areas.items():
    if aid == 'camp':
        continue
    rnd = random.Random(1000 + a['no'])
    poly = shapes[aid][0]
    b = a['bounds']
    keep = keep_zones(aid, a)
    area_m2 = abs(np.sum(poly[:, 0] * np.roll(poly[:, 1], -1) - np.roll(poly[:, 0], -1) * poly[:, 1])) / 2
    if aid == 'a9':
        # 設定図（v0.120.0）: 原の西寄り（絵の左 = +X）に立つ、穴の多い大きな岩。当たりは円柱 1 つ
        hx, hz = art_to_m('a9', 600, 470); cxa, cza = center(aid)
        a['rocks'].append(dict(x=r1(cxa + hx), z=r1(cza + hz), r=3.6, h=4.2))
        assert wall_dist(poly, cxa + hx, cza + hz) > 3.6 + 4, 'a9 の穴の岩の脇が狭い'
    if aid != 'a3':
        n = max(4, int(area_m2 / 520)) + (3 if a['kind'] == 'path' else 0)
        tries = 0
        while len(a['rocks']) < n and tries < 2000:
            tries += 1
            r = (1.0 + rnd.random() * 1.2) if a['size'] == 'narrow' else (1.4 + rnd.random() * 1.5)
            x = b['minX'] + rnd.random() * (b['maxX'] - b['minX'])
            z = b['minZ'] + rnd.random() * (b['maxZ'] - b['minZ'])
            if wall_dist(poly, x, z) < r + 3.0: continue
            if any(math.hypot(x - kx, z - kz) < kr + r for kx, kz, kr in keep): continue
            if any(math.hypot(x - o['x'], z - o['z']) < r + o['r'] + 5.5 for o in a['rocks']): continue
            if near_arm(aid, x, z, r + 3.5): continue
            a['rocks'].append(dict(x=r1(x), z=r1(z), r=r1(r), h=r1(r * (1.1 + rnd.random() * 0.5))))
    # 低い段を 1 つ（狩りのエリアと巣。外周の近くの、出口から離れた所）
    if a['kind'] in ('hunt', 'nest'):
        for k in range(4000):
            shrink = 1 - 0.4 * k / 4000  # 置けない時は、少しずつ小さくする
            pw, pd = (12 + rnd.random() * 6) * shrink, (9 + rnd.random() * 5) * shrink
            x0 = b['minX'] + rnd.random() * (b['maxX'] - b['minX'] - pw)
            z0 = b['minZ'] + rnd.random() * (b['maxZ'] - b['minZ'] - pd)
            corners = [(x0, z0), (x0 + pw, z0), (x0, z0 + pd), (x0 + pw, z0 + pd)]
            if any(wall_dist(poly, x, z) < 1.5 for x, z in corners): continue
            mx, mz = x0 + pw / 2, z0 + pd / 2
            # 外周の近く（どこかの角が外周から 6m 以内）で、出口・中心・着く場所から離れる
            if min(wall_dist(poly, x, z) for x, z in corners) > 6: continue
            if any(math.hypot(mx - kx, mz - kz) < kr + max(pw, pd) / 2 + 2 for kx, kz, kr in keep): continue
            if near_arm(aid, mx, mz, max(pw, pd) / 2 + 3): continue
            plat = dict(minX=r1(x0), maxX=r1(x0 + pw), minZ=r1(z0), maxZ=r1(z0 + pd), h=0.3)
            # エリア 3 の岩（これまでの狩場のまま）は、動かさない。重なる所には置かない
            if aid == 'a3' and any(plat['minX'] - o['r'] - 1 < o['x'] < plat['maxX'] + o['r'] + 1 and plat['minZ'] - o['r'] - 1 < o['z'] < plat['maxZ'] + o['r'] + 1 for o in a['rocks']): continue
            a['platforms'].append(plat)
            a['rocks'] = [o for o in a['rocks'] if not (plat['minX'] - o['r'] - 1 < o['x'] < plat['maxX'] + o['r'] + 1 and plat['minZ'] - o['r'] - 1 < o['z'] < plat['maxZ'] + o['r'] + 1)]
            break
        else:
            print(f'{aid}: 段を置ける所が無い（段なし）')
    # 低い岩棚（v0.49.0）: いま置いた外周寄りの低い段を高くし、a10 は、最初の棚からいちばん離れた外周寄りの所に、もう 1 つ
    if aid in LOW_LEDGES:
        assert a['platforms'] and a['platforms'][-1]['h'] == 0.3, f'{aid}: 低い岩棚にする段が無い'
        a['platforms'][-1]['h'] = LOW_LEDGE_H
        ledges = [a['platforms'][-1]]
        while len(ledges) < LOW_LEDGES[aid]:
            best = None
            for pw, pd in ((12.0, 7.0), (7.0, 12.0), (10.0, 6.0), (6.0, 10.0)):  # 設定図の形で置けない時は、少し小さい棚も（v0.120.0）
                if best is not None and pw < 12 and pd < 12: break
                for x0 in np.arange(b['minX'], b['maxX'] - pw, 1.0):
                    for z0 in np.arange(b['minZ'], b['maxZ'] - pd, 1.0):
                        x0, z0 = float(x0), float(z0)
                        corners = [(x0, z0), (x0 + pw, z0), (x0, z0 + pd), (x0 + pw, z0 + pd)]
                        wd = [wall_dist(poly, x, z) for x, z in corners]
                        if min(wd) < 1.5 or min(wd) > 5: continue
                        mx, mz = x0 + pw / 2, z0 + pd / 2
                        if any(math.hypot(mx - kx, mz - kz) < kr + max(pw, pd) / 2 + 2 for kx, kz, kr in keep): continue
                        if near_arm(aid, mx, mz, max(pw, pd) / 2 + 3): continue
                        if any(x0 - o['r'] - 1 < o['x'] < x0 + pw + o['r'] + 1 and z0 - o['r'] - 1 < o['z'] < z0 + pd + o['r'] + 1 for o in a['rocks']): continue
                        if any(x0 - 4 < q['maxX'] and q['minX'] < x0 + pw + 4 and z0 - 4 < q['maxZ'] and q['minZ'] < z0 + pd + 4 for q in a['platforms']): continue
                        apart = min(math.hypot(mx - (q['minX'] + q['maxX']) / 2, mz - (q['minZ'] + q['maxZ']) / 2) for q in ledges)
                        score = apart - 0.5 * min(wd)
                        if best is None or score > best[0]:
                            best = (score, dict(minX=r1(x0), maxX=r1(x0 + pw), minZ=r1(z0), maxZ=r1(z0 + pd), h=LOW_LEDGE_H))
            assert best, f'{aid}: 低い岩棚をもう 1 つ置ける所が無い'
            a['platforms'].append(best[1])
            ledges.append(best[1])
    # 登攀の棚（v0.44.0。#19 の H07・F02 の最初の一切れ。ChatGPT の field_blueprints の a4_climb_01・a9_climb_01: 3m 上の採取棚へ、壁を登る）。
    # 外周に寄せた 9 × 6m の棚（高さ 3m）。エリアの中心を向いた辺が登れる壁で、その前（1.2m）が登り口。乱数は使わず、ます目を順に調べて、いちばん良い所
    if aid in CLIMB_SHELVES:
        cx, cz = a['center']['x'], a['center']['z']
        best = None
        for pw, pd in ((9.0, 6.0), (6.0, 9.0)):
            for x0 in np.arange(b['minX'], b['maxX'] - pw, 1.0):
                for z0 in np.arange(b['minZ'], b['maxZ'] - pd, 1.0):
                    x0, z0 = float(x0), float(z0)
                    corners = [(x0, z0), (x0 + pw, z0), (x0, z0 + pd), (x0 + pw, z0 + pd)]
                    wd = [wall_dist(poly, x, z) for x, z in corners]
                    if min(wd) < 0.8 or min(wd) > 4: continue
                    mx, mz = x0 + pw / 2, z0 + pd / 2
                    if any(math.hypot(mx - kx, mz - kz) < kr + max(pw, pd) / 2 + 2 for kx, kz, kr in keep): continue
                    if near_arm(aid, mx, mz, max(pw, pd) / 2 + 2): continue
                    if any(x0 - o['r'] - 1 < o['x'] < x0 + pw + o['r'] + 1 and z0 - o['r'] - 1 < o['z'] < z0 + pd + o['r'] + 1 for o in a['rocks']): continue
                    if any(x0 - 2 < q['maxX'] and q['minX'] < x0 + pw + 2 and z0 - 2 < q['maxZ'] and q['minZ'] < z0 + pd + 2 for q in a['platforms']): continue
                    # 中心を向いた辺（外向きの向きが、中心への向きにいちばん近い辺）
                    sides = [((x0, mz), (-1.0, 0.0)), ((x0 + pw, mz), (1.0, 0.0)), ((mx, z0), (0.0, -1.0)), ((mx, z0 + pd), (0.0, 1.0))]
                    tx, tz = cx - mx, cz - mz
                    (fx_, fz_), (nx_, nz_) = max(sides, key=lambda s_: s_[1][0] * tx + s_[1][1] * tz)
                    bx, bz = fx_ + nx_ * 1.2, fz_ + nz_ * 1.2
                    if wall_dist(poly, bx, bz) < 2.5: continue
                    if any(math.hypot(bx - o['x'], bz - o['z']) < o['r'] + 1.5 for o in a['rocks']): continue
                    # 登る壁の両脇の角も、外周から離す（壁の前を歩いて回り込める）
                    score = min(wd) + 0.02 * math.hypot(bx - cx, bz - cz)
                    if best is None or score < best[0]:
                        best = (score, dict(minX=r1(x0), maxX=r1(x0 + pw), minZ=r1(z0), maxZ=r1(z0 + pd), h=CLIMB_SHELVES[aid]), (fx_, fz_), (nx_, nz_), (bx, bz))
        assert best, f'{aid}: 登攀の棚を置ける所が無い'
        _, shelf, (fx_, fz_), (nx_, nz_), (bx, bz) = best
        a['platforms'].append(shelf)
        a['climbs'] = [dict(id=f'{aid}_climb_01', x=r1(bx), z=r1(bz), yaw=round(math.atan2(-nx_, -nz_), 4), width=2.4, faceDist=1.2, top=shelf['h'],
                            exit=dict(x=r1(fx_ - nx_ * 1.6), z=r1(fz_ - nz_ * 1.6)))]
    # 目印の立ち岩（v0.48.0）: 岩の並びの最後に足す（これまでの岩の見た目の選び方を変えない）
    def free_for_landmark(x, z, r):
        if wall_dist(poly, x, z) < r + 2.5: return False
        if any(math.hypot(x - kx, z - kz) < kr + r for kx, kz, kr in keep): return False
        if any(math.hypot(x - o['x'], z - o['z']) < r + o['r'] + 3 for o in a['rocks']): return False
        if any(q['minX'] - r - 2.5 < x < q['maxX'] + r + 2.5 and q['minZ'] - r - 2.5 < z < q['maxZ'] + r + 2.5 for q in a['platforms']): return False
        if any(math.hypot(x - c['x'], z - c['z']) < r + 4 for c in a.get('climbs', [])): return False
        return True
    if aid == 'a4':
        # くびれの真ん中に、割れた 2 本（間は 0.5m。両脇は大型が通れる幅を残す）
        cx_, cz_ = center(aid)
        mx_, mz_, _r = SKELETON['a4']['nodes']['m']
        ax_, az_, _ = SKELETON['a4']['nodes']['a']; bx_, bz_, _ = SKELETON['a4']['nodes']['b']
        ux_, uz_ = (bx_ - ax_), (bz_ - az_); ul = math.hypot(ux_, uz_); ux_, uz_ = ux_ / ul, uz_ / ul
        placed = []
        for k in (-1, 1):
            # 2 本は、くびれの向き（a → b）に沿って並ぶ（横に並べると通り道を塞ぐ）
            x, z = cx_ + mx_ + ux_ * k * 1.45, cz_ + mz_ + uz_ * k * 1.45
            placed.append(dict(x=r1(x), z=r1(z), r=1.2, h=6.2, art=LANDMARK_ART))
        for o in placed:
            assert wall_dist(poly, o['x'], o['z']) > o['r'] + 4.5, ('a4 の立ち岩の脇が狭い', o, wall_dist(poly, o['x'], o['z']))
        a['rocks'] += placed
    if aid == 'a7':
        # 外周から 7〜12m の所に 2 本（互いにいちばん離れる 2 点。ます目を順に調べる）
        cands = []
        for x in np.arange(b['minX'], b['maxX'], 2.0):
            for z in np.arange(b['minZ'], b['maxZ'], 2.0):
                x, z = float(x), float(z)
                wd_ = wall_dist(poly, x, z)
                if 7 <= wd_ <= 12 and free_for_landmark(x, z, 1.5) and not near_arm(aid, x, z, 6): cands.append((x, z))
        assert len(cands) >= 2, 'a7 の岩柱を置ける所が無い'
        # 設定図（v0.120.0）: 2 本は、絵の左上（北西の縁 = +X・+Z）の岩柱の所へ、いちばん近い置ける所。2 本の間は 5m 以上
        cxa, cza = center(aid)
        goals = [(cxa + gx, cza + gz) for gx, gz in (art_to_m('a7', 280, 175), art_to_m('a7', 410, 165))]
        p_ = min(cands, key=lambda c_: math.hypot(c_[0] - goals[0][0], c_[1] - goals[0][1]))
        q_ = min((c_ for c_ in cands if math.hypot(c_[0] - p_[0], c_[1] - p_[1]) >= 5), key=lambda c_: math.hypot(c_[0] - goals[1][0], c_[1] - goals[1][1]))
        best_pair = (p_, q_)
        a['rocks'] += [dict(x=r1(x), z=r1(z), r=1.5, h=8.0, art=LANDMARK_ART) for x, z in best_pair]
    # 乗り越える帯（v0.49.0）: 低い岩棚の辺ごとに、角から 1m を除いた幅。前に 2.5m の地面があり、帯・縁の前・立つ所が岩にかからない辺だけ
    vaults = []
    for q in a['platforms']:
        if q['h'] != LOW_LEDGE_H: continue
        qx, qz = (q['minX'] + q['maxX']) / 2, (q['minZ'] + q['maxZ']) / 2
        for (mx, mz), (nx_, nz_), length in (((q['minX'], qz), (-1.0, 0.0), q['maxZ'] - q['minZ']), ((q['maxX'], qz), (1.0, 0.0), q['maxZ'] - q['minZ']),
                                            ((qx, q['minZ']), (0.0, -1.0), q['maxX'] - q['minX']), ((qx, q['maxZ']), (0.0, 1.0), q['maxX'] - q['minX'])):
            width = length - 2.0
            if width < 3: continue
            tx, tz = nz_, -nx_  # 縁に沿った向き
            ok = True
            for k in (-0.5, 0.0, 0.5):
                sx, sz = mx + tx * width * k, mz + tz * width * k
                pts = [(sx + nx_ * d, sz + nz_ * d) for d in (VAULT_FACE - VAULT_REACH, 0.2, VAULT_FACE, 2.5)]
                if any(wall_dist(poly, x, z) < 1.0 for x, z in pts): ok = False
                if wall_dist(poly, sx - nx_ * VAULT_IN, sz - nz_ * VAULT_IN) < 0.8: ok = False
                for x, z in pts[:3] + [(sx - nx_ * VAULT_IN, sz - nz_ * VAULT_IN)]:
                    if any(math.hypot(x - o['x'], z - o['z']) < o['r'] + 0.8 for o in a['rocks']): ok = False
                    if any(o is not q and o['minX'] - 0.5 < x < o['maxX'] + 0.5 and o['minZ'] - 0.5 < z < o['maxZ'] + 0.5 for o in a['platforms']): ok = False
            if not ok: continue
            vaults.append(dict(id=f'{aid}_vault_{len(vaults) + 1:02d}', x=r1(mx + nx_ * VAULT_FACE), z=r1(mz + nz_ * VAULT_FACE),
                               yaw=round(math.atan2(-nx_, -nz_), 4) + 0.0, width=r1(width), faceDist=VAULT_FACE, top=LOW_LEDGE_H))
    if aid in LOW_LEDGES:
        assert vaults, f'{aid}: 低い岩棚に乗り越える帯が無い'
        a['vaults'] = vaults

# ---- 高低差（v0.46.0。#19 の F02 の一切れ。ChatGPT の field_blueprints の height_band_m）----
# 設計の高さの帯は「エリアの中の地形の幅」（ポータルをまたいで続く座標ではない）。各エリアの床は 0 のまま、外周に近いほど上がる「盆」の形にする。
# 出口・着く所・中心（戦う床）・段と登り口のまわりは平ら（0）に残し、ほかは、ゆるい起伏で上がる。坂は 28° まで（歩いて上がれる）。
# エリア 3 は、これまでの狩場のまま平ら（設計も 0〜0.6m）。値は m、データは cm の整数の格子（2m おき）
RELIEF_BAND = {'camp': 1.0, 'a1': 3.0, 'a2': 2.0, 'a4': 3.0, 'a5': 3.0, 'a6': 3.0, 'a7': 3.0, 'a8': 4.0, 'a9': 3.0, 'a10': 2.0}
RELIEF_STEP = 2.0
RELIEF_SLOPE = math.tan(math.radians(28))

def sstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)

def relief_of(aid, a):
    band = RELIEF_BAND.get(aid)
    if not band: return None
    poly = shapes[aid][0]; b = a['bounds']
    x0, z0 = math.floor(b['minX'] - 4), math.floor(b['minZ'] - 4)
    nx = int(math.ceil((b['maxX'] + 4 - x0) / RELIEF_STEP)) + 1
    nz = int(math.ceil((b['maxZ'] + 4 - z0) / RELIEF_STEP)) + 1
    xs, zs = x0 + np.arange(nx) * RELIEF_STEP, z0 + np.arange(nz) * RELIEF_STEP
    X, Z = np.meshgrid(xs, zs)
    wd = np.array([[wall_dist(poly, float(x), float(z)) for x in xs] for z in zs])
    F = float(np.clip(0.8 * wd.max(), 5, 20))
    rise = min(band, 0.3 * F)
    base = rise * (1 - sstep(0, F, np.maximum(wd, 0)))
    # ゆるい起伏（エリアごとに決まった位相。40m ほどの波）: 外周の高さを、場所によって 55〜100% に
    rnd = random.Random(7000 + a['no'])
    p1, p2, p3 = rnd.random() * 6.3, rnd.random() * 6.3, rnd.random() * 6.3
    n = 0.5 + 0.25 * np.sin(X / 23 + p1) * np.cos(Z / 29 + p2) + 0.25 * np.sin((X + Z) / 37 + p3)
    h = base * (0.55 + 0.45 * np.clip(n, 0, 1))
    # 平らに残す所: 出口・着く所・中心・段と登り口（r0 の内は 0、r1 で元の高さ）
    mask = np.ones_like(h)
    def flat_pt(px, pz, r0, r1):
        nonlocal mask
        mask = mask * sstep(r0, r1, np.hypot(X - px, Z - pz))
    for e in a['exits']: flat_pt(e['x'], e['z'], 6, 14)
    for other in areas.values():
        for e in other['exits']:
            if e['to'] != aid: continue
            flat_pt(e['arrive']['x'], e['arrive']['z'], 4, 10)
            if 'arriveLarge' in e: flat_pt(e['arriveLarge']['x'], e['arriveLarge']['z'], 5, 11)
    flat_pt(a['center']['x'], a['center']['z'], 8, 16)
    for q in a['platforms']:
        dx = np.maximum(np.maximum(q['minX'] - X, X - q['maxX']), 0); dz = np.maximum(np.maximum(q['minZ'] - Z, Z - q['maxZ']), 0)
        mask = mask * sstep(2.5, 8, np.hypot(dx, dz))
    for c in a.get('climbs', []): flat_pt(c['x'], c['z'], 3, 8)
    for v in a.get('vaults', []): flat_pt(v['x'], v['z'], 3, 8)
    if aid == 'camp': flat_pt(ccx_ - 9, ccz_ + 4, 5, 10)
    # 大型が戦う床（設計の combat_core: 中心 uv [0.5, 0.52]、半径 uv [0.29, 0.28]、坂 6° まで）は平ら
    if a['large']:
        ucx, ucz = b['minX'] + 0.5 * (b['maxX'] - b['minX']), b['minZ'] + 0.52 * (b['maxZ'] - b['minZ'])
        rx, rz = 0.29 * (b['maxX'] - b['minX']), 0.28 * (b['maxZ'] - b['minZ'])
        mask = mask * sstep(1.0, 1.35, np.hypot((X - ucx) / rx, (Z - ucz) / rz))
    h = h * mask
    # 坂を 28° までに抑える（低い所から測って、それより高い所を削る）
    pad = lambda m_: np.pad(m_, 1, mode='edge')
    for _ in range(400):
        P = pad(h)
        lim = h.copy()
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                if di == 0 and dj == 0: continue
                nb = P[1 + dj:1 + dj + nz, 1 + di:1 + di + nx]
                lim = np.minimum(lim, nb + RELIEF_SLOPE * RELIEF_STEP * math.hypot(di, dj))
        if np.allclose(lim, h): break
        h = lim
    hc = np.round(h * 100).astype(int)
    return dict(x0=x0, z0=z0, step=RELIEF_STEP, nx=nx, nz=nz, h=[int(v) for v in hc.ravel()])

ccx_, ccz_ = center('camp')
for aid, a in areas.items():
    r = relief_of(aid, a)
    if r: a['relief'] = r

ccx, ccz = center('camp')
field = dict(
    schemaVersion=1, id='field.basin', name='風礫盆地',
    note='フィールド = エリアに分かれた狩場（D-066）。野営地と 10 エリア。座標は 1 つの空間で、エリアを 240m おきに離して置いてある（別のエリアの相手とは、距離が遠いので関わらない）。exits へ入ると、行き先のエリアの arrive へ移る。large の付いた出口は、大型モンスターも通る（arriveLarge）。エリアは自然な形（v0.20.0。shape = 歩ける範囲の外周、nav = 道しるべ、center = 中心。骨組みのまわりの膨らみから作る）。エリア 3 の岩と出口は、maps/basin_training.json と同じ位置。v0.120.0 から、野営地とエリア 1・2・4〜10 の形は、利用者の設定図（art-source/env/basin_areas/。上 = 北・左 = +X の斜め見下ろしの絵）の上で決めた骨組みから作る（docs/spec.md の 54 章）。エリア 3 は、これまでの狩場と同じ形のまま。岩・段差の多くは、これまでどおり種から置く（目印の岩柱・穴の岩・沢の窪み・巣の寝床の位置は、設定図から）。',
    legacyMapId=legacy['id'], legacyAreaId='a3',
    start=dict(areaId='camp', x=r1(ccx - 4), z=r1(ccz), yaw=round(math.pi / 2, 4)),
    camp=dict(x=r1(ccx - 9), z=r1(ccz + 4), r=3.5),
    timeLimitScale=2,
    roam=dict(note='大型の移動と休息。stayTicks の間エリアに居て、次のエリアへ出ていく。出ていく速さ leaveSpeed（弱っていれば limpLeaveSpeed。m/s）は、狩人が走っても追いつけない速さ（v0.20.0）。体力が limpHpRatio 以下になると、巣（nest）へ向かい、sleepTicks の間眠って、体力を sleepHealCap まで戻す。攻撃されると起きる。机上の値',
              stayTicks=[5400, 9000], leaveSpeed=9.0, limpLeaveSpeed=7.6, leaveTurnScale=4, limpSpeedScale=0.7, limpHpRatio=0.25, sleepTicks=3600, sleepHealPerSec=0.004, sleepHealCap=0.4, wakeStayTicks=1800, wanderSpeedScale=0.55, wanderIdleTicks=[240, 540], wanderInset=10, loseSightTicks=600),
    # 大型の巡り方。v0.75.0 で、白紙にした 11 種（v0.17.0 の 02〜12。本来の狩場が無く、ここを借りていた）を外した（利用者の指示。D-175）
    # スパインゲイル（ChatGPT の Pull Request #50）は、この盆地に住む種。巡り方はガルドロスと同じ（#50 が出力へ直に書いていたものを、ここへ移した。v0.73.0）
    routes={'monster.galdros': dict(start='a3', roam=['a3', 'a7', 'a4', 'a2'], nest='a10'),
            'monster.spinegale': dict(start='a3', roam=['a3', 'a7', 'a4', 'a2'], nest='a10'),
            # 石鎧獣グラバンツ（v0.106.0。D-210）も、この盆地に住む種。巡り方はガルドロスと同じ（ChatGPT の #62 の案のまま）
            'monster.gravants': dict(start='a3', roam=['a3', 'a7', 'a4', 'a2'], nest='a10')},
    # 幼体の群れの住みか（v0.18.0。docs/spec.md の 23 章）。v0.75.0 で、幼体 8 種を外したので、群れは無い（群れの仕組み src/game/herd.ts は残してある）
    herds=[],
    areas=[areas[a[0]] for a in AREAS],
)
def dump(o): return json.dumps(o, ensure_ascii=False)
out = ['{']
for k in ('schemaVersion', 'id', 'name', 'note', 'legacyMapId', 'legacyAreaId', 'start', 'camp', 'timeLimitScale', 'roam', 'routes'):
    out.append(f'  {json.dumps(k)}: {dump(field[k])},')
out.append('  "herds": [' + ('\n    ' + ',\n    '.join(dump(h) for h in field['herds']) + '\n  ' if field['herds'] else '') + '],')
out.append('  "areas": [')
for i, a in enumerate(field['areas']):
    out.append('    {')
    keys = [k for k in a if k not in ('rocks', 'platforms', 'exits', 'shape', 'nav', 'relief')]
    out.append('      ' + ', '.join(f'{json.dumps(k)}: {dump(a[k])}' for k in keys) + ',')
    out.append(f'      "nav": {dump(a["nav"])},')
    if 'relief' in a: out.append(f'      "relief": {dump(a["relief"])},')
    out.append(f'      "shape": {dump(a["shape"])},')
    for k in ('exits', 'rocks', 'platforms'):
        out.append(f'      {json.dumps(k)}: [' + ('\n        ' + ',\n        '.join(dump(x) for x in a[k]) + '\n      ' if a[k] else '') + ']' + (',' if k != 'platforms' else ''))
    out.append('    }' + (',' if i < len(field['areas']) - 1 else ''))
out += ['  ]', '}']
open(os.path.join(ROOT, 'fields', 'basin.json'), 'w', encoding='utf8').write('\n'.join(out) + '\n')
print('areas', len(field['areas']), 'rocks', [len(a['rocks']) for a in field['areas']], 'exits', sum(len(a['exits']) for a in field['areas']))
