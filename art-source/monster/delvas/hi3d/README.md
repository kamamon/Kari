# デルヴァスの Hi3D モデル（元の資料）

利用者が Hi3D（画像から 3D を作る道具）で作ったデルヴァスのモデル。2026-12-01 にチャットへ添付された `Hi3D-6.glb`
（200 万三角形・1,020,812 頂点・絵 8192 px × 2（色、粗さと金属）。骨なし。SHA-256 `6fdbd83de820fceef4a588406909bfa9098e92bd819bf2c4bdbf06304848c365`。
51MB のため、**リポジトリには無い**）を、Claude が減らしたもの。

| ファイル | 中身 |
|---|---|
| `delvas_hi3d_review.glb` | 静止モデル（骨なし）。200,000 三角形・120,813 頂点・色の絵 4096 px・粗さと金属の絵 2048 px。座標は Hi3D のまま（長い向き = z の長さ 1・+Y 上・+Z 頭） |
| `manifest.json` | 頂点・三角形・大きさ・ハッシュ（元と、このモデル） |
| `prepare_hi3d.py` | 減らした道具（VTK の二次誤差の間引き。UV も誤差に入れ、体積を保つ）。ガルドロスの prepare_hi3d_chatgpt.py（ChatGPT）と同じ考え方。`python3 prepare_hi3d.py Hi3D-6.glb` |

ゲームが読むのは、このモデルを `tools/delvas/hi3d_build.py`（`npm run delvas:build`）が、デルヴァスの骨 67 本・動き 42 へ付けた
`public/assets/models/monsters/delvas_hi3d.glb`（リポジトリに入れない）。決まりは docs/spec.md の 36.9、D-212。
