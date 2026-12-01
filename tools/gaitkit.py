"""脚の歩みの共通の決まり（Kari（Claude）。v0.116.0。D-225。docs/spec.md の 50.1）。

利用者の指示（2026-12-01「動物としておかしくない動きに仕上げて」）で、歩き・走りの足の運びを、ここ 1 か所の作りへそろえた。
それまでの作り（足の前後 = cos、上下 = sin の上半分）では、地面に着いている間に足が体に対して前へ動き、体は前へ進むので、
足が地面を前へ滑っていた（後ろ向きの歩き）。

1 周（u = 0〜1）を、足が地面に着いている「支え」（0〜duty）と、上げて前へ運ぶ「振り」（duty〜1）に分ける。
- 支え: 足は体に対して、前の端 +S から後ろの端 −S へ、同じ速さで下がる（= 地面の上では止まっている）。
- 振り: 足を上げ（弧 lift）、後ろの端から前の端へ、速く戻す。
体が 1 周で進む距離（描画の歩幅 STRIDE）は 2S ÷ duty（支えの間に、足が体に対して下がる長さを、支えの時間で進む）。
"""
import math

import numpy as np


def smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def step(u, duty, half, lift):
    """1 周のうち u（0〜1）の所の、足の前後（+ が前）と上下の動き。half = S（歩幅の半分の、足の動く長さ m）"""
    u %= 1.0
    if u < duty:
        return -0.0 * lift, half - 2 * half * (u / duty)
    s = (u - duty) / (1 - duty)
    return lift * math.sin(math.pi * s), -half + 2 * half * smooth(s)


def stride(half, duty):
    """描画の歩幅（1 周で体が進む距離 m）"""
    return 2 * half / duty


# 歩み方: 脚の名前 → 1 周の中で足を着く時（0〜1）と、支えの割合
# 四足（前 fore・後 hind）。歩き = 後左 → 前左 → 後右 → 前右（横の順の歩き）。速歩 = 対角の 2 本ずつ。駆け = 後ろの 2 本 → 前の 2 本
QUAD = {
    'walk': ({('hind', 'l'): 0.0, ('fore', 'l'): 0.25, ('hind', 'r'): 0.5, ('fore', 'r'): 0.75}, 0.68),
    'trot': ({('fore', 'l'): 0.0, ('hind', 'r'): 0.0, ('fore', 'r'): 0.5, ('hind', 'l'): 0.5}, 0.52),
    'sprint': ({('hind', 'l'): 0.0, ('hind', 'r'): 0.08, ('fore', 'r'): 0.45, ('fore', 'l'): 0.53}, 0.40),
}


def quad_offsets(kind, u, half, lift):
    """四足の歩み: 脚ごとの (上下, 前後)"""
    table, duty = QUAD[kind]
    return {lg: step(u + 1 - ph, duty, half, lift) for lg, ph in table.items()}


def leg_offset(off_y, off_z):
    return np.array([0.0, off_y, off_z])


def curve_at(keys, t):
    """技の移動の曲線（[[tick, 距離], …]。区間は直線）の、tick t の距離。外は端の値"""
    ks = [k for k in keys]
    if t <= ks[0][0]: return ks[0][1]
    for (t0, d0), (t1, d1) in zip(ks, ks[1:]):
        if t <= t1:
            return d0 + (d1 - d0) * (t - t0) / max(t1 - t0, 1e-9)
    return ks[-1][1]


def travel_steps(t, s, cycle, phases, duty, lift, min_step=.25):
    """技で体が進む（後ろへ下がる）間の足の運び（v0.116.0。D-225）。s(t) = その tick までに体が進んだ距離（m。前が +）。
    足は、支えの間はワールドで止まり（体に対して、進んだ分だけ後ろへ）、振りで次の着く所へ運ぶ。着く所は、その支えの真ん中の時の体の位置の下。
    体が進まなければ、足は動かない（上げもしない）。返り値: 脚ごとの (上下, 前後)。phases = 脚 → 1 周の中で着く時（0〜1）"""
    out = {}
    for lg, ph in phases.items():
        x = t / cycle - ph
        k = math.floor(x)
        u = x - k
        mid = lambda kk: s((kk + ph + duty / 2) * cycle)
        if u < duty:
            out[lg] = (0.0, mid(k) - s(t))
        else:
            p0, p1 = mid(k), mid(k + 1)
            w = (u - duty) / (1 - duty)
            gap = abs(p1 - p0)
            y = lift * math.sin(math.pi * w) * min(1.0, gap / min_step)
            out[lg] = (y, p0 + (p1 - p0) * smooth(w) - s(t))
    return out
