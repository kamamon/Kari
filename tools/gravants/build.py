#!/usr/bin/env python3
"""石鎧獣グラバンツ（No.8。v0.106.0。D-215。docs/spec.md の 43 章）の体・骨・動き・戦闘データを作る（npm run gravants:build / gravants:bake）。

元:
  art-source/monster/gravants/hi3d/gravants_hi3d_source.glb … 利用者が Hi3D で作ったモデル（添付の「Hi3D_8石鎧獣.glb」のまま。骨の無い静止モデル・
                                                            200 万三角形・絵 8192 px × 2 = 色と、粗さ／金属。SHA-256 を照合する）
  art-source/monster/gravants/hi3d/gravants_hi3d_mesh.npz      … 上を 50 万三角形へ減らした形（通常）
  art-source/monster/gravants/hi3d/gravants_hi3d_game_mesh.npz … 上を 20 万三角形へ減らした形（?gravantsQuality=game）
     どちらも、頂点は元の位置のまま（絵の位置も同じ）。作るには pymeshlab が要るので、`--reduce` で手元だけで作り、結果を入れてある

骨・動き・技・当たりの組み立ては、ChatGPT の Pull Request #62（下書き。マージしていない）の tools/rank3/build.py の、
断角獣グラバンツの所を写して、このモデルに合わせ直したもの（骨 44 の名前と親子・動き 27 の名前と長さ・技 9 の値は #62 のまま）。
変えた所（Claude）:
  - 骨の基準の位置は、Hi3D のモデルを測った値（下の JOINTS。モデルの単位 = 全長 1）。全長は LENGTH m（モデルの全長 1 を、その長さへ）
  - 体は、#62 の計算で作る形ではなく、Hi3D のモデル。重みは、骨の線への近さと、部位の決まり（脚の筒・角・下あご・尾）で決めて、皮の上でならす
  - 部位の当たりの形・技の軌道の向き・押し合いの円・体の円は、このモデルの形に合わせた（下の PARTS・ATTACKS・COLLISION）
  - 動きは、#62 の振り付けに、尾の揺れ・歩きの胴の揺れ・咆哮の伸び上がりを足した。下あごは、口を少しだけ開く（モデルの口は閉じていて、口の中が無い）
  - 角を壊すと、角の骨を縮める（描画 src/render/gravantsRig.ts）。角だけ、材質を分けてある（名前 horn。色をくすませる）

出力（リポジトリに入れない。npm run gravants:build が作る）:
  public/assets/models/monsters/gravants_hi3d.glb       … 通常（50 万三角形・絵 4096）
  public/assets/models/monsters/gravants_hi3d_game.glb  … 軽い版（20 万三角形・絵 2048）
--bake: public/data の monsters/gravants.json・actions/gravants.json・tracks/gravants.json・curves_gravants.json・follow/gravants.json も書く（手で編集しない）
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import pathlib
import struct
import sys

import numpy as np
from PIL import Image
from scipy import sparse
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import gaitkit  # noqa: E402

Image.MAX_IMAGE_PIXELS = None
ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC_DIR = ROOT / 'art-source/monster/gravants/hi3d'
SRC = SRC_DIR / 'gravants_hi3d_source.glb'
SRC_SHA = 'b12025a08ec8fc7c6d1997ad59099b0cceee86a6fffdd39ba75701a6d4615026'
MESHES = {'hd': SRC_DIR / 'gravants_hi3d_mesh.npz', 'game': SRC_DIR / 'gravants_hi3d_game_mesh.npz'}
OUT_DIR = ROOT / 'public/assets/models/monsters'
OUTS = {'hd': (OUT_DIR / 'gravants_hi3d.glb', 4096, 2048), 'game': (OUT_DIR / 'gravants_hi3d_game.glb', 2048, 1024)}
MID = 'monster.gravants'
PX = 'gv_'

# ---------------------------------------------------------------- 大きさ
# モデルは、全長（z）1・全幅 0.61・全高 0.636。全長 7.5m にする（全幅 約 4.6m・角の先まで 約 4.8m。背の甲羅の頂 約 4.7m）
LENGTH = 7.5

# ---------------------------------------------------------------- 骨の基準の位置（モデルの単位。+X 左・+Y 上・+Z 頭。地面 y = 0、左右の中心 x = 0、前後の中心 z = 0）
# 甲羅の下の胴・首・頭は、横から見た輪郭の中心。脚は、高さごとの脚の柱の断面の中心（左。右は x を反転）
JOINTS = {
    'root': (0, 0, 0), 'body': (0, .40, -.02), 'chest': (0, .40, .16), 'pelvis': (0, .37, -.22),
    'head': (0, .36, .30), 'jaw': (0, .295, .32), 'horn': (0, .43, .42),
    'tail0': (0, .25, -.31), 'tail1': (0, .19, -.36), 'tail2': (0, .13, -.41), 'tail3': (0, .085, -.45), 'tail4': (0, .045, -.48),
    'eye': (.068, .375, .39),
    'fore': [(.19, .27, .17), (.21, .15, .20), (.205, .06, .225), (.20, .02, .235)],
    'hind': [(.14, .26, -.17), (.15, .15, -.19), (.145, .06, -.28), (.145, .02, -.265)],
}
SNOUT = (0, .32, .48)       # 鼻先（頭の骨の線の先）
CHIN = (0, .25, .45)        # あご先（下あごの骨の線の先）
HORN_TIP = (0, .636, .33)   # 角の先（角は鼻の上から上へ、後ろへ反る）
TAIL_TIP = (0, .01, -.50)
LEG_R = {'fore': .072, 'hind': .078}   # 脚の筒の太さ（これより内は脚に付ける。モデルの単位）
LEG_TOP = .255                          # これより上は、脚に付けない（甲羅のすそは胴のまま）
FOOT_Y = 0.12                           # 足の骨の高さの下限（m。立った姿で 0.15）

# ---------------------------------------------------------------- 骨（名前と親子は #62 の断角獣のまま。44）
def skeleton():
    S = LENGTH
    B, J = [], {}

    def bone(n, p, v):
        J[n] = len(B)
        B.append((n, J[p] if p else -1, np.array(v, float) * S))
    for n, p in [('root', None), ('body', 'root'), ('chest', 'body'), ('pelvis', 'body'), ('head', 'chest'), ('jaw', 'head'), ('horn', 'head')]:
        bone(n, p, JOINTS[n])
    for i in range(5):
        bone(f'tail{i}', f'tail{i - 1}' if i else 'pelvis', JOINTS[f'tail{i}'])
    for s, d in (('l', 1), ('r', -1)):
        ex, ey, ez = JOINTS['eye']
        bone('eye_' + s, 'head', (d * ex, ey, ez))
        bone('lid_' + s, 'eye_' + s, (d * ex, ey, ez))
        for k in ('fore', 'hind'):
            ns = [f'{k}_{n}_{s}' for n in ('upper', 'elbow', 'wrist', 'foot')]
            for i, v in enumerate(JOINTS[k]):
                bone(ns[i], ns[i - 1] if i else ('chest' if k == 'fore' else 'pelvis'), (d * v[0], v[1], v[2]))
            fx, _, fz = JOINTS[k][-1]
            toe_z = fz + (.055 if k == 'fore' else .06)
            for i in range(3):
                bone(f'{k}_toe{i}_{s}', ns[-1], (d * fx + (i - 1) * .04, .012, toe_z - abs(i - 1) * .012))
    return B, J


B, J = skeleton()
NAMES = [b[0] for b in B]
PAR = [b[1] for b in B]
REST = np.array([b[2] for b in B])
LOCAL = np.array([p - REST[pa] if pa >= 0 else p for _, pa, p in B])
assert len(B) == 44, len(B)

# ---------------------------------------------------------------- 技（#62 の断角獣の値。軌道の骨とベクトル・太さは、このモデルに合わせた）
# 名前, 長さ, 当たりの始め・終わり, 威力, 後隙に狙える部位（肩押しは、#62 の頭を左前脚へ = 頭の下の端が 1.6m より高い）, 軌道の骨, 骨からのベクトル (m), 太さ (m), 進む距離 (m), AI の間合い（最小・最大）, 角度, 待ち
ATTACKS = [
    ('horn_upper', 174, 54, 72, 30, 'fore_l', 'horn', (0, 1.35, .55), .72, 1, 0, 7.3, 48, 230),
    ('horn_sweep_l', 180, 54, 84, 26, 'fore_l', 'horn', (0, 1.0, .9), .72, 0, 0, 6.5, 95, 250),
    ('horn_sweep_r', 180, 54, 84, 26, 'fore_l', 'horn', (0, 1.0, .9), .72, 0, 0, 6.5, 95, 250),
    ('charge', 222, 66, 132, 36, 'fore_l', 'chest', (0, -.55, 2.4), 1.45, 10, 7, 18, 26, 510),
    ('stomp_l', 174, 60, 78, 29, 'fore_l', 'fore_foot_l', (0, 0, .45), 1.0, 0, 0, 5, 100, 310),
    ('stomp_r', 174, 60, 78, 29, 'fore_r', 'fore_foot_r', (0, 0, .45), 1.0, 0, 0, 5, 100, 310),
    ('kick_l', 162, 48, 66, 25, 'hind', 'hind_foot_l', (0, 0, -1.1), .8, 0, 0, 5.5, 180, 260),
    ('kick_r', 162, 48, 66, 25, 'hind', 'hind_foot_r', (0, 0, -1.1), .8, 0, 0, 5.5, 180, 260),
    ('shoulder_ram', 180, 60, 90, 28, 'fore_l', 'chest', (0, -.2, 1.9), 1.55, 3.8, 2, 9, 42, 350),
]
ATK = {a[0]: a for a in ATTACKS}
DURS = dict(idle=180, walk=78, run=54, limp=108, turn_l=84, turn_r=84, pivot_l=120, pivot_r=120, roar=126, flinch_body=60, topple=196, stun=144,
            sleep=180, trap=120, paralysis=90, death=180, capture=140, fatigue=144)
DURS.update({a[0]: a[1] for a in ATTACKS})


def smooth(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


# 歩みの足の動く長さの半分（m）。描画の歩幅（src/render/gravantsRig.ts の STRIDE）は STRIDE の値
LOCO_HALF = {'walk': .75, 'run': .95, 'limp': .5}
STRIDE = {'walk': round(gaitkit.stride(.75, gaitkit.QUAD['walk'][1]), 3), 'run': round(gaitkit.stride(.95, gaitkit.QUAD['trot'][1]), 3),
          'limp': round(gaitkit.stride(.5, gaitkit.QUAD['walk'][1]), 3)}


def _align(a, b):
    a = a / np.linalg.norm(a); b = b / np.linalg.norm(b)
    v = np.cross(a, b); c = float(np.clip(a @ b, -1, 1))
    if np.linalg.norm(v) < 1e-9: return Rotation.identity()
    return Rotation.from_rotvec(v / np.linalg.norm(v) * math.acos(c))


def leg_ik(k, s, target_foot, E, W):
    """脚（付け根 upper → 肘 elbow → 手首 wrist → 足 foot）の足を target_foot（ワールド）へ置く: 付け根と肘の回転を解き、
    足首から先は、体の傾きによらず基準の向き（足の裏を地面へ）。E（ローカルのオイラー角）を書き換える"""
    up, el, wr, ft = (J[f'{k}_{x}_{s}'] for x in ('upper', 'elbow', 'wrist', 'foot'))
    pa = PAR[up]
    Rp = W[pa][:3, :3]; Pp = W[pa][:3, 3]
    hip = LOCAL[up]                                      # 親の座標での付け根
    tw = target_foot - (REST[ft] - REST[wr])             # 足首の行き先（足は足首の真下のまま）
    tgt = Rp.T @ (tw - Pp)                               # 親の座標へ
    knee0, end0 = LOCAL[el], LOCAL[el] + LOCAL[wr]       # 付け根からの、基準の肘と足首
    L1, L2 = np.linalg.norm(knee0), np.linalg.norm(LOCAL[wr])
    v = tgt - hip
    length = float(np.clip(np.linalg.norm(v), abs(L1 - L2) + 1e-3, L1 + L2 - 1e-3))
    axis = v / max(np.linalg.norm(v), 1e-9)
    a0 = end0 / np.linalg.norm(end0)
    pz = knee0 - a0 * (knee0 @ a0)                       # 肘の向き = 基準の姿の向きを保つ
    pole = pz - axis * (pz @ axis)
    pole = pole / max(np.linalg.norm(pole), 1e-9)
    x = (L1 * L1 - L2 * L2 + length * length) / (2 * length)
    K = axis * x + pole * math.sqrt(max(0., L1 * L1 - x * x))
    Eend = axis * length
    q_up = _align(knee0, K)
    # 肘の回転は、付け根の回転の後の向きで: world(el) = q_up · q_el。q_el = q_up⁻¹ · align(基準の下腿, 解いた下腿)
    q_el = q_up.inv() * _align(LOCAL[wr], Eend - K)
    q_wr = (Rotation.from_matrix(Rp) * q_up * q_el).inv()   # 足首から先は、ワールドで基準の向き
    E[up] = q_up.as_euler('XYZ'); E[el] = q_el.as_euler('XYZ'); E[wr] = q_wr.as_euler('XYZ')


def pose(n, t):
    """動き n の tick t の姿勢。返り値: 位置（親から）・回転（四元数）・大きさ・ワールドの行列。#62 の振り付けに、尾・胴の揺れを足した"""
    D = DURS[n]
    u = t / D
    wave = math.sin(2 * math.pi * u)
    T = LOCAL.copy()
    E = np.zeros_like(T)
    S = np.ones_like(T)

    def rot(b, x=0., y=0., z=0.):
        E[J[b]] += [x, y, z]

    def shift(b, y):
        T[J[b], 1] += y

    def tail(amp_y, amp_x=0., phase=0.):
        for i in range(5):
            rot(f'tail{i}', amp_x * (1 + i * .25), amp_y * math.sin(phase - i * .7) * (1 + i * .35))
    if n in ATK:
        _, _, a, b, *_ = ATK[n]
        stop = b + 12
        pre = smooth(t / a)
        power = -.5 * pre if t < a else smooth((t - a) / ((b - a) * .43)) * (1 - smooth((t - b) / 12))
        if t < stop:
            if n.startswith('stomp_'):
                s = n[-1]
                rot('fore_upper_' + s, -.68 * power, 0, (1 if s == 'l' else -1) * .16 * power)
                rot('fore_elbow_' + s, .42 * abs(power))
                rot('chest', .12 * power)
                rot('body', 0, 0, (1 if s == 'l' else -1) * -.05 * power)
            if n.startswith('kick_'):
                s = 'r' if n.endswith('_r') else 'l'
                rot('hind_upper_' + s, .58 * power)
                rot('hind_elbow_' + s, -.68 * power)
                shift('body', .14 * abs(power))
                rot('chest', .06 * abs(power))
            if n == 'horn_upper':
                rot('head', -.42 * power)
                rot('chest', -.10 * power)
                T[J['head'], 2] += .35 * max(0., power)
                shift('body', .12 * max(0., power))
            if n.startswith('horn_sweep'):
                s = 1 if n.endswith('_l') else -1
                rot('head', .08, s * (-.40 * pre if t < a else .92 * power))
                rot('chest', 0, s * .2 * power)
                rot('body', 0, s * .06 * power)
            if n in ('charge', 'shoulder_ram'):
                # 脚は、下の fk の後で、技の移動の曲線に合わせて IK で運ぶ（v0.116.0）
                v = pre if t < a else 1 - smooth((t - b) / 12)
                rot('head', .28 * v)
                shift('body', -.16 * v)
                rot('body', 0, 0, .03 * math.sin(t * .27) * v)
                tail(.08 * v, -.12 * v, t * .27)
                if n == 'shoulder_ram':
                    rot('body', 0, .22 * power, 0)
        if n.startswith('horn') or n.startswith('stomp'):
            tail(.05, 0, t * .05)
    elif n in ('walk', 'run', 'limp', 'turn_l', 'turn_r', 'pivot_l', 'pivot_r'):
        # v0.116.0（D-225）: 脚は、足の行き先（tools/gaitkit.py の歩み。支えの間は地面で止まる）へ IK で運ぶ（下の fk の後。それまでは
        # 脚の付け根を振るだけで、地面の足が横と前へ滑っていた）。胴は、足の着く拍で上下する
        shift('body', .045 * math.sin(4 * math.pi * u) * (1.6 if n == 'run' else 1))
        rot('body', 0, 0, .025 * wave * (1.5 if n == 'run' else 1))
        rot('head', .04 * wave, .03 * math.sin(2 * math.pi * u + 1.2))
        tail(.09 if n != 'run' else .06, -.04 if n == 'run' else 0., 2 * math.pi * u)
        if n == 'limp':
            shift('body', -.06)
    elif n in ('death', 'capture', 'sleep', 'topple'):
        v = 1 if n == 'sleep' else math.sin(math.pi * u) ** 2 if n == 'topple' else smooth(u * 2.3)
        shift('body', -.50 * v)
        rot('body', 0, 0, .29 * v if n in ('death', 'topple') else 0)
        # 脚を折りたたむ（胴を下げても、足が地面へ沈まない）: 前脚は肘を後ろへ、後脚は膝を前へ。少し外へ開く
        for k in ('fore', 'hind'):
            sg = 1 if k == 'fore' else -1
            for s in ('l', 'r'):
                rot(f'{k}_upper_{s}', sg * .42 * v, 0, (-1 if s == 'l' else 1) * .22 * v)
                rot(f'{k}_elbow_{s}', -sg * .95 * v)
                rot(f'{k}_wrist_{s}', sg * .5 * v)
        rot('head', .15 * v)
        if n == 'sleep':
            shift('body', .02 * math.sin(2 * math.pi * u))
            tail(.02, .05, 2 * math.pi * u)
        else:
            tail(.0, .1 * v)
    elif n == 'roar':
        v = math.sin(math.pi * u) ** 2
        rot('head', -.32 * v)
        rot('chest', -.10 * v)
        rot('jaw', .13 * v)
        shift('body', .10 * v)
        tail(.05 * v, -.10 * v, 8 * math.pi * u)
    elif n == 'flinch_body':
        rot('body', -.09 * math.sin(math.pi * u))
        rot('head', .19 * math.sin(math.pi * u))
        tail(.0, -.1 * math.sin(math.pi * u))
    else:
        shift('body', .024 * wave)
        rot('head', .023 * wave)
        tail(.04, 0, 2 * math.pi * u)
        if n in ('stun', 'trap', 'paralysis'):
            rot('body', 0, 0, .038 * math.sin(8 * math.pi * u))
            rot('head', .1 * math.sin(4 * math.pi * u))
        if n == 'stun':
            # 気絶: 頭を垂れて、ふらふらと左右へ揺らす（頭の当たりが 0.2m 以上動く。ほかの種と同じ決まり）
            v = smooth(u * 6) * (1 - smooth((u - .85) * 6.6))
            shift('body', -.22 * v)
            rot('head', .34 * v, .22 * v * math.sin(4 * math.pi * u), .06 * v * math.sin(2 * math.pi * u))
        if n == 'fatigue':
            rot('head', .12)
            rot('jaw', .06 * (1 + wave) / 2)
    def fk():
        Q = Rotation.from_euler('XYZ', E).as_quat()
        R = Rotation.from_quat(Q).as_matrix()
        W = np.zeros((len(B), 4, 4))
        for i, pa in enumerate(PAR):
            h = np.eye(4)
            h[:3, :3] = R[i] * S[i]
            h[:3, 3] = T[i]
            W[i] = W[pa] @ h if pa >= 0 else h
        return Q, W
    Q, W = fk()
    if n in ATK:
        # 技の間、攻める脚（踏みつけ・蹴り）のほかの足は、地面に止める（胴をひねる・持ち上げる時に、足が地面を滑らない）。
        # 技で体が進む間（技の移動の曲線 = 戦闘データと同じ）は、足をワールドで止め、振りで次の着く所へ運ぶ（v0.116.0。D-225）
        _, D_, a_, b_, *_r = ATK[n]
        mv = ATK[n][9]
        s_ = lambda tt: (1 if mv > 0 else -1) * gaitkit.curve_at([[0, 0], [a_ - 12, 0], [b_, abs(mv)]], tt)
        cyc, kind, lift = (34, 'trot', .5) if abs(mv) > 3 else (30, 'walk', .3)
        table, duty = gaitkit.QUAD[kind]
        acting = {'stomp_l': ('fore', 'l'), 'stomp_r': ('fore', 'r'), 'kick_l': ('hind', 'l'), 'kick_r': ('hind', 'r')}.get(n)
        for (k, s), (y, z) in gaitkit.travel_steps(t, s_, cyc, table, duty, lift).items():
            if (k, s) == acting and t < b_ + 14: continue
            leg_ik(k, s, REST[J[f'{k}_foot_{s}']] + np.array([0., y, z]), E, W)
        Q, W = fk()
    if n in LOCO_HALF or n in ('turn_l', 'turn_r', 'pivot_l', 'pivot_r'):
        kind = 'trot' if n == 'run' else 'walk'
        half = LOCO_HALF.get(n, .3)
        lift = {'walk': .32, 'run': .45, 'limp': .22}.get(n, .25)
        for (k, s), (y, z) in gaitkit.quad_offsets(kind, u, half, lift).items():
            if n == 'limp' and s == 'r' and k == 'hind':
                y, z = y * .5, z * .55     # 痛めた右の後脚は、小さく運ぶ
            leg_ik(k, s, REST[J[f'{k}_foot_{s}']] + np.array([0., y, z]), E, W)
        Q, W = fk()
    # 足が地面へ沈む姿勢では、その脚を外へ開いて、足を地面の上へ戻す（胴を下げる・傾ける動きの全部。開く量は二分法で最小に）
    for k in ('fore', 'hind'):
        for s, sg in (('l', 1), ('r', -1)):
            foot, up = J[f'{k}_foot_{s}'], f'{k}_upper_{s}'
            if W[foot, 1, 3] >= FOOT_Y:
                continue
            z0 = E[J[up], 2]
            lo, hi = 0.0, 1.5
            for _ in range(14):
                mid = (lo + hi) / 2
                E[J[up], 2] = z0 + sg * mid
                Q, W = fk()
                if W[foot, 1, 3] >= FOOT_Y:
                    hi = mid
                else:
                    lo = mid
            E[J[up], 2] = z0 + sg * hi
            Q, W = fk()
    return T, Q, S, W


# ---------------------------------------------------------------- 戦闘データ（#62 の作り方のまま）
def vec(x):
    return np.round(np.asarray(x, float), 5).tolist()


def at(w, a):
    n, v = a
    h = w[J[n]]
    return h[:3, :3] @ np.array(v, float) + h[:3, 3]


def A(n, x=0., y=0., z=0.):
    return (n, (x, y, z))


def span(a, b, r):
    return (A(a), A(b), r)


def bake():
    bind = pose('idle', 0)[3]
    parts, anchors = [], []

    def part(pid, name, hz, bd, mat, shapes, head=False, topple=False):
        p = dict(id=pid, name=name, hitzone=dict(zip(('cut', 'blunt', 'shot'), hz)), elementZone=.27, breakDurability=bd, material=mat,
                 flinch=dict(threshold=235 if topple else 185, growth=75, ticks=196 if topple else 60, **({'topple': True} if topple else {})),
                 shapes=[dict(a=vec(at(bind, a)), b=vec(at(bind, b)), r=r) for a, b, r in shapes])
        anchors.extend((pid, i, a, b) for i, (a, b, r) in enumerate(shapes))
        if head:
            p['head'] = True
        if bd:
            p['brokenHitzone'] = dict(zip(('cut', 'blunt', 'shot'), [round(x + .12, 2) for x in hz]))
        parts.append(p)
    S = LENGTH
    # 頭: 首の付け根から鼻先まで。角: 付け根から先まで 2 つ（角は上へ、後ろへ反る）。背甲: 甲羅の頂の線
    part('head', '頭部', (.61, .72, .60), 300, 'hide', [(A('head', 0, -.1, .2), A('head', 0, -.25, 1.25), .62)], True)
    hb, ht = np.array(JOINTS['horn']) * S, np.array(HORN_TIP) * S
    hm = hb + (ht - hb) * .5 + np.array([0, 0, .12])
    part('horn', '石角', (.33, .48, .40), 380, 'shell', [(A('horn', 0, .1, .1), A('horn', *(hm - hb)), .5), (A('horn', *(hm - hb)), A('horn', *(ht - hb - [0, .15, -.05])), .3)])
    part('back', '背甲', (.38, .45, .37), 340, 'shell', [(A('body', 0, .95, -1.75), A('chest', 0, 1.35, .15), 1.0)])
    for s in ('l', 'r'):
        part('fore_' + s, '左前脚' if s == 'l' else '右前脚', (.51, .57, .48), 280, 'hide',
             [span('fore_upper_' + s, 'fore_elbow_' + s, .55), span('fore_elbow_' + s, 'fore_foot_' + s, .47)], topple=True)
    part('hind', '後脚', (.54, .58, .46), None, 'hide',
         [v for s in ('l', 'r') for v in (span('hind_upper_' + s, 'hind_elbow_' + s, .58), span('hind_elbow_' + s, 'hind_foot_' + s, .48))], topple=True)
    part('body', '胴', (.44, .47, .41), None, 'hide', [span('pelvis', 'body', 1.55), span('body', 'chest', 1.55)])
    actions, tracks, curves, choices = [], [], [], []
    follow = dict(schemaVersion=1, monsterId=MID, step=6, actions={}, states={}, poses={})

    def fol(n, D, one=False):
        ts = [0] if one else [min(D - 1, k * 6) for k in range(math.ceil((D - 1) / 6) + 1)]
        ws = [pose(n, t)[3] for t in ts]
        out = []
        for pid, i, a, b in anchors:
            d = np.rint(np.array([np.r_[at(w, a) - at(bind, a), at(w, b) - at(bind, b)] for w in ws]) * 100).astype(int)
            if np.abs(d).max() >= 5:
                out.append(dict(part=pid, i=i, d=d.tolist()))
        return dict(shapes=out)
    for n, D, a, b, dmg, pid, bn, off, r, mv, mi, ma, ang, cool in ATTACKS:
        tid = PX + 'track_' + n
        keys = []
        length = float(np.linalg.norm(off))
        for t in range(D + 1):
            w = pose(n, t)[3]
            g = at(w, A(bn))
            direction = w[J[bn], :3, :3] @ np.array(off, float)
            direction /= max(np.linalg.norm(direction), 1e-9)
            keys.append(dict(t=t, grip=vec(g), dir=vec(direction)))
        tracks.append({'id': tid, 'radius': r, 'from': 0, 'to': round(length, 5), 'keys': keys})
        rm = dict(mode='none')
        if mv:
            cid = PX + 'move_' + n
            curves.append(dict(id=cid, keys=[[0, 0], [a - 12, 0], [b, abs(mv)], [D, abs(mv)]]))
            rm = dict(mode='controller', curveId=cid, **({'dirDeg': 180} if mv < 0 else {}))
        hit = {'id': 'strike', 'from': a, 'to': b, 'shapeTrack': tid, 'damageType': 'blunt', 'damageCoefficient': 1, 'maxHitsPerTarget': 1, 'hitstopTicks': 0,
               'baseDamage': dmg, 'guardable': True, 'guardCost': dmg + 8, 'reaction': 'knockdown' if dmg >= 25 else 'flinch'}
        ac = {'schemaVersion': 1, 'actionId': f'{MID}.{n}', 'clip': PX + n, 'tickRate': 60, 'durationTicks': D,
              'phases': [{'id': 'startup', 'from': 0, 'to': a}, {'id': 'active', 'from': a, 'to': b}, {'id': 'recovery', 'from': b, 'to': D}],
              'rootMotion': rm, 'hitWindows': [hit], 'cancelWindows': [],
              'events': [{'tick': a - 18, 'type': 'sound', 'id': 'galdros_warn'}, {'tick': a, 'type': 'sound', 'id': 'ground_slam' if dmg >= 25 else 'galdros_swing'}],
              'onFinish': 'keep', 'opening': {'partId': pid, 'from': b + 12, 'to': D - 12}}
        if not n.endswith(('_l', '_r')):
            ac['turning'] = {'untilTick': a - 12, 'maxDegreesPerSecond': 44}
        if n == 'charge':
            ac['brake'] = {'from': a, 'to': b}
        actions.append(ac)
        follow['actions'][ac['actionId']] = fol(n, D)
        choice = dict(actionId=ac['actionId'], minDist=mi, maxDist=ma, maxAngleDeg=ang, weight=2.3, cooldownTicks=cool)
        if n.endswith(('_l', '_r')):
            choice.update(side='left' if n.endswith('_l') else 'right', minAngleDeg=95 if n.startswith('kick') else 8)
        if n == 'charge':
            choice['clearAhead'] = 9.5
        choices.append(choice)
    for n in ('turn_l', 'turn_r', 'pivot_l', 'pivot_r', 'roar'):
        D = DURS[n]
        ac = {'schemaVersion': 1, 'actionId': f'{MID}.{n}', 'clip': PX + n, 'tickRate': 60, 'durationTicks': D, 'phases': [{'id': 'startup', 'from': 0, 'to': D}],
              'rootMotion': {'mode': 'none'}, 'hitWindows': [], 'cancelWindows': [],
              'events': [{'tick': 25, 'type': 'sound', 'id': 'galdros_roar'}] if n == 'roar' else [], 'onFinish': 'keep'}
        if n != 'roar':
            ac['spin'] = {'from': 6, 'to': D - 6, 'degrees': (180 if n.startswith('pivot') else 90) * (1 if n.endswith('_l') else -1)}
        actions.append(ac)
        follow['actions'][ac['actionId']] = fol(n, D)
    for n, c in (('topple', 'topple'), ('flinch', 'flinch_body'), ('stun', 'stun')):
        follow['states'][n] = dict(ticks=DURS[c], **fol(c, DURS[c]))
    follow['poses']['sleep'] = fol('sleep', 1, True)
    monster = dict(
        schemaVersion=1, id=MID, name='石鎧獣 グラバンツ', rigFamily='quad_heavy', assetId='model.' + MID, hp=3150, bodyRadius=2.1, turnDegPerSec=48, moveSpeed=2.45,
        captureAllowed=True, weak=['ice', 'water'], resist=[], lootId='loot.gravants', lootByRank={'rank.2': 'loot.gravants.r2', 'rank.3': 'loot.gravants.r3'},
        capture=dict(hpRatio=.24, tranqNeeded=2, tranqDecayTicks=900), respawnTicks=None, breakStaggerTicks=84,
        # 押し合いの円: 頭・甲羅の前・甲羅の後ろ（甲羅は全幅 約 4.6m）
        collision=[dict(z=2.7, r=1.0), dict(z=.8, r=2.05), dict(z=-1.3, r=2.0)],
        approach=dict(stopDist=5.4, faceDeg=50),
        turnSteps=dict(faceDeg=50, backDeg=130, left=MID + '.turn_l', right=MID + '.turn_r', backLeft=MID + '.pivot_l', backRight=MID + '.pivot_r'),
        discover=dict(range=23, fovDeg=130, closeRange=7, actionId=MID + '.roar'),
        rage=dict(threshold=740, durationTicks=1800, actionId=MID + '.roar', speedScale=1.1, damageScale=1.13, cooldownScale=.85),
        parts=parts, ai=dict(aggroRange=200, cooldownTicks=[40, 80], choices=choices))
    return {'monsters/gravants.json': monster, 'actions/gravants.json': dict(schemaVersion=1, actions=actions),
            'tracks/gravants.json': dict(schemaVersion=1, tracks=tracks), 'curves_gravants.json': dict(schemaVersion=1, curves=curves),
            'follow/gravants.json': follow}


# ---------------------------------------------------------------- GLB を読む
class Glb:
    def __init__(self, path: pathlib.Path):
        self.raw = path.read_bytes()
        n = struct.unpack_from('<I', self.raw, 12)[0]
        self.doc = json.loads(self.raw[20:20 + n])
        o = 20 + n
        self.blob = memoryview(self.raw)[o + 8:o + 8 + struct.unpack_from('<I', self.raw, o)[0]]

    def acc(self, i):
        a = self.doc['accessors'][i]
        v = self.doc['bufferViews'][a['bufferView']]
        dt = np.dtype({5126: '<f4', 5125: '<u4', 5123: '<u2', 5121: 'u1'}[a['componentType']])
        k = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
        off = v.get('byteOffset', 0) + a.get('byteOffset', 0)
        return np.frombuffer(self.blob, dt, a['count'] * k, off).reshape(-1, k).copy()

    def image(self, i):
        v = self.doc['bufferViews'][self.doc['images'][i]['bufferView']]
        o = v.get('byteOffset', 0)
        return bytes(self.blob[o:o + v['byteLength']])


# ---------------------------------------------------------------- 形の道具
def weld(P):
    key = np.round(P / 1e-6).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    return first, inv.reshape(-1)


def normals(P, F):
    first, inv = weld(P)
    Pw, Fw = P[first], inv[F]
    n = np.cross(Pw[Fw[:, 1]] - Pw[Fw[:, 0]], Pw[Fw[:, 2]] - Pw[Fw[:, 0]])
    N = np.zeros_like(Pw)
    for k in range(3):
        np.add.at(N, Fw[:, k], n)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    return N[inv]


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def seg_dist(P, a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    t = np.clip(((P - a) @ d) / max(d @ d, 1e-12), 0, 1)
    return np.linalg.norm(P - (a + t[:, None] * d), axis=1)


def horn_mask(U):
    """角の頂点（モデルの単位）。鼻の上から生えて、上へ、後ろへ反る。付け根の線は、鼻の上 z 0.47・y 0.37 から、額 z 0.38・y 0.45"""
    x, y, z = U[:, 0], U[:, 1], U[:, 2]
    base = np.interp(z, [.30, .38, .47, .50], [.47, .45, .37, .36])
    return smoothstep(.085, .065, np.abs(x)) * smoothstep(base - .005, base + .012, y) * smoothstep(.29, .31, z)


def jaw_mask(U):
    """下あごの頂点（モデルの単位）。口の線（y 0.29 前後）より下で、口の角（z 0.31）より前。ひげのような垂れ下がりも含む"""
    x, y, z = U[:, 0], U[:, 1], U[:, 2]
    lip = np.interp(z, [.30, .36, .44, .50], [.285, .29, .292, .30])
    return smoothstep(.115, .09, np.abs(x)) * smoothstep(lip + .006, lip - .006, y) * smoothstep(.305, .34, z) * smoothstep(.18, .21, y)


def skin_weights(P, F):
    """重み（頂点 × 44）。胴・頭・尾は骨の線への近さで混ぜ、脚は筒の中だけ、角と下あごは決まった所だけ。最後に皮の上で 4 回ならす"""
    S = LENGTH
    U = P / S
    nb = len(B)
    first, inv = weld(P)
    Pw, Uw = P[first], U[first]
    nv = len(Pw)

    def softmin(dists, tau):
        D = np.stack(dists, 1)
        w = np.exp(-(D - D.min(1, keepdims=True)) / tau)
        return w / w.sum(1, keepdims=True)
    # 胴・首・頭・尾（芯の線）
    core = [('pelvis', REST[J['pelvis']], REST[J['body']]), ('body', REST[J['body']], REST[J['chest']]), ('chest', REST[J['chest']], REST[J['head']]),
            ('head', REST[J['head']], np.array(SNOUT) * S)]
    tails = [(f'tail{i}', REST[J[f'tail{i}']], REST[J[f'tail{i + 1}']] if i < 4 else np.array(TAIL_TIP) * S) for i in range(5)]
    core_names = [c[0] for c in core] + [t[0] for t in tails]
    d_core = [seg_dist(Pw, a, b) for _, a, b in core]
    # 尾は、尾の線の近く（後ろの低い所）だけ。甲羅のすその後ろは骨盤のまま
    d_tail = []
    for _, a, b in tails:
        d = seg_dist(Pw, a, b)
        d_tail.append(d + 1.4 * smoothstep(-.33, -.23, Uw[:, 2]) + 1.4 * smoothstep(.29, .37, Uw[:, 1]))
    Wc = softmin(d_core + d_tail, .03 * S)
    # 頭は、口の角より前だけを強く（首の後ろの甲羅は胸）
    W = np.zeros((nv, nb))
    for k, n in enumerate(core_names):
        W[:, J[n]] = Wc[:, k]
    head_gate = smoothstep(.23, .29, Uw[:, 2])
    hw = W[:, J['head']] * head_gate
    W[:, J['chest']] += W[:, J['head']] - hw
    W[:, J['head']] = hw
    # 脚: 脚の筒の中（脚の柱の線までの水平でない距離が太さより内）で、甲羅のすそより下
    for s, d in (('l', 1), ('r', -1)):
        for k in ('fore', 'hind'):
            ns = [f'{k}_{n}_{s}' for n in ('upper', 'elbow', 'wrist', 'foot')]
            pts = [REST[J[n]] for n in ns] + [REST[J[ns[-1]]] + np.array([0, 0, (.07 if k == 'fore' else .07) * S])]
            ds = [seg_dist(Pw, pts[i], pts[i + 1]) for i in range(4)]
            dmin = np.min(np.stack(ds, 1), 1)
            lam = smoothstep(LEG_R[k] * S, LEG_R[k] * S * .7, dmin) * smoothstep(LEG_TOP, LEG_TOP - .05, Uw[:, 1])
            lam *= (np.sign(Uw[:, 0]) == d)
            if not lam.any():
                continue
            Wl = softmin(ds, .025 * S)
            W *= (1 - lam)[:, None]
            for i, n in enumerate(ns):
                W[:, J[n]] += lam * Wl[:, i]
    # 角と下あご
    for n, m in (('horn', horn_mask(Uw)), ('jaw', jaw_mask(Uw))):
        W *= (1 - m)[:, None]
        W[:, J[n]] += m
    # 皮の上でならす（溶接した頂点で）
    Fw = inv[F]
    e = np.concatenate([Fw[:, [0, 1]], Fw[:, [1, 2]], Fw[:, [2, 0]]])
    Adj = sparse.coo_matrix((np.ones(len(e), np.float32), (e[:, 0], e[:, 1])), shape=(nv, nv)).tocsr()
    Adj = ((Adj + Adj.T) > 0).astype(np.float32)
    deg = np.maximum(np.asarray(Adj.sum(1)).ravel(), 1)
    keep = np.maximum(horn_mask(Uw), jaw_mask(Uw)) > .98   # 角・あごの芯は、ならさない（壊した時・口を開く時に、境目が溶けない）
    for _ in range(4):
        Ws = (Adj @ W) / deg[:, None]
        W = np.where(keep[:, None], W, .5 * W + .5 * Ws)
    W /= W.sum(1, keepdims=True)
    return W[inv]


def top4(W):
    idx = np.argsort(-W, axis=1)[:, :4]
    val = np.maximum(np.take_along_axis(W, idx, 1), 0)
    val /= np.maximum(val.sum(1, keepdims=True), 1e-9)
    q = np.round(val * 255).astype(np.int64)
    q[:, 0] += 255 - q.sum(1)
    return idx.astype(np.uint8), q.astype(np.uint8)


def jpeg(img: Image.Image, size, q=88):
    buf = io.BytesIO()
    img.resize((size, size), Image.LANCZOS).save(buf, 'JPEG', quality=q, optimize=True)
    return buf.getvalue()


# ---------------------------------------------------------------- GLB を書く
class Writer:
    def __init__(self):
        self.chunks, self.views, self.accs, self.size = [], [], [], 0

    def view(self, data: bytes, target=None):
        pad = (-self.size) % 4
        if pad:
            self.chunks.append(b'\0' * pad)
            self.size += pad
        v = {'buffer': 0, 'byteOffset': self.size, 'byteLength': len(data)}
        if target:
            v['target'] = target
        self.chunks.append(data)
        self.size += len(data)
        self.views.append(v)
        return len(self.views) - 1

    def acc(self, a, typ, comp, target=None, minmax=False, normalized=False):
        a = np.ascontiguousarray(a)
        e = {'bufferView': self.view(a.tobytes(), target), 'componentType': comp, 'count': int(a.shape[0]), 'type': typ}
        if normalized:
            e['normalized'] = True
        if minmax:
            e['min'] = np.atleast_1d(a.min(0)).astype(float).tolist()
            e['max'] = np.atleast_1d(a.max(0)).astype(float).tolist()
        self.accs.append(e)
        return len(self.accs) - 1

    def save(self, path: pathlib.Path, doc):
        doc['buffers'] = [{'byteLength': self.size}]
        doc['bufferViews'] = self.views
        doc['accessors'] = self.accs
        js = json.dumps(doc, separators=(',', ':'), ensure_ascii=False).encode()
        js += b' ' * ((-len(js)) % 4)
        bin_ = b''.join(self.chunks)
        bin_ += b'\0' * ((-len(bin_)) % 4)
        tmp = path.with_suffix('.tmp')
        with open(tmp, 'wb') as f:
            f.write(struct.pack('<4sII', b'glTF', 2, 12 + 8 + len(js) + 8 + len(bin_)))
            f.write(struct.pack('<I4s', len(js), b'JSON') + js)
            f.write(struct.pack('<I4s', len(bin_), b'BIN\0') + bin_)
        tmp.replace(path)


def place(full):
    """モデルの座標 → 骨の座標（m）。左右の中心を 0、地面を 0、前後の中心を 0 にして、全長を LENGTH にする"""
    lo, hi = full.min(0), full.max(0)
    off = np.array([(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2])
    return off, LENGTH / (hi[2] - lo[2])


def build(kind, src: Glb, images):
    path, tex, mr_tex = OUTS[kind]
    pr = src.doc['meshes'][0]['primitives'][0]
    off, s = place(src.acc(pr['attributes']['POSITION']).astype(np.float64))
    d = np.load(MESHES[kind])
    P = (d['pos'].astype(np.float64) - off) * s
    UV, F = d['uv'].astype(np.float32), d['faces'].astype(np.int64)
    W = skin_weights(P, F)
    Jt, Wq = top4(W)
    N = normals(P, F)
    # 角だけ、材質を分ける（壊した時に色をくすませる。絵は同じ）。面の 3 頂点とも、角の骨の重みが最も大きい面
    horn_face = (Jt[F][:, :, 0] == J['horn']).all(1)
    w = Writer()
    prims = []
    for mat, faces in ((0, F[~horn_face]), (1, F[horn_face])):
        used = np.unique(faces)
        remap = np.full(len(P), -1, np.int64)
        remap[used] = np.arange(len(used))
        prims.append({'attributes': {
            'POSITION': w.acc(P[used].astype('<f4'), 'VEC3', 5126, 34962, minmax=True),
            'NORMAL': w.acc(N[used].astype('<f4'), 'VEC3', 5126, 34962),
            'TEXCOORD_0': w.acc(UV[used].astype('<f4'), 'VEC2', 5126, 34962),
            'JOINTS_0': w.acc(Jt[used], 'VEC4', 5121, 34962),
            'WEIGHTS_0': w.acc(Wq[used], 'VEC4', 5121, 34962, normalized=True)},
            'indices': w.acc(remap[faces].astype('<u4').reshape(-1, 1), 'SCALAR', 5125, 34963), 'material': mat})
    ib = np.tile(np.eye(4), (len(B), 1, 1))
    ib[:, :3, 3] = -REST
    skin = {'inverseBindMatrices': w.acc(ib.transpose(0, 2, 1).reshape(-1, 16).astype('<f4'), 'MAT4', 5126), 'joints': list(range(len(B))), 'skeleton': 0}
    anims = []
    for n, D in DURS.items():
        ts = np.array([min(D, i * 3) for i in range(math.ceil(D / 3) + 1)])
        frames = [pose(n, t) for t in ts]
        inp = w.acc((ts / 60).astype('<f4').reshape(-1, 1), 'SCALAR', 5126, minmax=True)
        an = {'name': PX + n, 'extras': {'durationTicks': D}, 'samplers': [], 'channels': []}
        for i in range(len(B)):
            for k, pth, typ, base in ((0, 'translation', 'VEC3', LOCAL[i]), (1, 'rotation', 'VEC4', [0, 0, 0, 1]), (2, 'scale', 'VEC3', [1, 1, 1])):
                vals = np.array([f[k][i] for f in frames])
                if np.max(np.abs(vals - base)) < 1e-6:
                    continue
                an['channels'].append({'sampler': len(an['samplers']), 'target': {'node': i, 'path': pth}})
                an['samplers'].append({'input': inp, 'output': w.acc(vals.astype('<f4'), typ, 5126), 'interpolation': 'LINEAR'})
        anims.append(an)
    base, mr = images
    img0 = w.view(jpeg(base, tex))
    img1 = w.view(jpeg(mr, mr_tex, 90))
    nodes = [{'name': n, 'translation': vec(LOCAL[i]), **({'children': [j for j, p in enumerate(PAR) if p == i]} if i in PAR else {})} for i, n in enumerate(NAMES)]
    nodes.append({'name': 'Gravants_hi3d', 'mesh': 0, 'skin': 0})
    stats = {'triangles': int(len(F)), 'hornTriangles': int(horn_face.sum()), 'vertices': int(len(P)), 'joints': len(B), 'animationClips': len(anims),
             'lengthM': LENGTH, 'bounds': [P.min(0).round(3).tolist(), P.max(0).round(3).tolist()]}
    mat = {'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicRoughnessTexture': {'index': 1}, 'metallicFactor': 0.08, 'roughnessFactor': 1.0}}
    doc = {
        'asset': {'version': '2.0', 'generator': 'Kari tools/gravants/build.py'},
        'scene': 0, 'scenes': [{'nodes': [0, len(B)]}], 'nodes': nodes, 'skins': [skin],
        'meshes': [{'name': 'Gravants_hi3d', 'primitives': prims}],
        'materials': [{'name': 'body', **mat}, {'name': 'horn', **mat}],
        'samplers': [{'magFilter': 9729, 'minFilter': 9987, 'wrapS': 33071, 'wrapT': 33071}],
        'textures': [{'source': 0, 'sampler': 0}, {'source': 1, 'sampler': 0}],
        'images': [{'bufferView': img0, 'mimeType': 'image/jpeg'}, {'bufferView': img1, 'mimeType': 'image/jpeg'}],
        'animations': anims,
        'extras': {'monsterId': MID, 'coordinate': 'Y up +Z forward metres', 'body': 'hi3d-v1', 'source': SRC.name, **stats},
    }
    w.save(path, doc)
    print(f'GRAVANTS_HI3D_{kind.upper()}_OK', json.dumps({**stats, 'bytes': path.stat().st_size}, ensure_ascii=False), flush=True)


def reduce():
    """減らした形を作る（pymeshlab が要る。art-source の npz を作り直す時だけ。頂点は動かさず、絵の継ぎ目は残す）"""
    import pymeshlab  # noqa: PLC0415
    src = Glb(SRC)
    pr = src.doc['meshes'][0]['primitives'][0]
    P = src.acc(pr['attributes']['POSITION']).astype(np.float64)
    UV = src.acc(pr['attributes']['TEXCOORD_0']).astype(np.float64)
    F = src.acc(pr['indices']).reshape(-1, 3).astype(np.int32)
    for kind, target in (('hd', 500_000), ('game', 200_000)):
        ms = pymeshlab.MeshSet()
        ms.add_mesh(pymeshlab.Mesh(vertex_matrix=P, face_matrix=F, v_tex_coords_matrix=UV))
        ms.meshing_decimation_quadric_edge_collapse(targetfacenum=target, qualitythr=0.4, preserveboundary=True, boundaryweight=2.0,
                                                    optimalplacement=False, preservenormal=True, preservetopology=False, planarquadric=False)
        m = ms.current_mesh()
        V, Fn, T = m.vertex_matrix(), m.face_matrix(), m.vertex_tex_coord_matrix()
        used = np.unique(Fn)
        remap = np.full(len(V), -1)
        remap[used] = np.arange(len(used))
        np.savez_compressed(MESHES[kind], pos=V[used].astype(np.float32), uv=T[used].astype(np.float32), faces=remap[Fn].astype(np.uint32))
        print('reduced', kind, len(Fn), 'faces', len(used), 'vertices')


def main():
    if '--reduce' in sys.argv:
        reduce()
        return
    if '--bake' in sys.argv:
        for p, v in bake().items():
            q = ROOT / 'public/data' / p
            q.parent.mkdir(parents=True, exist_ok=True)
            q.write_text(json.dumps(v, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf8')
            print('wrote', q.relative_to(ROOT))
    sha = hashlib.sha256(SRC.read_bytes()).hexdigest()
    if sha != SRC_SHA:
        raise SystemExit(f'元のモデルのハッシュが違う: {sha}')
    src = Glb(SRC)
    images = [Image.open(io.BytesIO(src.image(i))).convert('RGB') for i in range(2)]
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    kinds = [k for k in ('hd', 'game') if f'--{k}' in sys.argv] or ['hd', 'game']
    for kind in kinds:
        build(kind, src, images)


if __name__ == '__main__':
    main()
