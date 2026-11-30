# 雷腕獣ボルガム（monster.borgam）のモデルと戦闘データ

v0.86.0（2026-11-29）。利用者の指示「ガルドロスとボルガム実装して」で、ChatGPT の見た目の確認用のモデルを、狩れる種としてゲームへつないだ。
決まりは docs/spec.md の 35 章、決めたことは docs/decisions.md の D-187。

## 出どころ

- 体の形・絵・骨（92 関節）・35 の動き: ChatGPT（ブランチ `chatgpt/borgam-v2-blender-20261129`、コミット d74d8e6。Pull Request は無い。
  `chatgpt-inbox/borgam-v2-blender-20261129/source/`）。ChatGPT の README は「見た目の確認用。戦闘の当たりは未更新」としていた。
- ここへ置く時に、ChatGPT の作業の流れ（CI の workflow と同じ順）を 1 度だけ通して、その結果を置いてある:
  1. `patch_v2.py`（V1 の `build_borgam.py` を V2 へ直す。前腕を太く・目を深く・牙を長く・毛の板・結晶の透過）
  2. `prepare_reference.py`（`reference_tiles.jpg` の切り出しを `material_source/` の絵へ混ぜる。**2 度かけると変わる**ので、道具は置かず、かけた後の絵を置いた）
  3. `blender_sculpt.py`（Blender で、結晶 7 種の面取り。出力が `blender_crystal.json`）
- **Blender は、作る時には要らない**: `blender_crystal.json`（Blender の出力）をリポジトリに入れてある。作り直す時だけ
  `python3 tools/borgam/blender_sculpt.py -- tools/borgam/blender_crystal.json`（`bpy` が要る。ここでは bpy 5.3.0。ChatGPT の CI は Ubuntu の Blender で、
  面取りの結果が頂点の並びまで同じかは確かめていない）。
- Claude が足したもの（`build_borgam.py` の中に「Kari v0.86.0（Claude）」と書いてある所）:
  - 動き 14: 片腕の叩きつけ `pound_l/r`・振り向きざまの裏拳 `backhand_l/r`・噛みつき `bite`・体当たり `tackle`・雷の叩きつけ `thunder_slam`・
    雷の地走り `shock_l/r`・足を引きずる歩き `limp`・180° の向き直り `pivot_l/r`・退き `retreat`・転倒（倒れて起きる）`topple`
  - そのための、手を横へ出す量 `side`・体を前後へ出す量 `lunge`
  - 道具と絵のハッシュ（`digest`）に入れるファイルを、モデルを作る 4 つに限った（戦闘データの道具を直しても、モデルを作り直さない）
  - 体の形・絵・骨・ChatGPT の 35 の動きは変えていない。

## Hi3D の体（v0.104.0。D-213。docs/spec.md の 42 章）

利用者の指示（2026-12-01）「５体目のモンスター実装」と、利用者が Hi3D で作ったモデル `Hi3D-5.glb`（200 万三角形・絵 8K。リポジトリに無い）。

| ファイル | すること |
| --- | --- |
| `hi3d_prepare.py` | Hi3D-5.glb を 18 万三角形・絵 2K へ減らし、+Z 頭・足の裏 0・全長 8.3m に置く → `art-source/monster/borgam/hi3d/borgam_hi3d_review.glb`（入れてある）。VTK が要る（作り直す時だけ） |
| `hi3d_build.py` | 上のモデルを、V2 の骨 92 本の基準の姿勢へ合わせ（`LANDMARKS`・`EXTRA`）、重み（V2 の皮から）・口（`LIP`）・結晶（`_CRYSTAL`）・光る絵を付けて、V2 の骨と 49 の動きと一緒に `tools/out/borgam/borgam_hi3d.glb` へ書く。`ensure_assets.py` が走らせる |

骨・動き・戦闘データ（`borgam:bake`）は V2 のまま。ゲームは Hi3D の体を読み、読めない時と `?borgam=classic` は V2 の体。

## 作り方

| コマンド | すること |
| --- | --- |
| `npm run borgam:build` | モデル `public/assets/models/monsters/borgam_game.glb`（V2。リポジトリに入れない。37MB・372,178 三角形）と、Hi3D の体 `borgam_hi3d.glb`（12.5MB・180,000 三角形）を確かめ、無ければ作る（15 秒ほど）。dev・build・test・assets:validate の前に走る |
| `npm run borgam:bake` | モデルの動きから、戦闘データ（`public/data/*borgam*.json` のうち monsters・actions・tracks・curves・follow）を作り直す |

Python の環境は、フロストアルド・ヴェノルカと同じ（`tools/frostald/requirements.txt`）。

## ファイル

- `build_borgam.py` 体の形・骨・動き・GLB の書き出し（`--quality game|master`。master = 高密度版は、ゲームでは使っていない・確かめていない）
- `make_materials.py` `volume.py` `groom_v2.py` 絵・形・毛の板と結晶（ChatGPT のまま）
- `material_source/` 体の絵の元（`provenance.json` に出どころ）、`reference_tiles.jpg` `reference_regions.json` 原画からの切り出し
- `bake_combat.py` 戦闘データを作る（部位・当たり・技・AI の表・追従の表。値は Kari の仮の値）
- `ensure.mjs` `ensure_assets.py` 確かめて、無ければ作る
- `data/opening_report.json` 後隙の反撃の区間で測った値（bake の出力）

## まだのこと

- 高密度版（約 390 万三角形）は作っていない。結晶の透過は、ゲームでは切ってある（描画が 2 度になる）。
- 牙の折れた見た目は無い（腕・背の結晶は、壊すと欠ける）。
- 装備の系列・幼体・専用の狩場の地形は無い（狩場は、採取ツアー用の霧灯樹海）。
- 原画（ChatGPT が持っている全身と頭の絵）は、リポジトリに無い。
