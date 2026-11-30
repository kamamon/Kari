# ボルガムの Hi3D モデル（元の資料）

利用者が Hi3D（画像から 3D を作る道具）で作った雷腕獣ボルガムのモデル `Hi3D-5.glb`（2026-12-01 00:09 に Claude へ添付。「５体目のモンスター実装」）を、
`tools/borgam/hi3d_prepare.py` が 18 万三角形・絵 2K へ減らしたもの。

| ファイル | 中身 |
|---|---|
| `borgam_hi3d_review.glb` | 静止モデル（骨なし）。180,000 三角形・103,443 頂点・絵 2048 px × 2（色、粗さと金属）。全長 8.3m・+Y 上・+Z 頭・足の裏 0。SHA-256 `4f7de6cc3c8d648326161a478f596d01956b837cfa5d8364909194879210885f` |
| `manifest.json` | 上の頂点・面の数・大きさ・ハッシュと、元のハッシュ |

元の `Hi3D-5.glb`（2,000,000 三角形・1,013,464 頂点・絵 8192 px × 2。49.9MB。SHA-256 `7c0c4492a0dba5ce43b7207abf6d3debb3e123193de2c53802334050a28fa2d2`）は、**リポジトリには無い**。

ゲームが読むのは、このモデルを `tools/borgam/hi3d_build.py`（`npm run borgam:build`）が、ChatGPT の V2 の骨 92 本・49 の動きへ付けた
`public/assets/models/monsters/borgam_hi3d.glb`（リポジトリに入れない）。決まりは docs/spec.md の 42 章、D-213。
