# ヴェノルカの Hi3D モデル（元の資料）

利用者が Hi3D（画像から 3D を作る道具）で作ったヴェノルカのモデル。2026-12-01 00:06 に Claude へ添付された `Hi3D-4.glb`（「４体目のモンスター実装」）を、Claude が 24 万三角形・絵 2K へ減らしたもの。

| ファイル | 中身 |
|---|---|
| `venolka_hi3d_review.glb` | 静止モデル（骨なし）。240,000 三角形・129,411 頂点・絵 2048 px × 2（色、粗さと金属。JPEG の質 90）。モデルの座標は Hi3D のまま（翼の端から端が約 1.0・+Y 上・+Z 頭）。SHA-256 `ba484d6658a270981095708bfe0b73ec4eb08b65e406b3a9416d4c262522ae16` |

元の `Hi3D-4.glb`（**リポジトリには無い**）: 51,072,744 バイト・2,000,000 三角形・1,015,626 頂点・絵 8192 px × 2（JPEG）・材質 1 つ（`pbr_material`）。SHA-256 `4466d046ecba00c6d3a1415afe4a7c94e25ecf5d8948969d14f5dc6c46d737a8`。
モデルの姿は、翼を半ば広げて立ち、尾は左（+X）へ大きく曲がっている。

一度だけ使う道具（ビルドでは走らない。`tools/venolka/hi3d_source/`）:

1. `prepare.py`: 絵の位置を保つ減らし方（pymeshlab の `meshing_decimation_quadric_edge_collapse_with_texture`）で 240,000 三角形へ減らし、絵 2 枚を 2048 px へ縮めて、このファイルを書く。
2. `fit.py`: これまでの体を、骨ごとの回転と骨の組ごとの大きさで、このモデルの姿勢へ重ねる（torch。目印と表面の近さ）。結果は `tools/venolka/hi3d_fit.json`。

ゲームが読むのは、このモデルを `tools/venolka/hi3d_build.py`（`npm run venolka:build` の後半）が、これまでの体（`venolka_game.glb`）の骨 111 本と 56 の動きへ付けた
`public/assets/models/monsters/venolka_hi3d.glb`（リポジトリに入れない）。決まりは docs/spec.md の 39.8、D-214。
