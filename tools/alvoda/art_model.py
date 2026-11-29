"""瀑鰭獣アルヴォーダ: 原画（D 案）に合わせた形（Kari / Claude。v0.91.0。D-198）。

build_alvoda.py の骨（106）と動き（41）は、そのまま使う。ここは、皮の形・細部・絵だけを作る。
原画: art-source/monster/concepts/alvoda_concept_d.png・alvoda_model_sheet.png。

  頭      鰐に似た、幅の広い長い口。大きな歯（口を閉じても、上の歯が見える）。目の上から首へ、銅色の先のとげ
  胴・尾  瓦のように重なる丸い鱗（背は紺、わきは青・青緑・紫、下は銀）と、腹の板。尾の背に小さなとげ
  背鰭    条 11 本（濃い紺。先がとがる）と、条の間の膜（根元は青紫、真ん中は橙、縁は淡い黄。縁は条の間でへこむ）
  尾鰭    条 7 本と膜（青 → 紫 → 縁は橙）
  四肢    鱗の脚・ひじのとげ・指 4 本・曲がった濃い爪・水かき
  口      上あごの裏・下あご・舌・歯。首のえら・胸の貯水嚢
"""
import sys
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator, RegularGridInterpolator

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import art_textures as T  # noqa: E402
from sculptkit import PI, Acc, base_normal, cone, curve_tube, facets, gfaces, gnormals, lerp, lin, sstep, unit  # noqa: E402
import sculptkit as K  # noqa: E402

A = T.PLATES
tint = A.tint
WHITE = np.ones(3)
UP, DN = np.array([0., 1, 0]), np.array([0., -1, 0])


def shingles(acc, *a, **k):
    return K.shingles(acc, A, *a, **k)


def shard(acc, *a, **k):
    return K.shard(acc, A, *a, **k)


def skin_tint(c):
    """細かい鱗の絵（明るい生成り）へ掛ける頂点の色"""
    return np.clip(lin(c) / lin(T.C_CREAM * 1.05), 0, 1)


def scale_colour(a, z, hue, jit):
    """鱗 1 枚の色。a = 背の正中からの角、hue = まだらの雑音（−1〜1）、jit = 明るさのむら"""
    top = sstep(1.1, .25, a)
    low = sstep(1.15, 2.05, a)
    col = lerp(T.C_BLUE, T.C_NAVY, .35 + .65 * top)
    if hue > .85:
        col = lerp(col, T.C_PURPLE, .7)
    elif hue > .25:
        col = lerp(col, T.C_TEAL, .75 * (1 - .7 * top))
    elif hue < -.8:
        col = lerp(col, T.C_GREEN, .7 * (1 - .8 * top))
    col = lerp(col, lerp(T.C_SILVER, T.C_CREAM, .35), .82 * low)
    col = lerp(col, T.C_PURPLE * .9, .35 * sstep(-3.5, -5.5, z))               # 尾の先は、青紫
    return tint(col * jit * 1.28)


# ================================================================ 胴と尾
# z, 中心の高さ, 半分の幅, 上の高さ, 下の高さ（ChatGPT の V1 の太さを保つ = 当たりの形と合う）
PROFILE = np.array([
    [-6.1, .36, .015, .025, .025], [-5.8, .47, .14, .18, .20], [-5.3, .58, .24, .30, .28], [-4.7, .70, .39, .42, .41],
    [-3.9, .83, .55, .54, .50], [-3.0, 1.0, .72, .67, .68], [-2.0, 1.2, .98, .80, .83], [-1.1, 1.35, 1.19, .92, 1.0],
    [0, 1.42, 1.34, .95, 1.06], [1.1, 1.48, 1.30, .96, 1.03], [1.8, 1.51, 1.03, .77, .78], [2.35, 1.53, .82, .60, .52],
    [2.9, 1.49, .82, .57, .33], [3.3, 1.48, .83, .52, .23]])
_prof = PchipInterpolator(PROFILE[:, 0], PROFILE[:, 1:], axis=0)
Z_FRONT, Z_TIP = 3.14, -6.06
A_D = 2.22
N_COL = 29


def body_base(s, a):
    s, a = np.broadcast_arrays(np.asarray(s, float), np.asarray(a, float))
    z = Z_FRONT - s
    yc, wx, up, dn = np.moveaxis(_prof(np.clip(z, -6.1, 3.3)), -1, 0)
    c, sn = np.cos(a), np.sin(a)
    y = yc + np.where(c >= 0, up * c, -dn * np.abs(c) ** .88)
    x = wx * np.sign(sn) * np.abs(sn) ** .94
    return np.stack([x, y, z], -1)


def body_centre(s):
    s = np.asarray(s, float)
    z = Z_FRONT - s
    return np.stack([np.zeros_like(z), _prof(np.clip(z, -6.1, 3.3))[..., 0], z], -1)


def stagger(b0, k, jit):
    """1 行おきに、半分ずらした鱗の境（瓦の並び）。両端は動かさない"""
    b = b0 + jit
    if k % 2:
        b = b + (b0[1] - b0[0]) * .5
    b[0], b[-1] = b0[0], b0[-1]
    return np.clip(b, b0[0], b0[-1])


def patch_noise(K_, N, seed, sm=(3.0, 2.0)):
    """輪 × 列の、なだらかな雑音（まだらの色）"""
    from scipy.ndimage import gaussian_filter
    n = gaussian_filter(np.random.default_rng(seed).normal(size=(K_, N + 2)), sm, mode='nearest')
    return (n - n.mean()) / (n.std() + 1e-9)


def body(ctx, rng):
    edges = [0.]
    while Z_FRONT - edges[-1] > Z_TIP + .04:
        z = Z_FRONT - edges[-1]
        _, wx, up, dn = _prof(z)
        rm = (wx + (up + dn) / 2) / 2
        edges.append(edges[-1] + float(np.clip(.135 * rm + .012, .05, .175)) * rng.uniform(.93, 1.07))
    edges = np.array(edges)
    K_ = len(edges) - 1
    zmid = Z_FRONT - (edges[:-1] + edges[1:]) / 2
    L = np.diff(edges)
    b0 = np.linspace(-A_D, A_D, N_COL + 1)
    prng = np.random.default_rng(2207)

    def patches_of(k):
        b = stagger(b0, k, prng.normal(0, .012, N_COL + 1))
        out = [(b[c], b[c + 1], 'd', .18) for c in range(N_COL) if b[c + 1] - b[c] > 1e-3]
        out.append((A_D, 2 * PI - A_D, 'v', 0))
        return out

    hue = patch_noise(K_, N_COL, 41)
    crng = np.random.default_rng(43)
    jit = crng.uniform(.78, 1.18, (K_, N_COL + 2))
    hj = crng.normal(0, .35, (K_, N_COL + 2))

    def tint_of(k, pi, kind, a):
        if kind == 'v':
            return np.clip(lin(lerp(T.C_CREAM, T.C_SILVER, .2) * 1.05) / lin(T.C_CREAM * 1.08), 0, 1) * (.92 + .08 * jit[k, pi % (N_COL + 2)])
        pi = min(pi, N_COL + 1)
        return scale_colour(abs(a), zmid[k], hue[k, pi] + hj[k, pi], jit[k, pi])

    acc = Acc()
    shingles(acc, body_base, body_centre, edges, patches_of, .085 * L, tint_of, rng, nu=4, tt=(0, .35, .7, 1.), scallop=0., round_=.50, dome=.6)
    # 背のとげ: 背鰭の前（首）と、背鰭の後ろ（尾）。銅色の先
    for k in range(K_):
        z = zmid[k]
        if 1.85 < z < 2.95 and k % 2 == 0:
            hgt = .30 + .20 * sstep(2.9, 2.0, z)
        elif -5.0 < z < -1.75 and k % 2 == 0:
            hgt = .10 + .26 * sstep(-5.0, -1.9, z)
        else:
            continue
        p = body_base((edges[k] + edges[k + 1]) / 2, 0.)
        shard(acc, p - [0, .03, 0], (0, 1, -.75), (1, 0, 0), hgt * rng.uniform(.85, 1.15), hgt * .42, hgt * .16, rng, tint(T.C_NAVY * 1.1), n=4, belly=.7,
              tip_col=tint(lerp(T.C_COPPER, T.C_GOLD, .3)))
    acc.flush(ctx, 'plate', lambda P: ctx.axial(P[:, 2]))


# ================================================================ 鰭
SAIL_H = np.array([.25, .66, 1.14, 1.56, 1.73, 1.60, 1.38, 1.11, .81, .47, .16])


def ray_curve(b, tip, bow):
    """条の曲線（根元 → 先。後ろへ反る）。t 0〜1 → 位置"""
    b, tip = np.asarray(b, float), np.asarray(tip, float)
    ctrl = (b + tip) / 2 + np.asarray(bow, float)

    def f(t):
        t = np.asarray(t, float)[..., None]
        return (1 - t) ** 2 * b + 2 * t * (1 - t) * ctrl + t ** 2 * tip
    return f


def ray_tube(acc, f, r0, r1, sides=7, steps=12):
    """条（先へ細くなる筒）。絵は爪の絵（縦の筋）"""
    t = np.linspace(0, 1, steps)
    c = f(t)
    d = unit(np.gradient(c, axis=0))
    x = unit(np.cross(d, [1., 0, 0]))
    y = np.cross(d, x)
    a = np.linspace(0, 2 * PI, sides + 1)
    r = (r0 + (r1 - r0) * t ** .8)[:, None, None]
    ring = np.cos(a)[None, :, None] * np.array([1., 0, 0]) * .8 + np.sin(a)[None, :, None] * x[:, None, :]
    P = c[:, None, :] + ring * r
    N = unit(ring)
    uv = np.stack(np.broadcast_arrays(a[None, :] / (2 * PI), t[:, None] * .7 + .02), -1)
    acc.put(P, N, uv, WHITE, gfaces(steps, sides + 1))


def membrane(acc, f0, f1, i, n, bill, nu=9, nv=14, reach=.94, dip=.17):
    """条と条の間の膜。縁は、条の間でへこむ。戻り値は、頂点ごとの u（重みに使う）"""
    u, v = np.meshgrid(np.linspace(0, 1, nu), np.linspace(0, 1, nv), indexing='ij')
    edge = reach - dip * np.sin(PI * u)
    t = v * edge
    P = f0(t) * (1 - u[..., None]) + f1(t) * u[..., None]
    P[..., 0] += bill * np.sin(PI * u) * np.sin(PI * v) ** .8
    N = gnormals(P, np.array([1., 0, 0]))
    uv = np.stack([(i + u) / n, 1 - t * .985 - .005], -1)
    acc.put(P, N, uv, WHITE, gfaces(nu, nv))
    return u.reshape(-1)


def fins(ctx, rng):
    J, rest = ctx.J, ctx.rest
    # ---- 背鰭
    rays = []
    for i in range(11):
        b = rest[J[f'fin_{i + 1:02}']] - [0, .10, 0]
        h = SAIL_H[i] * 1.48
        tip = b + [0, h + .10, -.50 - .42 * h]
        f = ray_curve(b, tip, (0, .18 * h, .20 * h))
        rays.append(f)
        acc = Acc()
        ray_tube(acc, f, .062, .010)
        acc.flush(ctx, 'claw', lambda P, i=i: ctx.fixed(f'fin_{i + 1:02}', len(P)))
    for i in range(10):
        acc = Acc()
        u = membrane(acc, rays[i], rays[i + 1], i, 10, .05 * (-1) ** i)
        P = np.concatenate(acc.P)
        j = np.zeros((len(P), 4), np.uint16)
        w = np.zeros((len(P), 4))
        j[:, 0], j[:, 1] = J[f'fin_{i + 1:02}'], J[f'fin_{i + 2:02}']
        w[:, 0], w[:, 1] = 1 - u, u
        ctx.add('fin', P, np.concatenate(acc.F), np.concatenate(acc.UV), j, w, np.concatenate(acc.C), np.concatenate(acc.N))
    # ---- 尾鰭（尾の先から、後ろと上へ開く扇）
    cb = rest[J['caudal_01']]
    crays = []
    for i, a in enumerate(np.linspace(-1.1, 1.1, 7)):
        b = cb + [0, .19 * np.sin(a), 0]
        tip = np.array([0, max(.05, 1.20 + 1.75 * np.sin(a)), -6.75 + .62 * abs(np.sin(a))])
        f = ray_curve(b, tip, (0, .10 * np.sin(a), -.16))
        crays.append(f)
        acc = Acc()
        ray_tube(acc, f, .050, .008)
        acc.flush(ctx, 'claw', lambda P, i=i: ctx.fixed(f'caudal_{i + 1:02}', len(P)))
    for i in range(6):
        acc = Acc()
        u = membrane(acc, crays[i], crays[i + 1], i, 6, .035 * (-1) ** i, dip=.13)
        P = np.concatenate(acc.P)
        j = np.zeros((len(P), 4), np.uint16)
        w = np.zeros((len(P), 4))
        j[:, 0], j[:, 1] = J[f'caudal_{i + 1:02}'], J[f'caudal_{i + 2:02}']
        w[:, 0], w[:, 1] = 1 - u, u
        ctx.add('finblue', P, np.concatenate(acc.F), np.concatenate(acc.UV), j, w, np.concatenate(acc.C), np.concatenate(acc.N))


# ================================================================ 頭
ZB, ZT = 3.05, 5.10
HS = np.array([-.06, 0, .10, .22, .36, .50, .65, .80, .91, .97, 1.0])
HW = np.array([.80, .83, .90, .88, .78, .68, .60, .56, .52, .40, .10])            # 半分の幅（上から見た輪郭）
HEQ = np.array([1.42, 1.40, 1.34, 1.31, 1.30, 1.30, 1.305, 1.31, 1.32, 1.33, 1.34])  # 唇の線の高さ
RK = np.array([0, .2, .4, .58, .72, .86, 1.0])
HUP = np.array([                                                             # 唇の線から上の高さ（行 = HS、列 = RK）
    [.60, .59, .55, .49, .42, .31, .00],
    [.66, .65, .61, .55, .47, .34, .05],
    [.65, .645, .63, .60, .50, .33, .06],
    [.62, .615, .62, .66, .52, .28, .06],
    [.52, .515, .51, .50, .42, .26, .07],
    [.43, .425, .415, .39, .33, .22, .07],
    [.37, .365, .36, .34, .29, .20, .07],
    [.34, .34, .335, .32, .27, .19, .07],
    [.33, .335, .33, .31, .26, .18, .07],
    [.26, .26, .255, .24, .20, .14, .06],
    [.07, .07, .068, .065, .06, .05, .035]])
JS = np.array([.06, .14, .24, .36, .50, .65, .80, .92, .99])
JD = np.array([.28, .34, .34, .30, .26, .23, .21, .18, .07])                 # 下あごの深さ
_fw = PchipInterpolator(HS, HW)
_feq = PchipInterpolator(HS, HEQ)
_fjd = PchipInterpolator(JS, JD)
_SD = np.linspace(HS[0], 1, 420)
_RD = np.linspace(0, 1, 220)
_HD = PchipInterpolator(RK, PchipInterpolator(HS, HUP, axis=0)(_SD), axis=1)(_RD)
_floft = RegularGridInterpolator((_SD, _RD), _HD, bounds_error=False, fill_value=None)
EYE_R = .082


def head_w(s):
    return _fw(np.clip(s, HS[0], 1))


def head_eq(s):
    return _feq(np.clip(s, HS[0], 1))


def head_h(s, r, x, eye):
    s = np.asarray(s, float)
    r = np.abs(np.asarray(r, float))
    s, r = np.broadcast_arrays(s, r)
    h = _floft(np.stack([np.clip(s, HS[0], 1), np.clip(r, 0, 1)], -1).reshape(-1, 2)).reshape(s.shape)
    z = ZB + (ZT - ZB) * s
    ed = np.hypot(np.abs(x) - eye[0], z - eye[2])
    h = h - .055 * np.exp(-(ed / .11) ** 2)                                                    # 目のくぼみ
    h = h + .035 * np.exp(-(((np.abs(x) - .17) / .09) ** 2 + ((z - 4.86) / .13) ** 2))         # 鼻のふくらみ
    return h


def head(ctx, rng):
    J, rest = ctx.J, ctx.rest
    eye = rest[J['eye_l']]
    ax = lambda P: ctx.axial(P[:, 2])
    jaw = lambda P: ctx.fixed('jaw', len(P))
    hd = lambda P: ctx.fixed('head', len(P))
    HL = ZT - ZB
    SH_END = ZT - (ZB + HL * HS[0])

    def top(sh, a):
        sh, a = np.broadcast_arrays(np.asarray(sh, float), np.asarray(a, float))
        z = ZT - sh
        s = (z - ZB) / HL
        x = a * head_w(s)
        return np.stack([x, head_eq(s) + head_h(s, a, x, eye), z], -1)

    def top_centre(sh):
        sh = np.asarray(sh, float)
        z = ZT - sh
        return np.stack([np.zeros_like(z), head_eq((z - ZB) / HL) - .3, z], -1)

    # ---- 上面: 小さな丸い鱗（瓦の並び）。目の上と、頭頂の 2 列は、竜骨のある大きめの鱗
    edges = [.012]
    while edges[-1] < SH_END - .02:
        w = float(head_w(1 - edges[-1] / HL))
        edges.append(edges[-1] + float(np.clip(.085 * w + .018, .04, .095)) * rng.uniform(.92, 1.08))
    edges[-1] = SH_END
    edges = np.array(edges)
    K_ = len(edges) - 1
    L = np.diff(edges)
    smid = 1 - (edges[:-1] + edges[1:]) / 2 / HL
    NC = 23
    b0 = np.linspace(-1, 1, NC + 1)
    prng = np.random.default_rng(713)

    def patches_of(k):
        s = smid[k]
        w = float(head_w(s))
        b = stagger(b0, k, prng.normal(0, .012, NC + 1))
        xb = lerp(.20, .52, sstep(.50, .20, s))                                # 目の上の稜（上から見た x）
        on = sstep(.56, .46, s) * sstep(.04, .14, s)
        out = []
        for c in range(NC):
            if b[c + 1] - b[c] < 1e-3:
                continue
            am = (b[c] + b[c + 1]) / 2
            keel = .25 + 2.2 * on * np.exp(-((abs(am) * w - xb) / .06) ** 2) + .8 * np.exp(-((abs(am) * w - .15) / .05) ** 2) * sstep(.95, .6, s)
            out.append((b[c], b[c + 1], 'd', keel))
        return out

    hue = patch_noise(K_, NC, 77, (2.0, 2.0))
    crng = np.random.default_rng(79)
    jit = crng.uniform(.80, 1.16, (K_, NC + 2))

    def tint_of(k, pi, kind, a):
        pi = min(pi, NC + 1)
        col = lerp(T.C_BLUE, T.C_NAVY, sstep(.75, .2, abs(a)))
        if hue[k, pi] > .5:
            col = lerp(col, T.C_TEAL, .7)
        elif hue[k, pi] < -.7:
            col = lerp(col, T.C_PURPLE, .7)
        col = lerp(col, T.C_SILVER * .9, .40 * sstep(.84, .99, abs(a)) * sstep(.05, .25, smid[k]))       # 上唇は、少し銀がかる
        return tint(col * jit[k, pi] * 1.25)

    def vshade(P):
        ed = np.hypot(np.abs(P[..., 0]) - eye[0], P[..., 2] - eye[2])
        return 1 - .55 * sstep(.17, .06, ed)

    acc = Acc()
    shingles(acc, top, top_centre, edges, patches_of, .10 * L, tint_of, rng, nu=2, tt=(0, .5, 1.), period=None, vshade=vshade, scallop=.06, point=1.5, round_=.36, dome=.6)
    # 縁の面（上面の縁 → 上あごの裏の縁）・鼻先・後頭の縁の下
    shv = np.linspace(.012, SH_END, 90)
    rim_tile = A.dorsal[3]
    lipc = tint(lerp(T.C_NAVY, T.C_SILVER, .25))
    for d in (1, -1):
        e = top(shv, float(d))
        low = e.copy()
        low[:, 1] = head_eq(1 - shv / HL) - .02
        tg = np.gradient(e, axis=0)
        nrm = unit(np.stack([d * np.abs(tg[:, 2]), np.zeros(len(shv)), d * tg[:, 0] * np.sign(tg[:, 2])], -1) + [d * .2, 0, 0])
        uvr = A.uv(rim_tile, np.r_[np.full(len(shv), .3), np.full(len(shv), .7)], np.r_[(shv * 3) % 1 * .5 + .3, (shv * 3) % 1 * .5 + .3])
        acc.put(np.vstack([e, low]), np.vstack([nrm, nrm]), uvr, lipc, gfaces(2, len(shv)))
    av = np.linspace(-1, 1, 41)
    cap_uv = A.uv(rim_tile, np.r_[av, av] * .3 + .5, np.r_[np.full(41, .4), np.full(41, .6)])
    front = top(.012, av)
    flow = front.copy()
    flow[:, 1] = head_eq(1.) - .02
    flow[:, 2] -= .015
    acc.put(np.vstack([front, flow]), np.tile([0, 0, 1.], (82, 1)), cap_uv, lipc, gfaces(2, 41))
    back = top(SH_END, av)
    inner = back.copy()
    inner[:, 1] = head_eq(HS[0]) + (inner[:, 1] - head_eq(HS[0])) * .5
    inner[:, 0] *= .7
    inner[:, 2] += .05
    acc.put(np.vstack([back, inner]), np.tile([0, -.3, -1.], (82, 1)), cap_uv, tint(T.C_NAVY * .5), gfaces(2, 41))
    acc.flush(ctx, 'plate', ax)
    # 目の上から首へ並ぶ、銅色の先のとげ（まゆの骨に付く）
    for d, sfx in ((1, 'l'), (-1, 'r')):
        acc = Acc()
        for (bx, by, bz, ln, wd, lean) in [(.50, 1.93, 3.62, .30, .13, -.55), (.52, 1.97, 3.36, .44, .17, -.7), (.50, 2.00, 3.10, .52, .19, -.8), (.44, 2.02, 2.84, .46, .18, -.85), (.30, 1.98, 3.48, .22, .11, -.6)]:
            shard(acc, (d * bx, by - .05, bz), (d * .22, 1, lean), (0, 0, 1), ln * rng.uniform(.9, 1.1), wd, wd * .4, rng, tint(T.C_NAVY * 1.15), n=4, belly=.72,
                  tip_col=tint(lerp(T.C_COPPER, T.C_GOLD, .35)))
        acc.flush(ctx, 'plate', lambda P, sfx=sfx: ctx.fixed('brow_' + sfx, len(P)))

    # ---- 上あごの裏（口の中）・のどの奥
    acc = Acc()
    sp = np.linspace(.08, .975, 70)
    rp = np.linspace(-1, 1, 41)
    S2, R2 = np.meshgrid(sp, rp, indexing='ij')
    Pp = np.stack([R2 * head_w(S2), head_eq(S2) - .02 + .10 * (1 - R2 ** 2) * sstep(1.02, .7, S2), ZB + HL * S2], -1)
    acc.put(Pp, gnormals(Pp, DN), np.stack([Pp[..., 0] * 1.4, Pp[..., 2] * 1.4], -1), WHITE, gfaces(len(sp), len(rp)))
    acc.flush(ctx, 'mouth', ax)
    th_ = np.linspace(0, PI, 17)
    wall = np.stack([np.cos(th_) * .66, 1.33 + np.sin(th_) * .10, np.full(17, 3.22)], -1)
    wall2 = np.stack([np.cos(th_) * .66, 1.33 - np.sin(th_) * .30, np.full(17, 3.22)], -1)
    dk = Acc()
    dk.put(np.vstack([wall, wall2]), np.tile([0, 0, 1.], (34, 1)), np.zeros((34, 2)), WHITE, gfaces(2, 17))
    dk.flush(ctx, 'dark', hd)

    # ---- のど（下あごの付け根より後ろ）
    acc = Acc()
    st = np.linspace(HS[0], .22, 22)
    rt = np.linspace(-1, 1, 41)
    S3, R3 = np.meshgrid(st, rt, indexing='ij')
    Dt = PchipInterpolator([HS[0], 0, .1, .22], [.42, .40, .36, .30])(S3)
    Pt = np.stack([R3 * head_w(S3) * 1.0, head_eq(S3) + .02 - Dt * np.sqrt(np.clip(1 - R3 ** 2, 0, 1)), ZB + HL * S3], -1)
    acc.put(Pt, gnormals(Pt, DN), np.stack([Pt[..., 0] * 1.1, Pt[..., 2] * 1.1], -1), skin_tint(T.C_CREAM * .96), gfaces(len(st), len(rt)))
    acc.flush(ctx, 'skin', ax)

    # ---- 下あご（外・内）と舌
    sj = np.linspace(.05, .978, 96)
    rj = np.linspace(-1, 1, 61)
    S4, R4 = np.meshgrid(sj, rj, indexing='ij')
    Wj = np.maximum(head_w(S4) - .075, .004) * sstep(.985, .93, S4) + .002
    Dj = _fjd(np.clip(S4, JS[0], JS[-1]))
    Pj = np.stack([R4 * Wj, head_eq(S4) - .03 - Dj * np.clip(1 - np.abs(R4) ** 2.6, 0, 1) ** .5, ZB + HL * S4], -1)
    side = np.clip(np.abs(R4), 0, 1)
    jc = lerp(skin_tint(T.C_CREAM), skin_tint(T.C_SILVER * .92), sstep(.7, 1, side)[..., None])
    acc = Acc()
    acc.put(Pj, gnormals(Pj, DN), np.stack([Pj[..., 0] * 1.1, Pj[..., 2] * 1.1], -1), jc, gfaces(len(sj), len(rj)))
    rear = Pj[0]
    mid = np.tile(rear.mean(0) + [0, .08, .02], (len(rj), 1))
    acc.put(np.vstack([rear, mid]), np.tile([0, 0, -1.], (2 * len(rj), 1)), np.zeros((2 * len(rj), 2)), skin_tint(T.C_CREAM * .7), gfaces(2, len(rj)))
    acc.flush(ctx, 'skin', jaw)
    acc = Acc()
    Pf = np.stack([R4 * Wj, head_eq(S4) - .03 - .06 * (1 - R4 ** 2), ZB + HL * S4], -1)
    gum = lerp(WHITE * .92, np.array([.16, .12, .17]), sstep(.80, .97, np.abs(R4))[..., None])            # 縁は、暗い歯ぐき
    acc.put(Pf, gnormals(Pf, UP), np.stack([Pf[..., 0] * 1.4 + .37, Pf[..., 2] * 1.4], -1), gum, gfaces(len(sj), len(rj)))
    acc.flush(ctx, 'mouth', jaw)
    acc = Acc()
    tn = rest[J['tongue']]
    th2, ph2 = np.meshgrid(np.linspace(.02, PI - .02, 14), np.linspace(0, 2 * PI, 21), indexing='ij')
    q = np.stack([np.sin(th2) * np.cos(ph2), np.cos(th2), np.sin(th2) * np.sin(ph2)], -1)
    shape = np.array([.30, .06, .72])
    Pg = np.stack([q[..., 0] * shape[0] * (1 - .5 * sstep(-.2, 1, q[..., 2])), q[..., 1] * shape[1] * (1 - .4 * sstep(0, 1, q[..., 2])), q[..., 2] * shape[2]], -1) + [0, tn[1] + .02, tn[2] + .10]
    acc.put(Pg, unit(q / shape), np.stack([ph2 / PI, th2 / PI], -1), np.array([1., .82, .9]), gfaces(14, 21))
    acc.flush(ctx, 'mouth', lambda P: ctx.fixed('tongue', len(P)))

    # ---- 歯（鰐のように、口を閉じても上の歯が外に見える。前へ行くほど大きい）
    up_t, lo_t = Acc(), Acc()
    for d in (1, -1):
        sv = .15
        i = 0
        while sv < .93:
            big = 1.0 + .6 * (i % 4 == 2) + .45 * sstep(.75, .9, sv)
            ln = lerp(.12, .19, sstep(.2, .9, sv)) * big * rng.uniform(.85, 1.15)
            z = ZB + HL * sv
            x = d * max(float(head_w(sv)) - .035, .03)
            y = float(head_eq(sv)) - .01
            cone(up_t, (x, y, z), (x * 1.01, y - ln, z - .03), ln * .23, np.array([.5, .2]), WHITE, sides=7)
            sv2 = sv + .5 * .095 / HL
            x2 = d * max(float(head_w(sv2)) - .115, .03)
            y2 = float(head_eq(sv2)) - .05
            cone(lo_t, (x2, y2, ZB + HL * sv2), (x2 * .99, y2 + ln * .8, ZB + HL * sv2 - .02), ln * .21, np.array([.5, .2]), WHITE, sides=7)
            sv += .095 / HL * rng.uniform(.9, 1.15)
            i += 1
    up_t.flush(ctx, 'tooth', ax)
    lo_t.flush(ctx, 'tooth', jaw)

    # ---- 目とまぶた
    for d, sfx in ((1, 'l'), (-1, 'r')):
        e = rest[J['eye_' + sfx]]
        g = unit(np.array([d * 1., .18, .32]))
        rgt = unit(np.cross([0, 1, 0], g))
        upv = np.cross(g, rgt)
        cen = e - g * .036
        th3, ph3 = np.meshgrid(np.linspace(0, 1.75, 14), np.linspace(0, 2 * PI, 25), indexing='ij')
        q = np.sin(th3)[..., None] * (np.cos(ph3)[..., None] * rgt + np.sin(ph3)[..., None] * upv) + np.cos(th3)[..., None] * g
        acc = Acc()
        uvq = np.stack([.5 + .62 * np.sin(th3) * np.cos(ph3) * d, .5 - .62 * np.sin(th3) * np.sin(ph3)], -1)
        acc.put(cen + q * EYE_R, q, np.clip(uvq, .01, .99), WHITE, gfaces(14, 25))
        acc.flush(ctx, 'eye', lambda P, sfx=sfx: ctx.fixed('eye_' + sfx, len(P)))
        la = unit(upv * .84 + g * .54)
        lr = unit(np.cross(la, g))
        lf = np.cross(la, lr)
        th4, ph4 = np.meshgrid(np.linspace(0, 1.12, 9), np.linspace(0, 2 * PI, 21), indexing='ij')
        ql = np.sin(th4)[..., None] * (np.cos(ph4)[..., None] * lr + np.sin(ph4)[..., None] * lf) + np.cos(th4)[..., None] * la
        acc = Acc()
        acc.put(cen + ql * (EYE_R * 1.16), ql, np.stack([ph4 / PI * .2, th4 * .2], -1), skin_tint(T.C_NAVY * 1.3), gfaces(9, 21))
        acc.flush(ctx, 'skin', lambda P, sfx=sfx: ctx.fixed('lid_' + sfx, len(P)))

    # ---- 首のえら（暗い筋 5 本）と、胸の貯水嚢（なめらかな袋）
    for d, sfx in ((1, 'l'), (-1, 'r')):
        acc = Acc()
        for k in range(5):
            z = 2.66 - k * .12
            yc, wx, up, dn = _prof(z)
            pts = [np.array([d * wx * np.sin(a_) ** .94, yc + (up * np.cos(a_) if np.cos(a_) >= 0 else -dn * abs(np.cos(a_)) ** .88), z - .05 * i_]) * [1.012, 1, 1] for i_, a_ in enumerate((1.15, 1.40, 1.65))]
            tb, tc, tl, tfr = curve_tube(pts, [.010, .018, .009], [.022, .034, .016])
            ss, aa = np.meshgrid(np.linspace(0, 1, 9), np.linspace(-PI, PI, 9), indexing='ij')
            acc.put(tb(ss, aa), base_normal(tb, tc, ss, aa), np.zeros(ss.shape + (2,)), WHITE, gfaces(9, 9))
        acc.flush(ctx, 'dark', lambda P, sfx=sfx: ctx.fixed('gill_' + sfx, len(P)))
        acc = Acc()
        th5, ph5 = np.meshgrid(np.linspace(.02, PI - .02, 16), np.linspace(0, 2 * PI, 25), indexing='ij')
        q = np.stack([np.sin(th5) * np.cos(ph5), np.cos(th5), np.sin(th5) * np.sin(ph5)], -1)
        rad = np.array([.22, .33, .52])
        acc.put(q * rad + [d * .60, 1.04, 1.90], unit(q / rad), np.stack([ph5 / PI * 1.5, th5 / PI * 1.5], -1), skin_tint(np.array([84., 128, 140])), gfaces(16, 25))
        acc.flush(ctx, 'skin', lambda P, sfx=sfx: ctx.fixed('sac_' + sfx, len(P)))


# ================================================================ 四肢
def limbs(ctx, rng):
    J, rest = ctx.J, ctx.rest
    for sfx, d in (('l', 1), ('r', -1)):
        for kind in ('fore', 'hind'):
            names = [f'{kind}_{n}_{sfx}' for n in ('shoulder', 'upper', 'elbow', 'wrist', 'palm')]
            p = rest[[J[n] for n in names]]
            fwd = 1.0
            cs = [p[0] * [.62, 1, 1], *p, p[-1] + [0, -.03, .26 * fwd]]
            rx = [.30, .50, .54, .42, .31, .36, .27]
            ry = [.33, .50, .49, .40, .27, .17, .10]
            base, centre, length, fr = curve_tube(cs, rx, ry)
            edges = [0.]
            while edges[-1] < 1:
                rm = float(fr(min(edges[-1], 1)).mean())
                edges.append(edges[-1] + float(np.clip(.34 * rm, .05, .16)) / length * rng.uniform(.92, 1.08))
            edges[-1] = 1.0
            if edges[-1] - edges[-2] < .02:
                edges.pop(-2)
            edges = np.array(edges)
            K_ = len(edges) - 1
            NA = 15
            b0 = np.linspace(-PI, PI, NA + 1)
            prng = np.random.default_rng(40 + (d > 0) + 2 * (kind == 'hind'))

            def patches_of(k, b0=b0, NA=NA, prng=prng):
                bb = b0 + prng.normal(0, .02, NA + 1) + (k % 2) * (PI / NA)
                bb[-1] = bb[0] + 2 * PI
                return [(bb[c], bb[c + 1], 'd', .2) for c in range(NA)]

            hue = patch_noise(K_, NA, 90 + (d > 0) + 2 * (kind == 'hind'), (1.5, 2.0))
            crng = np.random.default_rng(77 + (d > 0) + 2 * (kind == 'hind'))
            jit = crng.uniform(.80, 1.16, (K_, NA + 2))

            def tint_of(k, pi, kind_, a, hue=hue, jit=jit, K_=K_):
                a = abs((a + PI) % (2 * PI) - PI)
                col = lerp(T.C_TEAL, T.C_BLUE, sstep(1.6, .3, a))
                col = lerp(col, T.C_NAVY, .35 * sstep(.6, .0, a))
                col = lerp(col, T.C_SILVER, .25)
                if hue[k, pi] > .55:
                    col = lerp(col, T.C_PURPLE, .75)
                elif hue[k, pi] < -.5:
                    col = lerp(col, T.C_GREEN, .7)
                col = lerp(col, T.C_SILVER, .7 * sstep(2.0, 2.9, a))
                return tint(col * jit[k, pi] * 1.25)

            acc = Acc()
            shingles(acc, base, centre, edges, patches_of, .10 * np.diff(edges) * length, tint_of, rng, nu=3, tt=(0, .4, .75, 1.), scallop=0., round_=.45, dome=.6)
            # ひじ（ひざ）のとげ
            el = p[2]
            for (off, ax_, ln) in [((.10, .16, -.22), (.5, .5, -1), .34), ((.16, .02, -.26), (.7, .1, -1), .26), ((.02, .26, -.12), (.2, .9, -.6), .22)]:
                shard(acc, el + [d * off[0], off[1], off[2]], (d * ax_[0], ax_[1], ax_[2]), (0, 1, .3), ln * rng.uniform(.9, 1.1), ln * .36, ln * .18, rng, tint(T.C_NAVY * 1.1), n=4, belly=.7,
                      tip_col=tint(lerp(T.C_COPPER, T.C_GOLD, .3)))
            acc.flush(ctx, 'plate', lambda P, names=names: ctx.segment_weight(P, names))
            # 指 4 本・爪・水かき
            tips = []
            for i in range(4):
                bn, cn = f'{kind}_digit_{i + 1}_{sfx}', f'{kind}_claw_{i + 1}_{sfx}'
                q, v = rest[J[bn]], rest[J[cn]]
                p0 = p[-1] + [(i - 1.5) * .17 * d, .03, -.06]
                p1, p2 = q + [0, .03, 0], v + [0, .06, .02]
                tips.append((p0, p1, p2))
                fb, fcn, fl, ffr = curve_tube([p0, p1, p2], [.14, .13, .11], [.125, .115, .10])
                fe = np.linspace(0, 1, 6)
                NF = 7
                fbd = np.linspace(-PI, PI, NF + 1) + PI / NF
                acc = Acc()
                shingles(acc, fb, fcn, fe, lambda k, fbd=fbd, NF=NF: [(fbd[c] + (k % 2) * PI / NF, fbd[c + 1] + (k % 2) * PI / NF, 'd', .2) for c in range(NF)], .12 * np.diff(fe) * fl,
                         lambda k, pi, kind_, a: tint(lerp(T.C_TEAL, T.C_NAVY, .45) * (.85 + .2 * ((k + pi) % 2))), rng, nu=3, tt=(0, .5, 1.), scallop=0., round_=.4)
                acc.flush(ctx, 'plate', lambda P, bn=bn, cn=cn: ctx.segment_weight(P, [names[-1], bn, cn]))
                ln = .46
                dirf = p2 - p1
                dirf[1] = 0
                dirf = unit(dirf)
                c0 = p2 - dirf * .08 + [0, .045, 0]
                pts = []
                for t in np.linspace(0, 1, 6):
                    ang = 1.3 * t ** 1.25
                    pts.append(c0 + dirf * (ln * np.sin(ang) / 1.3 * 1.02) + np.array([0, -ln * (1 - np.cos(ang)) / 1.3, 0]))
                cbase, ccen, cl, cfr = curve_tube(pts, np.array([.090, .087, .073, .054, .031, .004]), np.array([.112, .108, .091, .066, .037, .004]))
                ss, aa = np.meshgrid(np.linspace(0, 1, 15), np.linspace(-PI, PI, 13), indexing='ij')
                acc = Acc()
                acc.put(cbase(ss, aa), base_normal(cbase, ccen, ss, aa), np.stack([(aa + PI) / (2 * PI), ss * .98 + .01], -1), WHITE, gfaces(15, 13))
                acc.flush(ctx, 'claw', lambda P, cn=cn: ctx.fixed(cn, len(P)))
            acc = Acc()
            for i in range(3):
                (a0, a1, _), (b0_, b1, _) = tips[i], tips[i + 1]
                quad = np.array([a0, a1 + [0, -.03, .04], b1 + [0, -.03, .04], b0_]) + [0, -.02, 0]
                acc.put(quad, np.tile(UP, (4, 1)), np.array([[0, 0], [0, .3], [.3, .3], [.3, 0]]), skin_tint(lerp(T.C_TEAL, T.C_FINBLUE, .4) * .8), [[0, 1, 2], [0, 2, 3]])
            acc.flush(ctx, 'skin', lambda P: ctx.fixed(names[-1], len(P)))


# ================================================================ まとめ
def build(ctx):
    """ctx: J・rest・add・axial・segment_weight・fixed（build_alvoda.py のもの）。戻り値は、材質の表"""
    rng = np.random.default_rng(291127)
    body(ctx, rng)
    head(ctx, rng)
    limbs(ctx, rng)
    fins(ctx, rng)
    return {
        'plate': dict(tex=T.plate_atlas(), rough=1., metal=1., nscale=1.0, ao=.9, iridescence=dict(factor=.55, ior=1.5, tmin=180, tmax=420)),
        'fin': dict(tex=T.fin_map('sail'), rough=1., nscale=.9, ao=.5, glow=.16, double=True),
        'finblue': dict(tex=T.fin_map('tail'), rough=1., nscale=.9, ao=.5, glow=.14, double=True),
        'skin': dict(tex=T.skin_tile(), rough=1., nscale=.9, ao=.8),
        'claw': dict(tex=T.claw_map(), rough=1., nscale=.8, ao=.6),
        'mouth': dict(tex=T.mouth_map(), rough=1., nscale=.8, ao=.7, glow=.30),          # 影の中でも、桃色に見える
        'eye': dict(tex=T.eye_map(), rough=1., nscale=.2, ao=0., glow=.42),
        'tooth': dict(color=[.90, .86, .74, 1], rough=.35),
        'dark': dict(color=[.03, .025, .03, 1], rough=.85),
    }
