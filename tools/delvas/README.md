# 砂潜蛇デルヴァス（monster.delvas）のモデルと戦闘データ

v0.88.0（2026-11-29）。利用者の指示「次のモンスター登録したので仕上げまでして」で、ChatGPT の Pull Request #59 の届け物を、狩れる種としてゲームへつないだ。
決まりは docs/spec.md の 36 章、決めたことは docs/decisions.md の D-190〜。ChatGPT の説明と検査の記録は docs/source/delvas-20261129/。

## 出どころ

- ChatGPT の Pull Request #59（ブランチ `chatgpt/delvas-v1-20261129`。コミット 162e42d）の
  `chatgpt-inbox/delvas-v1-20261129/Delvas_V1_reproducible_source.zip`（SHA-256 801bb4909ca1…cbf266a。README の値と一致）。
- 中身は、作り直せる元（Python。数値と絵だけ。通信・外部の実行は無いことを、読んで確かめた）:
  `build_delvas.py`（形・骨 67・皮・絵・動き 42・GLB の書き出し）、`bake_delvas.py`（戦闘データ）、`validate_delvas.py`（GLB と軌道の照合）、
  `blender_prepare.py`（Blender で開く用。ここでは使っていない・確かめていない）。絵の元の画像は無い（絵も道具が作る）。
- 届いたままの道具でここで作ったモデルは、ChatGPT の出力とバイトまで同じだった（`delvas_game.glb` の SHA-256 81292b657b45…a81877a7）。
  **いまのモデルは、転倒・討伐・捕獲の動きの尾を直したので、その値と合わない**（下の「Claude が変えた所」。いまの値は f78e8deedcf9…a2ff787e。形・骨・絵・ほかの 39 の動きは同じ）。

## Claude が変えた所（`Kari（Claude` と書いてある所）

- `build_delvas.py`（1 か所）: **転倒・討伐・捕獲の動きで、尾が地面の下へ沈んでいたのを直した**。もとは、横倒しの体の向きのまま尾（胴の後ろの 25 節）を横へ丸めていたので、
  丸まりが下を向き、尾の先が地面の 3.2m 下にあった。尾の初めの 8 節で体のひねりを少しずつ戻し、平らに戻った 9 節目から丸める（付け根を少し下げて、尾の先が地面に着く）。
  前半身（胸・前脚・頭）の横倒しと、ほかの 39 の動き・形・骨・絵は、届いたまま。
- `bake_delvas.py`:
  - 出力の置き場所（ゲームのデータは public/data、図鑑の案と後隙の測った値は tools/delvas/data）
  - 無属性は `element` を書かない（`'none'` は属性の id に無い）
  - 1 つの狩場（調査区画）で出る所を、狩人の出る所から 16m 離した
  - **砂に潜る技（砂中突進・突き上げ）を、AI の表へ入れた**: 技データに `burrow`（潜っている tick の区間。ChatGPT の burrow_contract.json の値。
    突き上げは、背が出たままなので `exposed` = 当たりと押し合いを残す）と、モンスターのデータに `burrowGrounds`（潜ってよい砂地 = 硝砂海岸の砂のエリアと、1 つの狩場）。
    向きを合わせるのは、出る前の予告の始まりまで（その後は追わない）。音の合図
  - **技の威力を 0.9 倍**（`DAMAGE_SCALE`。20〜33 → 18〜30。狩りの通しの検査で、正面に立ち続ける近接が 3 度力尽きたため）
  - 押し合いの円から、尾の先を外した（尾を振る技で、尾の無い所に見えない壁が残るため）
  - 後隙の反撃の狙える部位: 尾と体の横薙ぎ 4 つは、薙いだ側の前脚（ほかは頭のまま）
- `validate_delvas.py`・`blender_prepare.py` は、届いたまま。
- `ensure.mjs`・`ensure_assets.py` は、ほかの種と同じ作りに書き直した（Python の環境は tools/frostald/requirements.txt。形の確かめを足した）。
- 系列の装備の道具 `gen_equipment.py` は、Claude（ChatGPT の届け物に、装備は無かった）。

## v0.90.0: 原画に合わせた形と絵（Claude。D-197。docs/spec.md の 36.7）

利用者の指示「デルヴァスの見た目がチープ。Blenderなども使って原画そっくりに作って」で、皮の形・細部・絵を作り直した。
**骨 67・動き 42 は `build_delvas.py` のまま**（戦闘データは、骨の動きだけから作るので、変わらない）。

| ファイル | もの |
| --- | --- |
| `art_model.py` | 形: 頭（鋤の形・小さな鱗・角・縁のぎざぎざ・目・口と歯）、胴と尾（輪になった鱗板・背の稜・帯の色）、前脚（腕・手・指 5 本・爪） |
| `art_textures.py` | 絵: 鱗板の図集（2048）・細かい鱗・爪・口・目。色は、原画から測った値 |
| `../sculptkit.py` | 共通の道具（輪になって重なる鱗 `shingles`・曲がった筒・角・歯・雑音・法線の絵）。アルヴォーダも使う |
| `blender_ao.py` | Blender（Cycles）で、陰を頂点へ焼く道具。出力が `blender_ao.npz`（リポジトリに入れてある。CI は Blender を使わない） |

- 形を変えた時: `python3 tools/delvas/blender_ao.py`（`bpy` の入った python3。約 40 秒）→ `npm run delvas:build` → 出た三角形の数を `ensure_assets.py`・`tests/delvas.test.ts`・`docs/asset-manifest.json` へ。
- ChatGPT の V1 の形（回転体の胴 + ひし形の板。184,096 三角形）は、`python build_delvas.py --v1` で作れる。
- v0.92.0: 背殻（部位 back）の上の鱗板は材質 `shell`、稜のとげは `crest`、壊した時の折れた切り株は `crest_broken`（絵は `plate` と共有。`src/render/delvasRig.ts` が、材質の名前で入れ替える。名前を変えない）。
- 見比べ方: Blender で描く（`import bpy` → GLB を読んで Cycles）か、ゲームの画面。原画は `art-source/monster/concepts/delvas_concept_d.png`・`delvas_model_sheet.png`。

## 作り方

| コマンド | すること |
| --- | --- |
| `npm run delvas:build` | モデル `public/assets/models/monsters/delvas_game.glb`（リポジトリに入れない。v0.90.0 から 27.1MB・171,651 三角形）を確かめ、無ければ作る（約 10 秒）。dev・build・test・assets:validate の前に走る |
| `npm run delvas:bake` | モデルの動きから、戦闘データ（`public/data/*delvas*.json` のうち monsters・actions・tracks・curves・follow・items・loot・quests）を作り直す |
| `npm run delvas:equipment` | 系列の装備 `public/data/equipment_delvas.json` を作り直す |

## まだのこと

- 軽い版（mobile）・高密度版（master）は、ゲームでは使っていない。Blender での編集は確かめていない。
- 背殻の壊れた見た目は無い（目の上の角と掘爪は、壊すと縮む）。装備の専用の形と絵は無い。原画は v0.89.0 で届いた（図鑑の絵は原画。以前は、モデルを狩場で撮ったもの）。
- 狩場は、採取ツアー用の硝砂海岸（戦闘用に作った地形ではない。砂のエリアと、洞の床・岩棚の区別は、エリアの名前から決めた）。
- 音は、ガルドロスの音を借りている（専用の声・砂の音は無い）。

## Hi3D の体（D-212。docs/spec.md の 36.9）

利用者の指示（2026-12-01）「６体目のモンスター実装」（Hi3D-6.glb を添付）。体の形と絵を、利用者が Hi3D で作ったモデルへ替えた。
**骨 67・動き 42・戦闘データは、`delvas_game.glb`（上の道具の出力）のまま**。

| ファイル | もの |
| --- | --- |
| `hi3d_build.py` | `art-source/monster/delvas/hi3d/delvas_hi3d_review.glb` を、`delvas_game.glb` の骨と動きへ付けて、`public/assets/models/monsters/delvas_hi3d.glb`（リポジトリに入れない）を作る。`--debug <npz>` で途中の値 |
| `ensure.mjs` | `delvas_game.glb` の後に、元・道具・`delvas_game.glb` のハッシュ（`tools/out/delvas/hi3d_stamp.json`）が変わった時だけ `hi3d_build.py` を走らせる（`--force` で必ず） |

- 元のモデルを差し替える時: `art-source/monster/delvas/hi3d/prepare_hi3d.py`（VTK が要る）で減らし、`hi3d_build.py` の `SRC_SHA` と点の表（`Z_BODY`・`CORNER_H`・`SNOUT_H`・`JAW_FRONT`・`HEAD_HALF`・`ARM_H`）を合わせ直す。
  点は、Hi3D の座標（長い向きを 13.38 倍・左右の中心 0・最も低い所 0）で測る。`tests/delvas-hi3d.test.ts` のハッシュ・三角形の範囲、素材台帳、`tools/smoke.mjs` の三角形の範囲も合わせる。
- 骨や動きを変えた時（`build_delvas.py`）: `delvas_game.glb` が変わるので、Hi3D の体も作り直される（骨の位置を大きく変えたら、`ARM_R`・`CORNER_R`・`SNOUT_R` も合わせる）。

## 砂に潜る技の後の、背を出して休む隙（v0.107.0。D-216。docs/spec.md の 36.10）

- `build_delvas.py` の `REST`（沈み始め・休む始め・休む終わり・出終わりの tick）と `REST_DEPTH`: 砂中突進・突き上げの動きの最後に、砂へ沈めて背を出して休む姿。技の長さ（`ATT` の最初の値）も、それに合わせて 396・368。
- `bake_delvas.py` の `BURIED_PARTS`・`BURIED_COLLISION`: 技データの `buried`（出ている部位・押し合いの円）。後隙の反撃は、休む間の背殻（`REST` から決める）。
- 休む長さを変える時は `REST` と `ATT` の長さを直して `npm run delvas:bake`（モデル・Hi3D の体・戦闘データが作り直される）。`tests/delvas.test.ts` の区間の数も合わせる。

