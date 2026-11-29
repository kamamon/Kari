"""砂潜蛇デルヴァス: 原画（D 案）に合わせた絵（Kari / Claude。v0.90.0。D-196）。

色・法線・陰と粗さの絵を、計算で作る（通信なし。numpy・scipy・Pillow だけ）。
色は、原画 art-source/monster/concepts/delvas_concept_d.png から測った値（明るい砂色・中の褐色・帯の茶・溝の焦げ茶）。

  plate   2048²  頭・胴・腕・指の鱗板の図集（1 枚の鱗 = 1 こま。背の鱗 24 種 + 腹の板 4 種）
  skin    1024²  のど・下あご・手のひら・まぶたの、細かい鱗（繰り返す）
  claw     256×512  爪（縦の筋）
  mouth    512²  口の中
  eye      256²  目
"""
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sculptkit import PI, Atlas, fbm, lerp, lin, normal_map, sstep, u8, unit  # noqa: E402,F401
# 原画から測った色（sRGB 0〜255）
C_LIGHT = np.array([226., 188, 136])
C_MID = np.array([196., 150, 98])
C_OCHRE = np.array([208., 152, 78])
C_BROWN = np.array([118., 80, 48])
C_DEEP = np.array([52., 35, 22])
C_CREAM = np.array([230., 206, 170])
TINT_BASE = np.array([212., 170, 118])     # 鱗板のこまの、平らな所の色（頂点の色は、これに掛ける）

# 図集の割り付け（画素）
ATLAS = 2048
TW, TH = 256, 512
VW, VH = 1024, 256
PAD = 6
DORSAL_TILES = [(c * TW, r * TH, TW, TH) for r in range(3) for c in range(8)]
VENTRAL_TILES = [(c * VW, 1536 + r * VH, VW, VH) for r in range(2) for c in range(2)]
PLATES = Atlas(ATLAS, DORSAL_TILES, VENTRAL_TILES, TINT_BASE, PAD)


# ---------------------------------------------------------------- 鱗板の図集
def scute_tile(rng):
    """背の鱗 1 枚（前 = 上。後ろの縁 = 下）。骨の板のような、でこぼこ・竜骨から外へ走る浅いうね・小さな穴・欠け"""
    v, u = np.mgrid[0:TH, 0:TW]
    t = (v + .5) / TH
    x = (u + .5) / TW * 2 - 1
    n1 = fbm(512, rng, 2.6)[:TH, :TW]
    n2 = fbm(512, rng, 1.8)[:TH, :TW]
    n3 = fbm(512, rng, .5)[:TH, :TW]
    nb = fbm(512, rng, 2.0, lo=3)[:TH, :TW]
    kx = x - rng.normal(0, .05) * (1 - t) - rng.normal(0, .03) * t
    keel = np.exp(-(kx / .07) ** 2) * sstep(.02, .35, t) * (1 + .3 * n2)
    shoulder = np.exp(-(kx / .40) ** 2) * sstep(.0, .4, t)
    eb = sstep(1.0, .86, np.abs(x))
    rb = sstep(1.0, .965, t)
    cm = np.ones_like(t)
    for _ in range(int(rng.integers(0, 3))):
        uc, wc, dc = rng.uniform(-.85, .85), rng.uniform(.04, .12), rng.uniform(.02, .06)
        cm = cm * (1 - np.exp(-((x - uc) / wc) ** 2) * sstep(1 - dc * 2.2, 1, t))
    body = eb * rb * cm
    rib = (.5 + .5 * np.cos(2 * PI * (t * rng.uniform(7, 10) + .30 * n1 + .22 * np.abs(kx)))) * sstep(.05, .35, np.abs(kx)) * sstep(1.0, .7, np.abs(x))
    H = .0052 * keel + .0030 * shoulder + .0008 * rib + .0020 * nb + .0008 * n2
    H = H * body + .006 * (body - 1)
    pit = np.zeros_like(t)
    for _ in range(60):
        px_, pt_, pr = rng.uniform(-.92, .92), rng.uniform(.08, .97), rng.uniform(.010, .030)
        pit += np.exp(-(((x - px_) / pr) ** 2 + ((t - pt_) / (pr * .5)) ** 2))
    pit = np.clip(pit, 0, 1)
    H = H - .0014 * pit + .00015 * n3
    tone = .5 + .5 * np.tanh(n1 * 1.1)
    col = lerp(C_LIGHT, C_MID, (.15 + .55 * tone)[..., None])
    col = lerp(col, C_BROWN, (.40 * sstep(.4, 1.6, n2 + .6 * n1))[..., None])                 # 茶のしみ
    col = lerp(col, C_OCHRE, (.25 * sstep(.5, 1.6, -n2))[..., None])
    col = col * (1 + .07 * np.tanh(nb) - .06 * rib)[..., None]
    col = col * (1 + .15 * keel - .08 * shoulder * (1 - keel))[..., None]                     # 竜骨はすれて明るく、両わきは少し暗い
    col = lerp(col, C_DEEP, (.55 * pit)[..., None])
    col = lerp(col, C_DEEP, (.85 * (1 - body))[..., None])
    col = col * (.72 + .28 * sstep(0, .28, t))[..., None]
    col = col * (1 + .06 * n3)[..., None]
    occ = np.clip(1 - .55 * (1 - body) - .3 * pit - .3 * (1 - sstep(0, .25, t)), .2, 1)
    rough = np.clip(.84 - .16 * keel + .05 * n3, .5, 1)
    return H, col, occ, rough


def ventral_tile(rng):
    """腹の板 1 枚（横に長い。前 = 上）"""
    v, u = np.mgrid[0:VH, 0:VW]
    t = (v + .5) / VH
    x = (u + .5) / VW * 2 - 1
    n1 = fbm(1024, rng, 2.2)[:VH, :VW]
    n3 = fbm(1024, rng, .6)[:VH, :VW]
    line = .5 + .5 * np.cos(2 * PI * (t * 5.5 + .12 * n1))
    eb = sstep(1.0, .97, np.abs(x)) * sstep(1.0, .93, t)
    H = (.0009 * line * sstep(.2, .9, t) + .0012 * n1 * .3) * eb + .004 * (eb - 1) + .0003 * n3
    col = lerp(C_CREAM, C_LIGHT, (.35 + .3 * np.tanh(n1))[..., None])
    col = col * (1 - .16 * (1 - line) * sstep(.2, .9, t))[..., None]
    col = lerp(col, C_BROWN * .8, (.7 * (1 - eb))[..., None])
    col = col * (.72 + .28 * sstep(0, .35, t))[..., None] * (1 + .04 * n3)[..., None]
    occ = np.clip(1 - .5 * (1 - eb) - .3 * (1 - sstep(0, .3, t)), .2, 1)
    rough = np.clip(.80 + .04 * n3, .5, 1)
    return H, col, occ, rough


def plate_atlas(seed=4107):
    rng = np.random.default_rng(seed)
    alb = np.zeros((ATLAS, ATLAS, 3))
    nrm = np.zeros((ATLAS, ATLAS, 3), np.uint8)
    orm = np.zeros((ATLAS, ATLAS, 3))
    for (x0, y0, w, h) in DORSAL_TILES:
        H, col, occ, rough = scute_tile(rng)
        alb[y0:y0 + h, x0:x0 + w] = col
        nrm[y0:y0 + h, x0:x0 + w] = normal_map(H, (.22 / TW, .42 / TH), 1.7)
        orm[y0:y0 + h, x0:x0 + w] = np.stack([occ * 255, rough * 255, np.zeros_like(occ)], -1)
    for (x0, y0, w, h) in VENTRAL_TILES:
        H, col, occ, rough = ventral_tile(rng)
        alb[y0:y0 + h, x0:x0 + w] = col
        nrm[y0:y0 + h, x0:x0 + w] = normal_map(H, (1.2 / VW, .36 / VH), 1.3)
        orm[y0:y0 + h, x0:x0 + w] = np.stack([occ * 255, rough * 255, np.zeros_like(occ)], -1)
    return u8(alb), nrm, u8(orm.reshape(ATLAS // 2, 2, ATLAS // 2, 2, 3).mean((1, 3)))      # 陰と粗さは、半分の大きさ


# ---------------------------------------------------------------- 小さな絵
def skin_tile(seed=771, N=1024, cells=30):
    """細かい鱗（繰り返す）。色は明るい肌色で、頂点の色を掛けて使う"""
    rng = np.random.default_rng(seed)
    g = np.stack(np.meshgrid(np.arange(cells), np.arange(cells), indexing='ij'), -1).reshape(-1, 2) + .5
    pts = (g + rng.uniform(-.38, .38, g.shape)) / cells
    allp = np.vstack([pts + [dx, dy] for dx in (-1, 0, 1) for dy in (-1, 0, 1)])
    jj, ii = np.mgrid[0:N, 0:N]
    q = np.stack([(ii.ravel() + .5) / N, (jj.ravel() + .5) / N], -1)
    d, idx = cKDTree(allp).query(q, k=2)
    edge = ((d[:, 1] - d[:, 0]) * .5).reshape(N, N) * cells
    cid = (idx[:, 0] % len(pts)).reshape(N, N)
    rnd = rng.random((len(pts), 2))
    n1 = fbm(N, rng, 2.2)
    n3 = fbm(N, rng, .5)
    dome = sstep(0, .22, edge)
    H = .0022 * dome * (.7 + .6 * rnd[cid, 0]) + .0003 * n3
    col = lerp(C_CREAM, C_LIGHT, (.3 + .5 * rnd[cid, 1] + .15 * np.tanh(n1))[..., None])
    col = lerp(col, C_BROWN * .75, (.75 * (1 - sstep(0, .12, edge)))[..., None]) * (1 + .04 * n3)[..., None]
    occ = np.clip(.55 + .45 * sstep(0, .15, edge), 0, 1)
    rough = np.clip(.82 + .04 * n3, 0, 1)
    nrm = normal_map(H, (.9 / N, .9 / N), 1.3, wrap=True)
    return u8(col), nrm, u8(np.stack([occ * 255, rough * 255, np.zeros_like(occ)], -1))


def claw_map(seed=55, W=256, Hh=512):
    """爪（上 = 根元、下 = 先）。縦の筋と、根元の輪"""
    rng = np.random.default_rng(seed)
    v, u = np.mgrid[0:Hh, 0:W]
    t = (v + .5) / Hh
    n1 = fbm(512, rng, 2.0)[:Hh, :W]
    n3 = fbm(512, rng, .6)[:Hh, :W]
    stri = fbm(512, rng, 1.0)[:1, :W].repeat(Hh, 0)
    stri = gaussian_filter(stri + .25 * n1, (9, .6))
    ringl = .5 + .5 * np.cos(2 * PI * (t * 9 + .1 * n1))
    H = .0009 * stri + .0006 * ringl * sstep(.45, 0, t) + .00025 * n3
    base = np.array([168., 142, 116])
    mid = np.array([112., 96, 82])
    tip = np.array([40., 33, 28])
    col = lerp(lerp(base, mid, sstep(.0, .45, t)[..., None]), tip, sstep(.4, .95, t)[..., None])
    col = col * (1 + .09 * stri + .04 * n3)[..., None] * (1 - .14 * (1 - ringl) * sstep(.45, 0, t))[..., None]
    occ = np.clip(.9 + .1 * stri, 0, 1)
    rough = np.clip(.5 - .15 * sstep(.3, 1, t) + .08 * n3, .2, 1)
    return u8(col), normal_map(H, (.3 / W, .4 / Hh), 1.2), u8(np.stack([occ * 255, rough * 255, np.zeros_like(occ)], -1))


def mouth_map(seed=91, N=512):
    """口の中。ぬれた肉の色（原画は、桃色）。上あごの裏の浅いひだと、まだら"""
    rng = np.random.default_rng(seed)
    jj, ii = np.mgrid[0:N, 0:N]
    n1 = fbm(N, rng, 2.4)
    n2 = fbm(N, rng, 1.4)
    n3 = fbm(N, rng, .6)
    fold = .5 + .5 * np.cos(2 * PI * (jj / N * 5 + .5 * n1))
    H = .0022 * fold + .0015 * n2 + .0004 * n3
    a = np.array([222., 140, 128])
    b = np.array([176., 92, 88])
    col = lerp(b, a, (.35 + .35 * fold + .25 * np.tanh(n1))[..., None]) * (1 + .04 * n3)[..., None]
    occ = np.clip(.7 + .3 * fold, 0, 1)
    rough = np.clip(.30 + .1 * n3, .1, 1)
    return u8(col), normal_map(H, (.8 / N, .8 / N), 1.1, wrap=True), u8(np.stack([occ * 255, rough * 255, np.zeros_like(occ)], -1))


def eye_map(N=256):
    """目（琥珀色の虹彩・縦長の瞳）"""
    rng = np.random.default_rng(12)
    jj, ii = np.mgrid[0:N, 0:N]
    x = (ii + .5) / N * 2 - 1
    y = (jj + .5) / N * 2 - 1
    r = np.hypot(x, y)
    ang = np.arctan2(y, x)
    fib = .5 + .5 * np.cos(ang * 46 + 3 * fbm(N, rng, 2.0))
    amber = lerp(np.array([226., 150, 44]), np.array([150., 78, 22]), sstep(.18, .72, r)[..., None])
    amber = amber * (.82 + .26 * fib)[..., None]
    col = lerp(amber, np.array([44., 28, 16]), sstep(.66, .8, r)[..., None])
    col = lerp(col, np.array([26., 17, 11]), sstep(.84, 1.0, r)[..., None])
    pupil = sstep(1.0, .8, np.hypot(x / .085, y / .5))
    col = lerp(col, np.array([6., 5, 5]), pupil[..., None])
    hl = np.exp(-(((x + .28) / .1) ** 2 + ((y + .34) / .08) ** 2))
    col = col + 150 * hl[..., None]
    H = .001 * (1 - r ** 2)
    orm = np.stack([np.full((N, N), 255.), np.full((N, N), 30.), np.zeros((N, N))], -1)
    return u8(col), normal_map(H, (.2 / N, .2 / N), .3), u8(orm)
