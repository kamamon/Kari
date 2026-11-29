# ガルドロスの Hi3D モデル（元の資料）

利用者が Hi3D（画像から 3D を作る道具）で作ったガルドロスのモデルを、ChatGPT が 18 万三角形・絵 2K へ減らしたもの。
利用者の ZIP `Kari_Galdros_Hi3D_candidate.zip`（2026-11-30 00:08 に Claude へ添付。SHA-256 `b19698e8929df801bdaba5e2776b6deeb12019e27e9a2c54ac37608063042a8d`）の中身。

| ファイル | 中身 |
|---|---|
| `galdros_hi3d_review.glb` | 静止モデル（骨なし）。179,999 三角形・105,830 頂点・絵 2048 px × 2（色、粗さと金属）。全長 5.8m・+Y 上・+Z 頭。SHA-256 `fc7500f35ff9e8e576457496c69e6c8e2878312aaad032e7bfba97172fe3507d`（manifest と照合した） |
| `README_chatgpt.txt`・`manifest_chatgpt.json` | ChatGPT の説明と、頂点・面の数・大きさ・ハッシュ |
| `prepare_hi3d_chatgpt.py` | ChatGPT が、Hi3D の出力（200 万三角形・絵 8K。原本 `hi3d-galdros_1.glb`。SHA-256 `8ac81d28…0a1468`。**リポジトリには無い**）から、このモデルを作った道具（資料。ここでは走らせていない。VTK が要る） |

ゲームが読むのは、このモデルを `tools/galdros/hi3d_build.py`（`npm run galdros:build`）が、いまの骨 79 本へ付けた
`public/assets/models/monsters/galdros_hi3d.glb`（リポジトリに入れない）。決まりは docs/spec.md の 39 章、D-204。
ChatGPT の導入の案（Pull Request #63 の `chatgpt-inbox/galdros-hi3d-20261129/`。重みを、これまでの体から写す）は、資料として読み、使っていない。
