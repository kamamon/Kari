"""瀑鰭獣アルヴォーダ: 原画（D 案）に合わせた絵（Kari / Claude。v0.91.0。D-198）。

色・法線・陰と粗さの絵を、計算で作る（通信なし。numpy・scipy・Pillow だけ）。
色は、原画の設定シート art-source/monster/concepts/alvoda_model_sheet.png の「配色・マテリアル」から測った値。

  plate    2048²  頭・胴・脚の鱗の図集（1 枚の鱗 = 1 こま。丸い鱗 32 種 + 腹の板 4 種）。色は明るい灰で、頂点の色を掛けて使う
  fin      1024×512  背鰭の膜（根元は青紫、真ん中は橙、縁は淡い黄。条に沿った筋）
  finblue  1024×512  尾鰭の膜（青 → 紫 → 縁は橙）
  skin     1024²  のど・下あご・貯水嚢・水かきの、細かい鱗（繰り返す）
  claw      256×512  爪（縦の筋。濃い紺）
  mouth     512²  口の中
  eye       256²  目（金色・縦長の瞳）
"""
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sculptkit import PI, Atlas, fbm, lerp, lin, normal_map, sstep, u8, unit  # noqa: E402,F401

# 原画の設定シートから測った色（sRGB 0〜255）
C_NAVY = np.array([30., 44., 76])
C_BLUE = np.array([36., 72., 128])
C_TEAL = np.array([38., 104., 110])
C_GREEN = np.array([54., 116., 92])
C_PURPLE = np.array([70., 58., 116])
C_SILVER = np.array([164., 170., 186])
C_CREAM = np.array([208., 188., 164])
C_ORANGE = np.array([222., 148., 84])
C_GOLD = np.array([246., 200., 120])
C_FINBLUE = np.array([70., 136., 208])
C_COPPER = np.array([196., 112., 66])
TINT_BASE = np.array([226., 228., 230])      # 鱗のこまの、平らな所の色（頂点の色は、これに掛ける）

ATLAS = 2048
TW = TH = 256
VW, VH = 1024, 256
PAD = 6
DORSAL_TILES = [(c * TW, r * TH, TW, TH) for r in range(4) for c in range(8)]
VENTRAL_TILES = [(c * VW, 1024 + r * VH, VW, VH) for r in range(2) for c in range(2)]
PLATES = Atlas(ATLAS, DORSAL_TILES, VENTRAL_TILES, TINT_BASE, PAD)


def scale_tile(rng):
    """丸い鱗 1 枚（前 = 上。丸い後ろの縁 = 下）。なめらかで、つやがある。後ろの縁に沿った成長線と、前から広がる細い筋"""
    v, u = np.mgrid[0:TH, 0:TW]
    t = (v + .5) / TH
    x = (u + .5) / TW * 2 - 1
    n1 = fbm(256, rng, 2.4)
    n2 = fbm(256, rng, 1.4)
    n3 = fbm(256, rng, .5)
    rho = np.hypot(x, (t - .05) * 1.05)                        # 前の真ん中からの距離
    ang = np.arctan2(x, t + .08)
    grow = (.5 + .5 * np.cos(2 * PI * (rho * 11 + .10 * n1))) * sstep(.35, .95, rho)
    ray = (.5 + .5 * np.cos(ang * 34 + 1.5 * n1)) * sstep(.25, .8, rho)
    eb = sstep(1.0, .90, np.abs(x)) * sstep(1.0, .955, t)
    dome = np.clip(1 - x * x, 0, 1) ** .5 * sstep(0, .5, t)
    H = (.0030 * dome + .00045 * grow + .00030 * ray + .0005 * n2) * eb + .004 * (eb - 1) + .00012 * n3
    # 色: 明るい灰（頂点の色で、紺・青・青緑・紫に染める）。干渉色のむら（桃 ↔ 水色）を少し
    hue = np.tanh(n1 * 1.2)[..., None]
    col = np.array([226., 228, 230]) * (1 + .05 * hue * np.array([1., -.3, -.8]))
    col = col * (1 - .10 * grow * (1 - .5 * ray))[..., None]
    col = col * (1 + .12 * sstep(.80, .97, rho))[..., None]                                   # 後ろの縁は、すれて明るい
    col = lerp(col, np.array([18., 22, 30]), (.85 * (1 - eb))[..., None])
    col = col * (.62 + .38 * sstep(0, .35, t))[..., None]
    col = col * (1 + .03 * n3)[..., None]
    occ = np.clip(1 - .6 * (1 - eb) - .35 * (1 - sstep(0, .3, t)), .2, 1)
    rough = np.clip(.36 + .10 * grow + .05 * n3 - .08 * sstep(.8, .97, rho), .15, 1)
    return H, col, occ, rough


def ventral_tile(rng):
    """腹の板 1 枚（横に長い。前 = 上）。銀がかった生成り色"""
    v, u = np.mgrid[0:VH, 0:VW]
    t = (v + .5) / VH
    x = (u + .5) / VW * 2 - 1
    n1 = fbm(1024, rng, 2.2)[:VH, :VW]
    n3 = fbm(1024, rng, .6)[:VH, :VW]
    line = .5 + .5 * np.cos(2 * PI * (t * 5 + .12 * n1))
    seg = .5 + .5 * np.cos(2 * PI * (x * 4 + .05 * n1))                                        # 横に並ぶ板の境
    eb = sstep(1.0, .97, np.abs(x)) * sstep(1.0, .93, t) * (1 - .25 * sstep(.985, 1., seg))
    H = (.0009 * line * sstep(.2, .9, t) + .0010 * n1 * .3) * eb + .004 * (eb - 1) + .0002 * n3
    col = lerp(C_CREAM, C_SILVER, (.25 + .25 * np.tanh(n1))[..., None]) * 1.08
    col = col * (1 - .12 * (1 - line) * sstep(.2, .9, t))[..., None]
    col = lerp(col, np.array([60., 70, 80]), (.7 * (1 - eb))[..., None])
    col = col * (.70 + .30 * sstep(0, .35, t))[..., None] * (1 + .03 * n3)[..., None]
    occ = np.clip(1 - .5 * (1 - eb) - .3 * (1 - sstep(0, .3, t)), .2, 1)
    rough = np.clip(.45 + .04 * n3, .2, 1)
    return H, col, occ, rough


def plate_atlas(seed=6021):
    rng = np.random.default_rng(seed)
    alb = np.zeros((ATLAS, ATLAS, 3))
    alb[:] = TINT_BASE
    nrm = np.zeros((ATLAS, ATLAS, 3), np.uint8)
    nrm[:] = (128, 128, 255)
    orm = np.zeros((ATLAS, ATLAS, 3))
    orm[:] = (255, 110, 0)
    for (x0, y0, w, h) in DORSAL_TILES:
        H, col, occ, rough = scale_tile(rng)
        alb[y0:y0 + h, x0:x0 + w] = col
        nrm[y0:y0 + h, x0:x0 + w] = normal_map(H, (.17 / TW, .19 / TH), 1.6)
        orm[y0:y0 + h, x0:x0 + w] = np.stack([occ * 255, rough * 255, np.full_like(occ, 64.)], -1)       # 鱗は、少し金属のつや
    for (x0, y0, w, h) in VENTRAL_TILES:
        H, col, occ, rough = ventral_tile(rng)
        alb[y0:y0 + h, x0:x0 + w] = col
        nrm[y0:y0 + h, x0:x0 + w] = normal_map(H, (1.4 / VW, .2 / VH), 1.3)
        orm[y0:y0 + h, x0:x0 + w] = np.stack([occ * 255, rough * 255, np.zeros_like(occ)], -1)
    return u8(alb), nrm, u8(orm.reshape(ATLAS // 2, 2, ATLAS // 2, 2, 3).mean((1, 3)))


def fin_map(kind, seed=311, W=1024, Hh=512):
    """鰭の膜。横 = 条から条へ（鰭の前 → 後ろ）、縦 = 根元（下）→ 縁（上 = 行 0）。条に沿った筋と、枝分かれする細い脈"""
    rng = np.random.default_rng(seed + (kind == 'tail'))
    v, u = np.mgrid[0:Hh, 0:W]
    h = 1 - (v + .5) / Hh                                      # 0 = 根元、1 = 縁
    x = (u + .5) / W
    n1 = fbm(1024, rng, 2.4)[:Hh, :W]
    n2 = fbm(1024, rng, 1.4)[:Hh, :W]
    n3 = fbm(1024, rng, .6)[:Hh, :W]
    vein = .5 + .5 * np.cos(2 * PI * (x * 46 + .5 * n1 + .25 * h * np.sin(x * 20)))
    vein = vein ** 3
    cross = (.5 + .5 * np.cos(2 * PI * (h * 16 + .4 * n1))) ** 4 * .5
    H = .0012 * vein + .0005 * cross + .0006 * n2
    if kind == 'sail':
        col = lerp(C_PURPLE * .9, C_COPPER, sstep(.02, .30, h)[..., None])
        col = lerp(col, C_ORANGE, sstep(.22, .55, h)[..., None])
        col = lerp(col, C_GOLD, (sstep(.55, .98, h) * (.6 + .4 * np.tanh(n1)))[..., None])
        col = lerp(col, C_FINBLUE * .8, (.30 * sstep(.6, 1.6, n2) * sstep(.5, .1, h))[..., None])
        col = col * (1 - .30 * vein * (1 - .5 * h))[..., None] * (1 - .12 * cross)[..., None]
    else:
        col = lerp(C_NAVY * 1.1, C_FINBLUE, sstep(.02, .40, h)[..., None])
        col = lerp(col, C_PURPLE * 1.25, (sstep(.35, .70, h) * (.5 + .5 * np.tanh(n1 * 1.3)))[..., None])
        col = lerp(col, C_ORANGE, sstep(.72, .98, h)[..., None])
        col = lerp(col, np.array([120., 215, 232]), (.35 * sstep(.4, 1.6, n2) * sstep(.75, .3, h))[..., None])
        col = col * (1 - .32 * vein * (1 - .4 * h))[..., None] * (1 - .12 * cross)[..., None]
    col = col * (1 + .04 * n3)[..., None]
    occ = np.clip(.85 + .15 * (1 - vein), 0, 1)
    rough = np.clip(.42 + .1 * vein + .05 * n3, .15, 1)
    return u8(col), normal_map(H, (4. / W, 1.6 / Hh), 1.2), u8(np.stack([occ * 255, rough * 255, np.zeros_like(occ)], -1))


def skin_tile(seed=771, N=1024, cells=30):
    """細かい鱗（繰り返す）。色は明るい生成りで、頂点の色を掛けて使う"""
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
    H = .0020 * dome * (.7 + .6 * rnd[cid, 0]) + .0002 * n3
    col = lerp(C_CREAM, C_SILVER, (.2 + .5 * rnd[cid, 1] + .15 * np.tanh(n1))[..., None]) * 1.1
    col = lerp(col, np.array([70., 80, 92]), (.7 * (1 - sstep(0, .12, edge)))[..., None]) * (1 + .03 * n3)[..., None]
    occ = np.clip(.55 + .45 * sstep(0, .15, edge), 0, 1)
    rough = np.clip(.50 + .04 * n3, 0, 1)
    return u8(col), normal_map(H, (.9 / N, .9 / N), 1.2, wrap=True), u8(np.stack([occ * 255, rough * 255, np.zeros_like(occ)], -1))


def claw_map(seed=55, W=256, Hh=512):
    """爪（上 = 根元、下 = 先）。濃い紺。根元は、少し明るい"""
    rng = np.random.default_rng(seed)
    v, u = np.mgrid[0:Hh, 0:W]
    t = (v + .5) / Hh
    n1 = fbm(512, rng, 2.0)[:Hh, :W]
    n3 = fbm(512, rng, .6)[:Hh, :W]
    stri = gaussian_filter(rng.normal(size=(Hh, W)), (22, .7))
    stri = stri / (stri.std() + 1e-9)
    ringl = .5 + .5 * np.cos(2 * PI * (t * 9 + .1 * n1))
    H = .0008 * stri + .0005 * ringl * sstep(.45, 0, t) + .0002 * n3
    col = lerp(lerp(np.array([118., 128, 146]), np.array([52., 62, 84]), sstep(.0, .40, t)[..., None]), np.array([14., 17, 26]), sstep(.35, .95, t)[..., None])
    col = col * (1 + .09 * stri + .04 * n3)[..., None] * (1 - .14 * (1 - ringl) * sstep(.45, 0, t))[..., None]
    occ = np.clip(.9 + .1 * stri, 0, 1)
    rough = np.clip(.34 - .12 * sstep(.3, 1, t) + .06 * n3, .12, 1)
    return u8(col), normal_map(H, (.3 / W, .4 / Hh), 1.1), u8(np.stack([occ * 255, rough * 255, np.zeros_like(occ)], -1))


def mouth_map(seed=91, N=512):
    """口の中。ぬれた肉の色（原画は、桃色から赤紫）"""
    rng = np.random.default_rng(seed)
    jj, ii = np.mgrid[0:N, 0:N]
    n1 = fbm(N, rng, 2.4)
    n2 = fbm(N, rng, 1.4)
    n3 = fbm(N, rng, .6)
    fold = .5 + .5 * np.cos(2 * PI * (jj / N * 5 + .5 * n1))
    H = .0024 * fold + .0015 * n2 + .0004 * n3
    a = np.array([226., 150, 152])
    b = np.array([160., 84, 108])
    col = lerp(b, a, (.35 + .35 * fold + .25 * np.tanh(n1))[..., None]) * (1 + .04 * n3)[..., None]
    occ = np.clip(.7 + .3 * fold, 0, 1)
    rough = np.clip(.24 + .1 * n3, .1, 1)
    return u8(col), normal_map(H, (.8 / N, .8 / N), 1.1, wrap=True), u8(np.stack([occ * 255, rough * 255, np.zeros_like(occ)], -1))


def eye_map(N=256):
    """目（金色の虹彩・縦長の瞳）"""
    rng = np.random.default_rng(12)
    jj, ii = np.mgrid[0:N, 0:N]
    x = (ii + .5) / N * 2 - 1
    y = (jj + .5) / N * 2 - 1
    r = np.hypot(x, y)
    ang = np.arctan2(y, x)
    fib = .5 + .5 * np.cos(ang * 46 + 3 * fbm(N, rng, 2.0))
    gold = lerp(np.array([250., 214, 70]), np.array([206., 132, 22]), sstep(.18, .72, r)[..., None])
    gold = gold * (.84 + .24 * fib)[..., None]
    col = lerp(gold, np.array([40., 30, 14]), sstep(.66, .8, r)[..., None])
    col = lerp(col, np.array([14., 16, 22]), sstep(.84, 1.0, r)[..., None])
    pupil = sstep(1.0, .8, np.hypot(x / .075, y / .52))
    col = lerp(col, np.array([5., 5, 6]), pupil[..., None])
    hl = np.exp(-(((x + .28) / .1) ** 2 + ((y + .34) / .08) ** 2))
    col = col + 150 * hl[..., None]
    H = .001 * (1 - r ** 2)
    orm = np.stack([np.full((N, N), 255.), np.full((N, N), 30.), np.zeros((N, N))], -1)
    return u8(col), normal_map(H, (.2 / N, .2 / N), .3), u8(orm)
