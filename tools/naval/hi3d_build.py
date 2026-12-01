"""海戦の物の Hi3D のモデル（利用者 2026-12-02「モデル生成した」。v0.121.0。D-230。docs/hi3d-naval.md）を、ゲームが読む形にする（npm run naval:models）。

届いた 6 つ（船・バリスタ・大砲・爆雷・岩・槍）と、渦鰭竜アルドイド（2026-12-02 08:19。`Hi3D_リアルな海竜3Dモデル_allparts`。-si 0.1）は、どれも依頼 13 の「4 方向の三面図」から作られていて、1 つのファイルに
同じ物が 4 つ（左上 = 正面・右上 = 背面・左下 = 左・右下 = 右の向きに置かれた立体）並んでいる。ここで 1 つを切り出し、
前を +Z・上を +Y へ向け、ゲームの大きさへ合わせ、滑らかな法線を付けて public/assets/models/naval/<id>.glb へ書く（出力は手で編集しない）。

元: art-source/naval/hi3d/<id>_sheet.glb（届いた 120〜200 万三角形を gltfpack 0.25 `-si 0.06 -noq` で約 12 万へ減らし、
    絵を色 2048・金属と粗さ 1024 の JPEG にした物。tools/galdros_gear/hi3d_source/prepare.py と同じ手順）。
切り出しは、三角形の重心が並べ図のどの 4 分の 1 にあるか（物の間は空いている）。絵は 4 つで共有のまま（切り詰めない）。

バリスタは、どの向きの形も奥行きが薄い（幅の 2 割。Hi3D が厚みを読めなかった）ので、奥行きを伸ばして使う（`stretch`）。
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from glbio import read_glb, smooth_normals, write_glb  # noqa: E402

ROOT = Path(__file__).parent.parent.parent
SRC = ROOT / 'art-source/naval/hi3d'
OUT = ROOT / 'public/assets/models/naval'

# copy: 並べ図のどれを使うか。yaw: 前を +Z へ回す角（度。+Y まわり）。
# size: 合わせる長さ（axis の向きの大きさ、m）。base: 'min' = 下の端を y=0・'center' = 真ん中を y=0・数 = 下の端の高さ。
ITEMS = {
    # 船: 左の向きの形（舳先が -X）。長さ（突き棒の先から艫）16.5m・喫水 2m（下の端を y=-2）
    'ship': dict(copy='bl', yaw=90, axis=2, size=16.5, base=-2.0),
    # 大砲: 正面の形（砲口が +Z）。長さ 2.3m
    'cannon': dict(copy='tl', yaw=0, axis=2, size=2.3, base='min'),
    # 爆雷の樽: 正面の形。高さ 0.85m
    'charge': dict(copy='tl', yaw=0, axis=1, size=0.85, base='min'),
    # 岩の小島: 正面の形。幅（x と z の大きい方）の半分を 1 にする（ゲームで小島の半径を掛ける）
    'islet': dict(copy='tl', yaw=0, axis='xz', size=2.0, base='min'),
    # 槍（銛）: 左の向きの形（穂先が -X）。長さ 3.6m・真ん中を y=0
    'spear': dict(copy='bl', yaw=90, axis=2, size=3.6, base='center'),
    # バリスタ: 正面の形（銛が +Z）。幅 3.4m。奥行き（長さ）は 3.0m へ伸ばす
    'ballista': dict(copy='tl', yaw=0, axis=0, size=3.4, base='min', stretch=3.0),
    # 渦鰭竜アルドイド: 正面の向きの形（頭が +Z。4 万 3 千三角形。左右の向きの形は 2〜3 万で粗い）。全長 34m（naval.json の length）・真ん中を y=0。
    # 骨は無く、描画（src/render/navalView.ts の useBeast）が、まっすぐの形を節の道に沿って曲げる
    'aldoid': dict(copy='tl', yaw=0, axis=2, size=34.0, base='center'),
}
QUAD = {'tl': (-1, 1), 'tr': (1, 1), 'bl': (-1, -1), 'br': (1, -1)}


def build(name, cfg):
    pos, uv, idx, color, mr = read_glb(SRC / f'{name}_sheet.glb')
    cen = pos[idx].mean(axis=1)
    mid = (pos.min(0) + pos.max(0)) / 2
    sx, sy = QUAD[cfg['copy']]
    tri = idx[((cen[:, 0] - mid[0]) * sx > 0) & ((cen[:, 1] - mid[1]) * sy > 0)]
    keep, inv = np.unique(tri, return_inverse=True)
    p, t, tri = pos[keep], uv[keep], inv.reshape(-1, 3).astype(np.uint32)
    a = np.radians(cfg['yaw'])
    rot = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    p = p @ rot.T
    p -= (p.min(0) + p.max(0)) / 2
    d = p.max(0) - p.min(0)
    ax = cfg['axis']
    k = cfg['size'] / (max(d[0], d[2]) if ax == 'xz' else d[ax])
    p *= k
    if 'stretch' in cfg:
        p[:, 2] *= cfg['stretch'] / (p[:, 2].max() - p[:, 2].min())
    b = cfg['base']
    p[:, 1] -= p[:, 1].min() if b == 'min' else 0 if b == 'center' else p[:, 1].min() - b
    OUT.mkdir(parents=True, exist_ok=True)
    write_glb(OUT / f'{name}.glb', f'naval_{name}', p, smooth_normals(p, tri), t, tri, color, mr)
    d = p.max(0) - p.min(0)
    print(f'{name}: {len(tri)} 三角形  幅 {d[0]:.2f} × 高さ {d[1]:.2f} × 長さ {d[2]:.2f} m  y {p[:, 1].min():.2f}〜{p[:, 1].max():.2f}')


for n, c in ITEMS.items():
    if len(sys.argv) < 2 or n in sys.argv[1:]:
        build(n, c)
