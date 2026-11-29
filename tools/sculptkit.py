"""モンスターの形と絵を、計算で作るための共通の道具（Kari / Claude。v0.90.0）。

デルヴァス（tools/delvas/art_model.py）とアルヴォーダ（tools/alvoda/art_model.py）が使う。numpy・scipy だけ（通信なし）。

  絵      fbm（繰り返せる雑音）・normal_map（高さ → 法線の絵）・Atlas（鱗 1 枚 = 1 こまの図集の割り付け）
  形      Acc（面をためる）・shingles（輪になって重なる鱗）・curve_tube（曲がった筒）・facets / shard / cone（角・とげ・歯）
"""
import numpy as np
from scipy.interpolate import PchipInterpolator

PI = np.pi


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def sstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def lin(c):
    return (np.asarray(c, float) / 255.) ** 2.2


def fbm(n, rng, beta=2.0, lo=1.0, hi=None):
    """繰り返せる雑音（n×n。平均 0・ばらつき 1）。beta が大きいほど、なだらか"""
    f = np.fft.fftfreq(n)[:, None] * n
    g = np.fft.fftfreq(n)[None, :] * n
    k = np.sqrt(f * f + g * g)
    k[0, 0] = 1
    amp = k ** (-beta / 2)
    amp[k < lo] = 0
    if hi:
        amp[k > hi] = 0
    amp[0, 0] = 0
    x = np.fft.ifft2(amp * np.exp(2j * PI * rng.random((n, n)))).real
    return (x - x.mean()) / (x.std() + 1e-12)


def normal_map(H, px, strength=1.0, wrap=False):
    """高さ H（m）と画素の大きさ px =（横, 縦）m から、法線の絵（glTF の向き: 緑 = 絵の上）"""
    if wrap:
        gx = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) / (2 * px[0])
        gy = (np.roll(H, -1, 0) - np.roll(H, 1, 0)) / (2 * px[1])
    else:
        gy, gx = np.gradient(H)
        gx = gx / px[0]
        gy = gy / px[1]
    n = unit(np.stack([-gx * strength, gy * strength, np.ones_like(H)], -1))
    return np.uint8(np.clip((n * .5 + .5) * 255 + .5, 0, 255))


def u8(x):
    return np.uint8(np.clip(x + .5, 0, 255))


class Atlas:
    """鱗板の図集の割り付け（画素）。dorsal = 竜骨のある鱗のこま、ventral = 腹の板のこま。base = こまの平らな所の色（sRGB）"""

    def __init__(self, size, dorsal, ventral, base, pad=6):
        self.size, self.dorsal, self.ventral, self.pad = size, dorsal, ventral, pad
        self.base = np.asarray(base, float)

    def uv(self, tile, uu, tt):
        """こまの中の位置（uu: 左右 0〜1、tt: 前後 0〜1）→ 図集の UV"""
        x0, y0, w, h = tile
        return np.stack([(x0 + self.pad + (w - 2 * self.pad) * uu) / self.size, (y0 + self.pad + (h - 2 * self.pad) * tt) / self.size], -1)

    def tint(self, c):
        """めざす色（sRGB）→ こまへ掛ける頂点の色"""
        return np.clip(lin(c) / lin(self.base), 0, 1)


# ================================================================ 共通
class Acc:
    """1 つの材質へ入れる面をためる"""

    def __init__(self):
        self.P, self.N, self.UV, self.C, self.F = [], [], [], [], []
        self.n = 0

    def put(self, P, N, UV, C, F):
        P = np.asarray(P, float).reshape(-1, 3)
        N = np.asarray(N, float).reshape(-1, 3)
        UV = np.asarray(UV, float).reshape(-1, 2)
        C = np.asarray(C, float)
        C = np.tile(C, (len(P), 1)) if C.ndim == 1 else C.reshape(-1, 3)
        assert len(N) == len(P) and len(UV) == len(P) and len(C) == len(P), (len(P), len(N), len(UV), len(C))
        self.P.append(P)
        self.N.append(N)
        self.UV.append(UV)
        self.C.append(C)
        self.F.append(np.asarray(F, np.int64).reshape(-1, 3) + self.n)
        self.n += len(P)

    def arrays(self):
        return np.concatenate(self.P), np.concatenate(self.N), np.concatenate(self.UV), np.clip(np.concatenate(self.C), 0, 1), np.concatenate(self.F)

    def flush(self, ctx, mat, weights):
        if not self.n:
            return
        P, N, UV, C, F = self.arrays()
        j, w = weights(P)
        ctx.add(mat, P, F, UV, j, w, C, N)


def gfaces(n, m):
    i, k = np.meshgrid(np.arange(n - 1), np.arange(m - 1), indexing='ij')
    a = i * m + k
    return np.stack([np.stack([a, a + m, a + 1], -1), np.stack([a + 1, a + m, a + m + 1], -1)], -2).reshape(-1, 3)


def gnormals(P, ref):
    """格子の法線。ref = 外向きの目安（格子と同じ形か、1 つの向き）"""
    n = unit(np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1)))
    ref = np.broadcast_to(np.asarray(ref, float), P.shape)
    n[np.sum(n * ref, -1) < 0] *= -1
    return n


def facets(acc, tris, inside, uv, col):
    """平らな面の集まり（稜の立った角・とげ）。tris (n,3,3)。inside = 立体の中の点（面を外へ向ける）"""
    tris = np.asarray(tris, float)
    n = unit(np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]))
    flip = np.sum(n * (tris.mean(1) - inside), -1) < 0
    n[flip] *= -1
    P = tris.reshape(-1, 3)
    UV = uv(P) if callable(uv) else np.asarray(uv, float).reshape(-1, 2)
    C = col(P) if callable(col) else col
    acc.put(P, np.repeat(n, 3, 0), UV, C, np.arange(len(P)).reshape(-1, 3))


def shard(acc, atlas, base, axis, side, length, width, thick, rng, col, n=5, belly=.8, bend=(0, 0, 0), tile=None, dark=.55, tip_col=None):
    """割れた岩のような角: つぶれた多角形の根元 → 中ほど → とがった先。絵は鱗板のこまを、根元 → 先へ貼る"""
    axis = unit(np.asarray(axis, float))
    side = unit(np.asarray(side, float) - axis * np.dot(side, axis))
    up = np.cross(axis, side)
    ang = np.linspace(0, 2 * PI, n, endpoint=False) + rng.uniform(0, 1)
    r0 = np.stack([np.cos(ang) * width / 2, np.sin(ang) * thick / 2], -1) * rng.uniform(.85, 1.15, (n, 1))
    base = np.asarray(base, float)
    bend = np.asarray(bend, float)
    ring0 = base + r0[:, :1] * side + r0[:, 1:] * up - axis * length * .10
    ring1 = base + (r0[:, :1] * side + r0[:, 1:] * up) * belly * rng.uniform(.85, 1.1, (n, 1)) + axis * length * .40 + bend * .3
    tip = base + axis * length + bend + (side * rng.normal(0, .04) + up * rng.normal(0, .04)) * width      # （引数の tip_col とは別。先の点）
    tris = []
    for i in range(n):
        k = (i + 1) % n
        tris += [[ring0[i], ring0[k], ring1[i]], [ring0[k], ring1[k], ring1[i]], [ring1[i], ring1[k], tip]]
    tile = tile or atlas.dorsal[int(rng.integers(len(atlas.dorsal)))]
    col = np.asarray(col, float)

    def uv(P):
        f = np.clip((P - base) @ axis / length, 0, 1)
        return atlas.uv(tile, np.clip(.5 + (P - base) @ side / max(width, 1e-6) * .7, .08, .92), .12 + .8 * f)

    def cf(P):
        f = np.clip((P - base) @ axis / length, -.1, 1)
        if tip_col is not None:                                   # 根元の色 → 先の色（鰭のとげ）
            return lerp(col[None, :], np.asarray(tip_col, float)[None, :], sstep(.15, .85, f)[:, None])
        return col[None, :] * (dark + (1.12 - dark) * sstep(-.1, .55, f))[:, None]

    facets(acc, tris, base + axis * length * .3, uv, cf)


def cone(acc, base, tip, r, uv, col, sides=6):
    """歯（円錐）"""
    base, tip = np.asarray(base, float), np.asarray(tip, float)
    ax = unit(tip - base)
    ref = np.array([0., 1, 0]) if abs(ax[1]) < .9 else np.array([1., 0, 0])
    x = unit(np.cross(ax, ref))
    y = np.cross(ax, x)
    a = np.linspace(0, 2 * PI, sides, endpoint=False)
    ring = base + (np.cos(a)[:, None] * x + np.sin(a)[:, None] * y) * r
    P = np.vstack([ring, np.tile(tip, (sides, 1))])
    nr = unit((np.cos(a)[:, None] * x + np.sin(a)[:, None] * y) + ax * .25)
    acc.put(P, np.vstack([nr, nr]), np.tile(uv, (len(P), 1)), col, [[i, (i + 1) % sides, sides + i] for i in range(sides)])


def curve_tube(centres, rx, ry):
    """中心の線と太さ → 筒の式 base(s, a)（s 0〜1。a = 0 が上）・中心 centre(s)・長さ・太さの式"""
    centres = np.asarray(centres, float)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(centres, axis=0), axis=1))]
    u = d / d[-1]
    fc = PchipInterpolator(u, centres, axis=0)
    fr = PchipInterpolator(u, np.stack([np.asarray(rx, float), np.asarray(ry, float)], -1), axis=0)
    fd = fc.derivative()

    def frame(s):
        dr = unit(fd(s))
        ref = np.zeros_like(dr)
        ref[..., 1] = 1
        ref[np.abs(dr[..., 1]) > .94] = [1, 0, 0]
        x = unit(np.cross(dr, ref))
        return x, unit(np.cross(x, dr))

    def base(s, a):
        s, a = np.broadcast_arrays(np.asarray(s, float), np.asarray(a, float))
        sc = np.clip(s, 0, 1)
        x, y = frame(sc)
        r = fr(sc)
        return fc(sc) + (s - sc)[..., None] * fd(sc) + y * (r[..., 1] * np.cos(a))[..., None] + x * (r[..., 0] * np.sin(a))[..., None]

    def centre(s):
        return fc(np.clip(s, 0, 1))

    return base, centre, d[-1], fr


def base_normal(base, centre, s, a, es=2e-3, ea=2e-3):
    n = unit(np.cross(base(s + es, a) - base(s - es, a), base(s, a + ea) - base(s, a - ea)))
    ref = base(s, a) - centre(s)
    n[np.sum(n * ref, -1) < 0] *= -1
    return n


def shingles(acc, atlas, base, centre, s_edges, patches_of, h0, tint_of, rng, nu=8, nv=12, tt=(0, .14, .30, .48, .66, .84, 1.),
             scallop=.30, point=1.35, blunt=0., round_=0., overlap=.12, period=2 * PI, vshade=None, dome=.5):
    """輪になった鱗板。s は、鱗が重なっていく向きへ増える（頭・胴は尾へ、腕は手へ）。
    patches_of(k) → [(a0, a1, kind, keel)]。kind 'd' = 竜骨のある鱗 1 枚、'v' = 腹の板。keel = 竜骨の高さ（段の高さの何倍か）
    鱗の後ろの縁は、真ん中がとがって張り出し、その下へ次の輪の前の縁が潜る（段の壁を張る）。
    tint_of(k, pi, kind, a) → 頂点の色。vshade(P) → 頂点ごとの掛け数（目のくぼみの陰など）"""
    tt = np.asarray(tt, float)
    nt = len(tt)
    ramp = (1 - (1 - tt) ** 1.6)[:, None]          # 前から急に厚くなり、後ろは平ら（厚い板）
    prev = None
    for k in range(len(s_edges) - 1):
        L = s_edges[k + 1] - s_edges[k]
        aa, ss = [], []
        for pi, (a0, a1, kind, keel) in enumerate(patches_of(k)):
            nc = nu if kind == 'd' else nv
            a = np.linspace(a0, a1, nc + 1)
            u = np.linspace(-1, 1, nc + 1)
            if kind == 'd':
                sr = s_edges[k + 1] + L * (scallop * (1 - np.abs(u)) ** point * rng.uniform(.6, 1.4) + blunt * (1 - u ** 4) + round_ * np.sqrt(1 - u * u))
            else:
                sr = s_edges[k + 1] + L * .05 * (1 - u * u)
            if prev is None:
                sf = np.full(nc + 1, float(s_edges[k]))
            else:
                sf = np.interp(a, prev[0], prev[1], period=period) - overlap * prev[2]
            aa.append(a)
            ss.append(sr)
            S = sf[None, :] + (sr - sf)[None, :] * tt[:, None]
            A = np.broadcast_to(a, S.shape)
            if kind == 'd':
                prof = .4 + .6 * (1 - u * u) ** dome * rng.uniform(.75, 1.3)      # 丸くふくらむ
                kh = keel * (1 - np.abs(u)) ** 2.6 * rng.uniform(.75, 1.25)
                H = h0[k] * (ramp * prof[None, :] + kh[None, :] * (.10 + .90 * tt[:, None] ** 1.2))
                tile = atlas.dorsal[int(rng.integers(len(atlas.dorsal)))]
            else:
                H = h0[k] * ramp * (.4 + .3 * (1 - u * u))[None, :]
                tile = atlas.ventral[int(rng.integers(len(atlas.ventral)))]
            nb = base_normal(base, centre, S, A)
            P = base(S, A) + nb * H[..., None]
            N = gnormals(P, nb)
            uu = np.broadcast_to((u + 1) / 2, S.shape)
            tv = np.broadcast_to(tt[:, None], S.shape)
            col = np.asarray(tint_of(k, pi, kind, (a0 + a1) / 2), float)
            shade = (.52 + .48 * sstep(0, .42, tv)) * (1 - .30 * np.abs(np.broadcast_to(u, S.shape)) ** 4)    # 重なりの下と、鱗の間の溝は暗い
            if vshade is not None:
                shade = shade * vshade(P)
            acc.put(P, N, atlas.uv(tile, uu, tv), col[None, None, :] * shade[..., None], gfaces(nt, nc + 1))
            # 段の壁（後ろの縁 → 次の輪の前の縁）
            Pb = base(sr - overlap * L, a)
            ds = unit(base(sr + 2e-3, a) - base(sr - 2e-3, a))
            nw = unit(.8 * ds + .45 * nb[-1])
            uvw = atlas.uv(tile, np.r_[(u + 1) / 2, (u + 1) / 2], np.r_[np.full(nc + 1, .995), np.full(nc + 1, 1.0)])
            acc.put(np.vstack([P[-1], Pb]), np.vstack([nw, nw]), uvw, col * .26 * float(shade[-1].mean()), gfaces(2, nc + 1))
        A_all, S_all = np.concatenate(aa), np.concatenate(ss)
        o = np.argsort(A_all, kind='stable')
        prev = (A_all[o], S_all[o], L)


