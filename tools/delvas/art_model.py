"""砂潜蛇デルヴァス: 原画（D 案）に合わせた形（Kari / Claude。v0.90.0。D-196）。

build_delvas.py の骨（67）と動き（42）は、そのまま使う。ここは、皮の形・細部・絵だけを作る。
原画: art-source/monster/concepts/delvas_concept_d.png・delvas_model_sheet.png。

  頭      平たいくさび形（上から見ると矢じり）。竜骨のある鱗板が、鼻先から後ろへ重なる。正中の稜・目の上の稜・
          縁のぎざぎざ・後頭の角
  胴・尾  輪になった鱗板（1 輪 = 鱗 21 枚 + 腹の板）。後ろの縁が次の輪へ重なる段。背の稜・帯の色
  前脚    輪になった鱗板の腕・幅の広い手・指 5 本（骨は 4 本。外の 1 本は手のひらに付く）・曲がった大きな爪
  口      上あごの裏・下あご・舌・歯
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


def shingles(acc, *a, **k):
    return K.shingles(acc, A, *a, **k)


def shard(acc, *a, **k):
    return K.shard(acc, A, *a, **k)


# ================================================================ 胴と尾
# z, 中心の高さ, 半分の幅, 上の高さ, 下の高さ（ChatGPT の V1 の太さを、ほぼ保つ = 当たりの形と合う）
PROFILE = np.array([
    [-8.10, .18, .025, .027, .024], [-7.8, .20, .10, .11, .10], [-7.2, .31, .24, .24, .24], [-6.4, .45, .39, .38, .36],
    [-5.4, .63, .56, .53, .51], [-4.2, .82, .73, .69, .68], [-3, .97, .91, .81, .81], [-1.7, 1.03, 1.01, .87, .88],
    [-.4, 1.06, 1.08, .89, .92], [.8, 1.06, 1.10, .91, .92], [1.75, 1.06, 1.07, .84, .85], [2.4, .98, .88, .66, .69],
    [2.9, .88, .77, .56, .48], [3.35, .80, .76, .51, .35], [3.75, .74, .76, .46, .25]])
_prof = PchipInterpolator(PROFILE[:, 0], PROFILE[:, 1:], axis=0)
Z_FRONT, Z_TIP = 3.36, -8.07
A_D = 2.30            # 背の鱗の列が覆う角（背の正中から左右へ）
BACK_Z = (-1.25, 2.30)  # 背殻（部位 back）の範囲（z）。当たりの形（bake_delvas.py の PARTS）と同じ = 胸の骨から、尾の 5 番めの骨まで
N_COL = 31            # 背の鱗の列


def body_base(s, a):
    s, a = np.broadcast_arrays(np.asarray(s, float), np.asarray(a, float))
    z = Z_FRONT - s
    yc, wx, up, dn = np.moveaxis(_prof(np.clip(z, -8.1, 3.75)), -1, 0)
    c, sn = np.cos(a), np.sin(a)
    y = yc + np.where(c >= 0, up * c, -dn * np.abs(c) ** .82)
    x = wx * np.sign(sn) * np.abs(sn) ** .92
    return np.stack([x, y, z], -1)


def body_centre(s):
    s = np.asarray(s, float)
    z = Z_FRONT - s
    return np.stack([np.zeros_like(z), _prof(np.clip(z, -8.1, 3.75))[..., 0], z], -1)


def body(ctx, rng):
    # 輪の割り付け: 輪の長さは、胴の太さに比例（尾へ行くほど細かい）。少しずつ不ぞろいに
    edges = [0.]
    while Z_FRONT - edges[-1] > Z_TIP + .05:
        z = Z_FRONT - edges[-1]
        _, wx, up, dn = _prof(z)
        rm = (wx + (up + dn) / 2) / 2
        edges.append(edges[-1] + float(np.clip(.40 * rm, .05, .42)) * rng.uniform(.9, 1.1))
    edges = np.array(edges)
    K = len(edges) - 1
    zmid = Z_FRONT - (edges[:-1] + edges[1:]) / 2
    L = np.diff(edges)
    h0 = .10 * L
    mid = N_COL // 2
    wcol = np.ones(N_COL)
    wcol[mid] = .8
    b0 = np.r_[0, np.cumsum(wcol)] / wcol.sum() * 2 * A_D - A_D
    wid = 2 * A_D / N_COL
    prng = np.random.default_rng(1907)
    drift = np.cumsum(prng.normal(0, .05, (K, N_COL + 1)), axis=0) * wid          # 列の境は、輪ごとに少しずつずれる

    def patches_of(k):
        b = b0 + drift[k] * .6 + prng.normal(0, .10, N_COL + 1) * wid
        b[[0, -1]] = b0[[0, -1]]
        b[mid], b[mid + 1] = b0[mid], b0[mid + 1]
        out = []
        for c in range(N_COL):
            off = abs(c - mid)
            keel = 1.3 if off == 0 else (.8 if off == 6 else (.55 if off in (3, 10) else .35))
            out.append((b[c], b[c + 1], 'd', keel))
        out.append((A_D, 2 * PI - A_D, 'v', 0))
        return out

    # 色: 帯（輪ごと。わき腹まで回る）・背から腹へ・鱗ごとのむら
    ph = (np.arange(K) * .381 + .13) % 1
    band = np.where(ph < .38, 1., 0.) * (.72 + .28 * np.sin(np.arange(K) * 1.7))
    band[:2] = .45
    crng = np.random.default_rng(31)
    jitter = crng.uniform(.84, 1.08, (K, N_COL + 1))
    ochre = crng.random((K, N_COL + 1)) < .10
    stray = crng.random((K, N_COL + 1))

    def tint_of(k, pi, kind, a):
        if kind == 'v':
            return np.clip(lin(lerp(T.C_CREAM, T.C_LIGHT, .3)) / lin(T.C_CREAM), 0, 1) * (.92 + .08 * jitter[k, pi])
        a = abs(a)
        col = lerp(T.C_LIGHT, T.C_MID, .50)
        if ochre[k, pi]:
            col = lerp(col, T.C_OCHRE, .7)
        bd = band[k] if stray[k, pi] > .12 else 1 - band[k]                # 帯の中に、色の違う鱗が少し混じる
        col = lerp(col, T.C_BROWN * .88, .88 * bd * sstep(2.45, 1.9, a))
        col = lerp(col, T.C_CREAM * .95, .45 * sstep(1.75, 2.3, a))
        return tint(col * jitter[k, pi])

    # 背殻（部位 back）の上の鱗板は、別の材質 shell へ分ける（絵は同じ。壊した時に、描画が色を暗くする。v0.92.0）
    shell = Acc()

    class Split(Acc):
        def put(self, P, N, UV, C, F):
            c = np.asarray(P, float).reshape(-1, 3).mean(0)
            yc, wx, _, _ = _prof(np.clip(c[2], -8.1, 3.75))
            on = BACK_Z[0] < c[2] < BACK_Z[1] and c[1] > yc and abs(c[0]) < .60 * wx
            Acc.put(shell if on else self, P, N, UV, C, F)

    acc = Split()
    shingles(acc, body_base, body_centre, edges, patches_of, h0, tint_of, rng, nu=4, scallop=.06, point=2.0, blunt=.05)
    # 背の稜（正中の列の、後ろへ倒れたとげ）: 首と肩は大きく、尾へ小さく。
    # 背殻（部位 back = 肩から尾の付け根まで）の上のとげは、別の材質 crest。壊した時の、折れた形（低い切り株）は crest_broken（描画が入れ替える。v0.92.0）
    crest, stub = Acc(), Acc()
    srng = np.random.default_rng(5150)          # 切り株の乱数は別にする（ほかの形の乱数の並びを変えない）
    for k in range(K):
        s0, s1 = edges[k], edges[k + 1]
        z = zmid[k]
        if z < -7.6:
            continue
        big = 1.0 + 1.6 * sstep(2.3, 3.2, z) + .6 * sstep(1.2, 2.3, z)
        hgt = L[k] * .24 * big * rng.uniform(.8, 1.2)
        f = body_base(s0 + L[k] * .25, 0.) + [0, h0[k] * .4, 0]
        bk = body_base(s1 + L[k] * .16, 0.) + [0, h0[k] * 1.3, 0]
        w = L[k] * .17
        m = (f + bk) / 2 + [0, h0[k] * .6, 0]
        apex = m + [0, hgt, -L[k] * .50]
        l, r = m + [w, 0, 0], m - [w, 0, 0]
        tile = T.DORSAL_TILES[int(rng.integers(len(T.DORSAL_TILES)))]
        col = tint(lerp(T.C_MID, T.C_LIGHT, .35) * (1 - .30 * band[k]))

        def uv(P, tile=tile, f=f, bk=bk):
            tv = np.clip((f[2] - P[:, 2]) / max(f[2] - bk[2], 1e-6), 0, 1)
            return A.uv(tile, np.full(len(P), .5), .30 + .6 * tv)

        back = BACK_Z[0] < z < BACK_Z[1]
        facets(crest if back else acc, [[f, l, apex], [l, bk, apex], [bk, r, apex], [r, f, apex]], m, uv,
               lambda P, col=col, m=m, hgt=hgt: col[None, :] * (.62 + .5 * np.clip((P[:, 1] - m[1]) / max(hgt, 1e-6), 0, 1))[:, None])
        if back:
            # 折れた切り株: 高さ 3 割。上の面は、斜めに割れて、暗い
            h2 = hgt * srng.uniform(.22, .38)
            t0, t1 = m + [w * .5, h2, L[k] * .10], m + [-w * .5, h2 * srng.uniform(.6, 1.0), -L[k] * .22]
            tris = [[f, l, t0], [l, bk, t1], [l, t1, t0], [bk, r, t1], [r, f, t0], [r, t0, t1], [f, t0, t0 * .5 + t1 * .5]]
            facets(stub, tris, m, lambda P, tile=tile: A.uv(tile, np.full(len(P), .5), np.full(len(P), .55)),
                   lambda P, col=col, m=m, h2=h2: col[None, :] * (.55 - .25 * np.clip((P[:, 1] - m[1]) / max(h2, 1e-6), 0, 1))[:, None])
    acc.flush(ctx, 'plate', lambda P: ctx.axial(P[:, 2]))
    shell.flush(ctx, 'shell', lambda P: ctx.axial(P[:, 2]))
    crest.flush(ctx, 'crest', lambda P: ctx.axial(P[:, 2]))
    stub.flush(ctx, 'crest_broken', lambda P: ctx.axial(P[:, 2]))


# ================================================================ 頭
ZB, ZT = 3.30, 5.30       # 頭の後ろの端と、鼻先（s = 0 と 1）
HS = np.array([-.07, 0, .08, .18, .30, .44, .54, .68, .82, .93, 1.0])
HW = np.array([.70, .80, .94, 1.07, 1.08, 1.03, .93, .75, .53, .31, .09])       # 半分の幅（上から見た輪郭）
HEQ = np.array([.80, .79, .72, .655, .625, .60, .575, .54, .51, .49, .478])   # 唇の線の高さ
RK = np.array([0, .15, .32, .48, .62, .76, .88, 1.0])
HUP = np.array([                                                               # 唇の線から上の高さ（行 = HS、列 = RK）
    [.44, .435, .42, .385, .345, .285, .21, .00],
    [.565, .558, .535, .495, .445, .37, .27, .03],
    [.59, .58, .565, .53, .46, .33, .17, .03],
    [.60, .59, .58, .565, .46, .21, .07, .03],
    [.56, .545, .54, .57, .42, .10, .05, .03],
    [.48, .465, .46, .50, .31, .07, .045, .03],
    [.37, .345, .33, .34, .15, .06, .04, .03],
    [.24, .205, .13, .085, .06, .045, .036, .03],
    [.155, .12, .07, .052, .044, .038, .032, .028],
    [.095, .07, .048, .04, .035, .031, .028, .025],
    [.04, .038, .035, .033, .031, .029, .027, .022]])
JS = np.array([.08, .18, .30, .44, .60, .80, .93, .99])
JD = np.array([.20, .25, .225, .185, .14, .085, .05, .02])                    # 下あごの深さ
_fw = PchipInterpolator(HS, HW)
_feq = PchipInterpolator(HS, HEQ)
_fjd = PchipInterpolator(JS, JD)
_SD = np.linspace(HS[0], 1, 420)
_RD = np.linspace(0, 1, 220)
_HD = PchipInterpolator(RK, PchipInterpolator(HS, HUP, axis=0)(_SD), axis=1)(_RD)
_floft = RegularGridInterpolator((_SD, _RD), _HD, bounds_error=False, fill_value=None)
EYE_R = .052


def head_w(s):
    return _fw(np.clip(s, HS[0], 1))


def head_eq(s):
    return _feq(np.clip(s, HS[0], 1))


def head_h(s, r, x, eye):
    """上面の高さ（唇の線から上。m）"""
    s = np.asarray(s, float)
    r = np.abs(np.asarray(r, float))
    s, r = np.broadcast_arrays(s, r)
    h = _floft(np.stack([np.clip(s, HS[0], 1), np.clip(r, 0, 1)], -1).reshape(-1, 2)).reshape(s.shape)
    z = ZB + (ZT - ZB) * s
    ed = np.hypot(np.abs(x) - eye[0], z - eye[2])
    return h - .050 * np.exp(-(ed / .095) ** 2)                                # 目のくぼみ


def head(ctx, rng):
    J, rest = ctx.J, ctx.rest
    eye = rest[J['eye_l']]
    ax = lambda P: ctx.axial(P[:, 2])
    jaw = lambda P: ctx.fixed('jaw', len(P))
    hd = lambda P: ctx.fixed('head', len(P))
    white = np.ones(3)
    UP, DN = np.array([0., 1, 0]), np.array([0., -1, 0])
    SH_END = ZT - (ZB + (ZT - ZB) * HS[0])                                     # 鼻先から後頭の端まで

    def top(sh, a):
        sh, a = np.broadcast_arrays(np.asarray(sh, float), np.asarray(a, float))
        z = ZT - sh
        s = (z - ZB) / (ZT - ZB)
        x = a * head_w(s)
        return np.stack([x, head_eq(s) + head_h(s, a, x, eye), z], -1)

    def top_centre(sh):
        sh = np.asarray(sh, float)
        z = ZT - sh
        return np.stack([np.zeros_like(z), head_eq((z - ZB) / (ZT - ZB)) - .3, z], -1)

    # ---- 上面: 小さな鱗が、鼻先から後ろへ重なる（原画の頭は、細かい鱗。大きいのは、目の上と後頭の角だけ）
    edges = [.012]
    while edges[-1] < SH_END - .02:
        w = float(head_w(1 - edges[-1] / (ZT - ZB)))
        edges.append(edges[-1] + float(np.clip(.085 * w + .012, .028, .085)) * rng.uniform(.9, 1.1))
    edges[-1] = SH_END
    edges = np.array(edges)
    K = len(edges) - 1
    L = np.diff(edges)
    smid = 1 - (edges[:-1] + edges[1:]) / 2 / (ZT - ZB)
    NC = 33
    b0 = np.linspace(-1, 1, NC + 1)
    midc = NC // 2
    prng = np.random.default_rng(613)

    def patches_of(k):
        s = smid[k]
        w = float(head_w(s))
        b = b0 + prng.normal(0, .016, NC + 1) + (k % 2) * (1. / NC)             # 1 行おきに、半分ずらす（瓦の並び）
        b[[0, -1]] = b0[[0, -1]]
        xb = lerp(.12, .50, sstep(.62, .30, s))                                # 目の上の稜の線（上から見た x）
        on = sstep(.68, .58, s) * sstep(.16, .24, s)
        crown = sstep(.22, .04, s)
        out = []
        for c in range(NC):
            am = (b[c] + b[c + 1]) / 2
            keel = .5 + 1.6 * np.exp(-(am * w / .05) ** 2) + 2.4 * on * np.exp(-((abs(am) * w - xb) / .05) ** 2) + .9 * crown * (abs(am) < .85)
            out.append((b[c], b[c + 1], 'd', keel))
        return out

    crng = np.random.default_rng(88)
    jit = crng.uniform(.84, 1.08, (K, NC))
    blot = crng.random((K, NC))
    patch = np.cumsum(crng.normal(0, 1, (K, NC)), axis=1)
    patch = (patch - patch.mean()) / patch.std()

    def tint_of(k, pi, kind, a):
        s = smid[k]
        col = lerp(T.C_LIGHT, T.C_MID, .40 + .25 * sstep(.6, .1, s))
        col = lerp(col, T.C_BROWN, .50 * (blot[k, pi] < .16) + .30 * sstep(.22, .0, s) + .22 * sstep(.4, 1.4, patch[k, pi]))
        col = lerp(col, T.C_OCHRE, .5 * (blot[k, pi] > .88))
        col = lerp(col, T.C_LIGHT * 1.02, .40 * sstep(.80, 1.0, abs(a)))          # 縁は砂をかぶって明るい
        return tint(col * jit[k, pi])

    def vshade(P):
        ed = np.hypot(np.abs(P[..., 0]) - eye[0], P[..., 2] - eye[2])
        return 1 - .55 * sstep(.15, .05, ed)

    acc = Acc()
    shingles(acc, top, top_centre, edges, patches_of, .085 * L, tint_of, rng, nu=2, tt=(0, .5, 1.), period=None, vshade=vshade, scallop=.26, point=1.2)
    # 正中の稜のとげ（小さい）
    for k in range(2, K, 2):
        hgt = L[k] * .75 * rng.uniform(.8, 1.2) * (1 + 1.0 * sstep(.2, .0, smid[k]))
        f = top(edges[k] + L[k] * .3, 0.) + [0, .11 * L[k] * .5, 0]
        bk = top(edges[k + 1] + L[k] * .5, 0.) + [0, .11 * L[k] * 1.4, 0]
        m = (f + bk) / 2 + [0, .01, 0]
        w = L[k] * .13
        apex = m + [0, hgt, -L[k] * .45]
        tile = T.DORSAL_TILES[int(rng.integers(len(T.DORSAL_TILES)))]
        col = tint(lerp(T.C_MID, T.C_LIGHT, .4))
        facets(acc, [[f, m + [w, 0, 0], apex], [m + [w, 0, 0], bk, apex], [bk, m - [w, 0, 0], apex], [m - [w, 0, 0], f, apex]], m,
               lambda P, tile=tile: A.uv(tile, np.full(len(P), .5), np.full(len(P), .6)),
               lambda P, col=col, m=m, hgt=hgt: col[None, :] * (.62 + .5 * np.clip((P[:, 1] - m[1]) / max(hgt, 1e-6), 0, 1))[:, None])
    # 縁の面（上面の縁 → 上あごの裏の縁）と、後頭の、首へかぶさる縁の下の面
    shv = np.linspace(.015, SH_END, 110)
    rim_tile = T.DORSAL_TILES[3]
    for d in (1, -1):
        e = top(shv, float(d))
        low = e.copy()
        low[:, 1] = head_eq(1 - shv / (ZT - ZB)) - .014
        tg = np.gradient(e, axis=0)
        nrm = unit(np.stack([d * np.abs(tg[:, 2]), np.zeros(len(shv)), d * tg[:, 0] * np.sign(tg[:, 2])], -1) + [d * .2, 0, 0])
        uvr = A.uv(rim_tile, np.r_[np.full(len(shv), .3), np.full(len(shv), .7)], np.r_[(shv * 3) % 1 * .5 + .3, (shv * 3) % 1 * .5 + .3])
        acc.put(np.vstack([e, low]), np.vstack([nrm, nrm]), uvr, tint(T.C_MID * .8), gfaces(2, len(shv)))
    av = np.linspace(-1, 1, 41)
    front = top(.012, av)
    flow = front.copy()
    flow[:, 1] = head_eq(1.) - .016
    flow[:, 2] -= .012
    acc.put(np.vstack([front, flow]), np.tile([0, 0, 1.], (82, 1)), A.uv(rim_tile, np.r_[av, av] * .3 + .5, np.r_[np.full(41, .4), np.full(41, .6)]), tint(T.C_MID * .8), gfaces(2, 41))
    back = top(SH_END, av)
    inner = back.copy()
    inner[:, 1] = head_eq(HS[0]) + (inner[:, 1] - head_eq(HS[0])) * .5
    inner[:, 0] *= .7
    inner[:, 2] += .05
    acc.put(np.vstack([back, inner]), np.tile([0, -.3, -1.], (82, 1)), A.uv(rim_tile, np.r_[av, av] * .3 + .5, np.r_[np.full(41, .4), np.full(41, .6)]), tint(T.C_BROWN * .6), gfaces(2, 41))
    # 縁のぎざぎざ（外へ向いて、後ろへ倒れた、三角の鱗）
    for d in (1, -1):
        sh = .05
        while sh < SH_END - .25:
            s = 1 - sh / (ZT - ZB)
            sz = lerp(.07, .18, sstep(.95, .25, s)) * rng.uniform(.8, 1.2)
            p0, p1 = top(sh - sz * .5, float(d)), top(sh + sz * .5, float(d))
            pm = (p0 + p1) / 2
            out = unit(np.array([d * abs(p1[2] - p0[2]), 0, d * (p1[0] - p0[0]) * np.sign(p1[2] - p0[2])]))
            if out[0] * d < 0:
                out = -out
            apex = pm + out * sz * 1.05 + [0, -.01, -sz * .6]
            low = pm + [0, -.048, 0] - out * .012
            hi = pm + [0, .03, 0] - out * .06
            tile = T.DORSAL_TILES[int(rng.integers(len(T.DORSAL_TILES)))]
            col = tint(lerp(T.C_LIGHT, T.C_MID, rng.uniform(.2, .7)))
            facets(acc, [[p0, hi, apex], [hi, p1, apex], [p1, low, apex], [low, p0, apex]], pm - out * .02,
                   lambda P, tile=tile, pm=pm, out=out, sz=sz: A.uv(tile, np.full(len(P), .5), .45 + .5 * np.clip((P - pm) @ out / sz, 0, 1)),
                   lambda P, col=col, pm=pm, out=out, sz=sz: col[None, :] * (.7 + .4 * np.clip((P - pm) @ out / sz, 0, 1))[:, None])
            sh += sz * rng.uniform(.8, 1.0)
    # 後頭の角・ほおのとげ（割れた岩のような、後ろへ倒れた板。原画の頭の、いちばん大きな形）
    hc = tint(lerp(T.C_MID, T.C_LIGHT, .45))
    for d in (1, -1):
        for (bx, by, bz, ax_, ln, wd, th) in [
                (.84, .92, 3.56, (.50, .32, -1), .66, .34, .15),       # 後ろの角の、大きな角
                (.44, 1.16, 3.66, (.12, .46, -1), .62, .28, .14),      # 頭頂
                (.21, 1.18, 3.54, (.04, .42, -1), .50, .24, .12),      # 内側
                (1.02, .74, 3.62, (.62, .05, -1), .34, .20, .09),      # ほお
                (1.04, .70, 3.84, (.66, -.02, -1), .24, .15, .07),
                (.63, 1.07, 3.38, (.3, .25, -1), .36, .22, .11),       # うなじの列
                (.40, 1.15, 3.33, (.12, .3, -1), .32, .20, .10)]:
            shard(acc, (d * bx, by, bz), (d * ax_[0], ax_[1], ax_[2]), (d, 0, .2), ln * rng.uniform(.92, 1.08), wd, th, rng, hc * rng.uniform(.82, 1.05))
    shard(acc, (0, 1.19, 3.44), (0, .46, -1), (1, 0, 0), .38, .2, .12, rng, hc)
    for d in (1, -1):
        for (bx, by, bz, ax_, ln, wd, th) in [(.56, 1.19, 3.12, (.2, .42, -1), .40, .24, .12), (.26, 1.30, 3.05, (.06, .5, -1), .44, .24, .12), (.74, .98, 3.16, (.4, .2, -1), .32, .2, .1)]:
            shard(acc, (d * bx, by, bz), (d * ax_[0], ax_[1], ax_[2]), (d, 0, .2), ln * rng.uniform(.9, 1.1), wd, th, rng, hc * rng.uniform(.8, 1.0))
    acc.flush(ctx, 'plate', ax)
    # 目の上の張り出し（まゆの骨に付く）: 稜に沿って後ろへ倒れた 3 枚。いちばん後ろは、長い角
    for d, sfx in ((1, 'l'), (-1, 'r')):
        acc = Acc()
        for (bx, by, bz, ax_, ln, wd, th) in [(.44, 1.05, 4.40, (.30, .16, -1), .34, .20, .12), (.50, 1.095, 4.20, (.32, .20, -1), .44, .25, .15), (.53, 1.13, 3.96, (.26, .32, -1), .68, .30, .19)]:
            shard(acc, (d * bx, by, bz), (d * ax_[0], ax_[1], ax_[2]), (d, -.3, .3), ln, wd, th, rng, hc * .95, n=6, belly=.85, bend=(0, .06, 0))
        acc.flush(ctx, 'plate', lambda P, sfx=sfx: ctx.fixed('brow_' + sfx, len(P)))

    # ---- 上あごの裏（口の中）
    acc = Acc()
    sp = np.linspace(.10, .97, 70)
    rp = np.linspace(-1, 1, 41)
    S2, R2 = np.meshgrid(sp, rp, indexing='ij')
    Pp = np.stack([R2 * head_w(S2), head_eq(S2) - .014 + .075 * (1 - R2 ** 2) * sstep(1.02, .7, S2), ZB + (ZT - ZB) * S2], -1)
    acc.put(Pp, gnormals(Pp, DN), np.stack([Pp[..., 0] * 1.6, Pp[..., 2] * 1.6], -1), white, gfaces(len(sp), len(rp)))
    acc.flush(ctx, 'mouth', ax)
    # のどの奥（暗い壁）
    th_ = np.linspace(0, PI, 17)
    wall = np.stack([np.cos(th_) * .62, .66 + np.sin(th_) * .07, np.full(17, 3.56)], -1)
    wall2 = np.stack([np.cos(th_) * .62, .66 - np.sin(th_) * .22, np.full(17, 3.56)], -1)
    dk = Acc()
    dk.put(np.vstack([wall, wall2]), np.tile([0, 0, 1.], (34, 1)), np.zeros((34, 2)), white, gfaces(2, 17))
    dk.flush(ctx, 'dark', hd)

    # ---- のど（下あごの付け根より後ろ。首へつながる）
    acc = Acc()
    st = np.linspace(HS[0], .24, 22)
    rt = np.linspace(-1, 1, 41)
    S3, R3 = np.meshgrid(st, rt, indexing='ij')
    Dt = PchipInterpolator([HS[0], 0, .1, .24], [.30, .345, .33, .25])(S3)
    Pt = np.stack([R3 * head_w(S3) * .97, head_eq(S3) - Dt * np.sqrt(np.clip(1 - R3 ** 2, 0, 1)), ZB + (ZT - ZB) * S3], -1)
    cream = np.clip(lin(T.C_CREAM * .93) / lin(T.C_CREAM), 0, 1)
    acc.put(Pt, gnormals(Pt, DN), np.stack([Pt[..., 0] * 1.1, Pt[..., 2] * 1.1], -1), cream, gfaces(len(st), len(rt)))
    acc.flush(ctx, 'skin', ax)

    # ---- 下あご（外・内）と舌
    acc = Acc()
    sj = np.linspace(.09, .975, 96)
    rj = np.linspace(-1, 1, 61)
    S4, R4 = np.meshgrid(sj, rj, indexing='ij')
    Wj = np.maximum(head_w(S4) - .03, .004) * sstep(.978, .93, S4) + .002
    Dj = _fjd(np.clip(S4, JS[0], JS[-1]))
    Pj = np.stack([R4 * Wj, head_eq(S4) - .022 - Dj * np.clip(1 - np.abs(R4) ** 2.4, 0, 1) ** .55, ZB + (ZT - ZB) * S4], -1)
    side = np.clip(np.abs(R4), 0, 1)
    jc = lerp(np.clip(lin(T.C_LIGHT * .9) / lin(T.C_CREAM), 0, 1), np.clip(lin(T.C_MID * .92) / lin(T.C_CREAM), 0, 1), sstep(.55, 1, side)[..., None])
    acc.put(Pj, gnormals(Pj, DN), np.stack([Pj[..., 0] * 1.1, Pj[..., 2] * 1.1], -1), jc, gfaces(len(sj), len(rj)))
    acc.flush(ctx, 'skin', jaw)
    acc = Acc()
    Pf = np.stack([R4 * Wj, head_eq(S4) - .022 - .04 * (1 - R4 ** 2), ZB + (ZT - ZB) * S4], -1)
    acc.put(Pf, gnormals(Pf, UP), np.stack([Pf[..., 0] * 1.6 + .37, Pf[..., 2] * 1.6], -1), white * .92, gfaces(len(sj), len(rj)))
    acc.flush(ctx, 'mouth', jaw)
    acc = Acc()
    tn = rest[J['tongue']]
    th2, ph2 = np.meshgrid(np.linspace(.02, PI - .02, 14), np.linspace(0, 2 * PI, 21), indexing='ij')
    q = np.stack([np.sin(th2) * np.cos(ph2), np.cos(th2), np.sin(th2) * np.sin(ph2)], -1)
    shape = np.array([.27, .05, .62])
    Pg = np.stack([q[..., 0] * shape[0] * (1 - .55 * sstep(-.2, 1, q[..., 2])), q[..., 1] * shape[1] * (1 - .4 * sstep(0, 1, q[..., 2])), q[..., 2] * shape[2]], -1) + [0, tn[1] + .085, tn[2] + .16]
    acc.put(Pg, unit(q / shape), np.stack([ph2 / PI, th2 / PI], -1), np.array([1., .86, .84]), gfaces(14, 21))
    acc.flush(ctx, 'mouth', lambda P: ctx.fixed('tongue', len(P)))

    # ---- 歯（口を閉じると、下あごの中に隠れる）
    up_t, lo_t = Acc(), Acc()
    for d in (1, -1):
        sv = .22
        while sv < .90:
            ln = lerp(.07, .10, sstep(.4, .8, sv)) * sstep(.93, .84, sv) ** .5 * rng.uniform(.75, 1.25)
            z = ZB + (ZT - ZB) * sv
            x = d * max(float(head_w(sv)) - .14, .012)
            y = float(head_eq(sv)) - .012
            cone(up_t, (x, y, z), (x * .985, y - ln, z - .02), ln * .28, np.array([.5, .2]), np.ones(3))
            sv2 = sv + .5 * .062 / (ZT - ZB)
            x2 = d * max(float(head_w(sv2)) - .17, .010)
            y2 = float(head_eq(sv2)) - .05
            cone(lo_t, (x2, y2, ZB + (ZT - ZB) * sv2), (x2 * .985, y2 + ln * .85, ZB + (ZT - ZB) * sv2 - .015), ln * .25, np.array([.5, .2]), np.ones(3))
            sv += .062 / (ZT - ZB) * rng.uniform(.9, 1.2)
    up_t.flush(ctx, 'tooth', ax)
    lo_t.flush(ctx, 'tooth', jaw)

    # ---- 目とまぶた（目は小さく、くぼみの奥。まぶたは、まばたきで z 軸まわりに回って目へかぶさる）
    for d, sfx in ((1, 'l'), (-1, 'r')):
        e = rest[J['eye_' + sfx]]
        g = unit(np.array([d * 1., .20, .30]))
        rgt = unit(np.cross([0, 1, 0], g))
        upv = np.cross(g, rgt)
        cen = e - g * .034
        th3, ph3 = np.meshgrid(np.linspace(0, 1.75, 14), np.linspace(0, 2 * PI, 25), indexing='ij')
        q = np.sin(th3)[..., None] * (np.cos(ph3)[..., None] * rgt + np.sin(ph3)[..., None] * upv) + np.cos(th3)[..., None] * g
        acc = Acc()
        uvq = np.stack([.5 + .62 * np.sin(th3) * np.cos(ph3) * d, .5 - .62 * np.sin(th3) * np.sin(ph3)], -1)
        acc.put(cen + q * EYE_R, q, np.clip(uvq, .01, .99), white, gfaces(14, 25))
        acc.flush(ctx, 'eye', lambda P, sfx=sfx: ctx.fixed('eye_' + sfx, len(P)))
        la = unit(upv * .84 + g * .54)
        lr = unit(np.cross(la, g))
        lf = np.cross(la, lr)
        th4, ph4 = np.meshgrid(np.linspace(0, 1.12, 9), np.linspace(0, 2 * PI, 21), indexing='ij')
        ql = np.sin(th4)[..., None] * (np.cos(ph4)[..., None] * lr + np.sin(ph4)[..., None] * lf) + np.cos(th4)[..., None] * la
        acc = Acc()
        acc.put(cen + ql * (EYE_R * 1.16), ql, np.stack([ph4 / PI * .2, th4 * .2], -1), np.clip(lin(T.C_BROWN) / lin(T.C_CREAM), 0, 1), gfaces(9, 21))
        acc.flush(ctx, 'skin', lambda P, sfx=sfx: ctx.fixed('lid_' + sfx, len(P)))

    # ---- 結晶（控えめ。原画の、後頭の透明なかけら）
    acc = Acc()
    for (bx, by, bz, ax_, ln, wd) in [(.50, 1.16, 3.30, (.45, .8, -.5), .22, .07), (.57, 1.12, 3.24, (.7, .55, -.6), .14, .05), (-.48, 1.15, 3.27, (-.5, .8, -.45), .16, .055)]:
        axis = unit(np.asarray(ax_, float))
        side = unit(np.cross(axis, [0, 0, 1.]))
        up = np.cross(axis, side)
        base = np.array([bx, by, bz])
        ang = np.linspace(0, 2 * PI, 6, endpoint=False)
        ring0 = base + (np.cos(ang)[:, None] * side + np.sin(ang)[:, None] * up) * wd / 2
        ring1 = ring0 + axis * ln * .72
        tip = base + axis * ln
        tris = []
        for i in range(6):
            k = (i + 1) % 6
            tris += [[ring0[i], ring0[k], ring1[i]], [ring0[k], ring1[k], ring1[i]], [ring1[i], ring1[k], tip]]
        facets(acc, tris, base + axis * ln * .3, np.zeros((54, 2)), white)
    acc.flush(ctx, 'crystal', ax)


# ================================================================ 前脚
def limbs(ctx, rng):
    J, rest = ctx.J, ctx.rest
    for sfx, d in (('l', 1), ('r', -1)):
        names = [n + '_' + sfx for n in ['shoulder', 'upper', 'elbow', 'wrist', 'palm']]
        cs = [(d * .46, 1.02, 2.04), *rest[[J[n] for n in names]], (d * 1.735, .165, 2.74)]
        rx = [.30, .40, .42, .37, .30, .37, .28]
        ry = [.32, .42, .41, .35, .25, .15, .095]
        base, centre, length, fr = curve_tube(cs, rx, ry)
        edges = [0.]
        while edges[-1] < 1:
            rm = float(fr(min(edges[-1], 1)).mean())
            edges.append(edges[-1] + float(np.clip(.58 * rm, .07, .24)) / length * rng.uniform(.9, 1.1))
        edges[-1] = 1.0
        if edges[-1] - edges[-2] < .03:
            edges.pop(-2)
        edges = np.array(edges)
        K = len(edges) - 1
        NA = 11
        b = np.linspace(-PI, PI, NA + 1) + PI / NA
        prng = np.random.default_rng(40 + (d > 0))

        def patches_of(k, b=b, NA=NA, prng=prng):
            bb = b + prng.normal(0, .05, NA + 1)
            bb[-1] = bb[0] + 2 * PI
            return [(bb[c], bb[c + 1], 'd', (1.2 if c == NA // 2 else .6)) for c in range(NA)]

        crng = np.random.default_rng(77 + (d > 0))
        jit = crng.uniform(.84, 1.08, (K, NA))
        blot = crng.random((K, NA))

        def tint_of(k, pi, kind, a, jit=jit, blot=blot):
            a = abs((a + PI) % (2 * PI) - PI)
            col = lerp(T.C_LIGHT, T.C_MID, .55)
            col = lerp(col, T.C_BROWN, .5 * (blot[k, pi] < .25) + .25 * sstep(1.4, .3, a))
            col = lerp(col, T.C_CREAM * .95, .5 * sstep(2.0, 2.9, a))
            return tint(col * jit[k, pi])

        acc = Acc()
        shingles(acc, base, centre, edges, patches_of, .14 * np.diff(edges) * length, tint_of, rng, nu=5, tt=(0, .3, .6, .85, 1.))
        acc.flush(ctx, 'plate', lambda P, names=names: ctx.segment_weight(P, names))
        # 指 5 本（外の 1 本は、手のひらに付く）と爪
        fingers = []
        for i in range(4):
            q, v = rest[J[f'digit_{i + 1}_{sfx}']], rest[J[f'claw_{i + 1}_{sfx}']]
            fingers.append((np.array([d * (1.49 + i * .15), .215, 2.42]), q + [0, .02, 0], v + [0, .05, .02], ['palm_' + sfx, f'digit_{i + 1}_{sfx}', f'claw_{i + 1}_{sfx}'], f'claw_{i + 1}_{sfx}', 1.0))
        fingers.append((np.array([d * 1.98, .2, 2.36]), np.array([d * 2.13, .17, 2.50]), np.array([d * 2.20, .15, 2.68]), None, 'palm_' + sfx, .78))
        for (p0, p1, p2, wn, cb, sc) in fingers:
            fb, fcn, fl, ffr = curve_tube([p0, p1, p2], np.array([.135, .125, .108]) * sc, np.array([.12, .112, .10]) * sc)
            fe = np.linspace(0, 1, 6)
            NF = 7
            fbd = np.linspace(-PI, PI, NF + 1) + PI / NF
            acc = Acc()
            shingles(acc, fb, fcn, fe, lambda k, fbd=fbd, NF=NF: [(fbd[c], fbd[c + 1], 'd', .7) for c in range(NF)], .15 * np.diff(fe) * fl,
                     lambda k, pi, kind, a: tint(lerp(T.C_LIGHT, T.C_MID, .7) * (.86 + .14 * ((k + pi) % 2))), rng, nu=3, tt=(0, .4, .8, 1.))
            acc.flush(ctx, 'plate', (lambda P, wn=wn: ctx.segment_weight(P, wn)) if wn else (lambda P, cb=cb: ctx.fixed(cb, len(P))))
            # 爪: 根元は太く、前へ伸びて、下へ強く曲がる
            ln = .46 * sc
            dirf = p2 - p1
            dirf[1] = 0
            dirf = unit(dirf)
            c0 = p2 - dirf * .08 + [0, .04 * sc, 0]
            pts = []
            for t in np.linspace(0, 1, 6):
                ang = 1.3 * t ** 1.25
                pts.append(c0 + dirf * (ln * np.sin(ang) / 1.3 * 1.02) + np.array([0, -ln * (1 - np.cos(ang)) / 1.3, 0]))
            cbase, ccen, cl, cfr = curve_tube(pts, np.array([.085, .083, .070, .052, .030, .004]) * sc, np.array([.108, .104, .088, .064, .036, .004]) * sc)
            ss, aa = np.meshgrid(np.linspace(0, 1, 15), np.linspace(-PI, PI, 13), indexing='ij')
            acc = Acc()
            acc.put(cbase(ss, aa), base_normal(cbase, ccen, ss, aa), np.stack([(aa + PI) / (2 * PI), ss * .98 + .01], -1), np.ones(3), gfaces(15, 13))
            acc.flush(ctx, 'claw', lambda P, cb=cb: ctx.fixed(cb, len(P)))


# ================================================================ まとめ
def build(ctx):
    """ctx: J・rest・add・axial・segment_weight・fixed（build_delvas.py のもの）。戻り値は、材質の表"""
    rng = np.random.default_rng(291126)
    body(ctx, rng)
    head(ctx, rng)
    limbs(ctx, rng)
    plate = T.plate_atlas()
    return {
        'plate': dict(tex=plate, rough=1., nscale=1.0, ao=.9),
        'shell': dict(tex=plate, rough=1., nscale=1.0, ao=.9),               # 絵は plate と同じもの（GLB の中でも共有する）
        'crest': dict(tex=plate, rough=1., nscale=1.0, ao=.9),
        'crest_broken': dict(tex=plate, rough=1., nscale=1.0, ao=.9),
        'skin': dict(tex=T.skin_tile(), rough=1., nscale=.9, ao=.8),
        'claw': dict(tex=T.claw_map(), rough=1., nscale=.8, ao=.6),
        'mouth': dict(tex=T.mouth_map(), rough=1., nscale=.8, ao=.7, emissive=[.05, .018, .016]),     # 影の中でも、肉の色に見える
        'eye': dict(tex=T.eye_map(), rough=1., nscale=.2, ao=0., glow=.42),          # 目の上の陰の中でも、琥珀色に見える（絵の色で、弱く光る）
        'tooth': dict(color=[.86, .80, .66, 1], rough=.42),
        'dark': dict(color=[.03, .02, .016, 1], rough=.9),
        'crystal': dict(color=[.72, .80, .80, 1], rough=.18),
    }
