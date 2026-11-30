# スパインゲイルの Hi3D モデル（元の資料）

利用者が Hi3D（画像から 3D を作る道具）で作ったスパインゲイルのモデル。2026-12-01 00:04 に Claude へ添付された `Hi3D-2.glb`（「次のモンスターのモデル」）を、Claude が 18 万三角形・絵 2K へ減らしたもの。

| ファイル | 中身 |
|---|---|
| `spinegale_hi3d_source.glb` | 静止モデル（骨なし）。180,000 三角形・95,179 頂点・絵 2048 px × 2（色、粗さと金属。JPEG）。モデルの座標は 1 = 5.0m（全長 1.0・+Y 上・+Z 頭）。SHA-256 `e6ba73fb6ff72d96c5934412332db99c297c50a41e1595a856d29ebb6496f498` |

元の `Hi3D-2.glb`（**リポジトリには無い**）: 50,310,876 バイト・2,000,000 三角形・1,015,621 頂点・絵 8192 px × 2（JPEG）・材質 1 つ（`pbr_material`）。SHA-256 `0f3e64aa65ff9a90e0ecfc6b5c3bb8212ba588b2c5fbce7fd12246fbffa28272`。

減らし方（一度だけ。ビルドでは走らない。道具は `tools/spinegale/hi3d_source/`）:

1. `decimate_blender.py`: Blender（bpy 5.3）で読み（頂点をまとめる）、Decimate（collapse・三角形のまま）で 180,000 三角形へ。形と UV だけを書く。
2. `repack.py`: 減らした形に、元の絵 2 枚を 2048 px へ縮めて付ける（色は JPEG の質 90、粗さと金属は 86）。材質は元と同じ（`metallicFactor` 1・`roughnessFactor` 1）。

ゲームが読むのは、このモデルを `tools/spinegale/hi3d_build.py`（`npm run spinegale:build` の後半）が、これまでの体（`spinegale_v3_game.glb`）の骨 77 本と 53 の動きへ付けた
`public/assets/models/monsters/spinegale_hi3d.glb`（リポジトリに入れない）。決まりは docs/spec.md の 41 章、D-211。
