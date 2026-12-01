# ★3 の緊急の 2 種（霧翼竜ヴェイラーン monster.veilarn・焔殻竜イグナヴォルグ monster.ignavorg）のモデルと戦闘データ

v0.110.0（2026-12-01）。利用者の指示「９体目と１０体目は★３から★４に上がるための緊急クエスト。２体ともそれぞれ狩猟しないと次にいけない」と、
Hi3D で作ったモデル 2 体（Hi3D_9.glb = 白から真珠色の翼竜、Hi3D_10.glb = 赤茶の翼竜）。グラボッグ（9 種目）が先に入っていたので、10・11 種目
（図鑑 No.11・No.12）として足すことと、技・生態・属性・狩場を Claude が仮に決めて一通り作ることを、利用者が選んだ。
決まりは docs/spec.md の 46 章、決めたことは docs/decisions.md の D-219。

## 出どころ

- 体の形と絵: 利用者の Hi3D のモデル（どちらも 200 万三角形・絵 4096 の PNG 2 枚・骨なし・静止の姿・-X が前。元はリポジトリに入れていない。SHA-256 は species.py の `sourceSha`）。
- `../../art-source/monster/<種>/hi3d/<種>_hi3d.glb`: 元を gltfpack 0.25 の `-si 0.1 -noq` で約 20 万三角形へ減らし、絵を 4096（色）・2048（金属と粗さ）の JPEG（品質 90）へ直したもの。
  形と絵は、ここから変えていない（build_wyvern.py が、前を +Z へ回し、`S` 倍する）。
- 骨・重み・動き・戦闘データ・素材・依頼・装備・生態の案は、すべて Claude（値は仮）。

## 作り方（種は veilarn か ignavorg）

| コマンド | すること |
| --- | --- |
| `npm run <種>:build` | モデル `public/assets/models/monsters/<種>_game.glb`（リポジトリに入れない。約 12MB・49 関節・31 の動き）を確かめ、無ければ作る（20 秒ほど）。dev・build・test・assets:validate の前に走る |
| `npm run <種>:bake` | モデルの動きから、戦闘データ（`public/data/*<種>*.json` のうち monsters・actions・tracks・curves・follow・items・loot・quests）と、登録簿の案（`data/bestiary_<種>.json`）を作り直す |
| `npm run <種>:equipment` | 系列の装備 `public/data/equipment_<種>.json`（武器 33・防具 15・レシピ 48）を作り直す |
| `python3 tools/wyvern/field_setup.py --species <種>` | 狩場（重霧環谷・燠脈台地）へ、巡り方と大型の出口を書く（何度走らせても同じ） |

Python の環境は、ほかの種と同じ（numpy・scipy・Pillow。`tools/frostald/requirements.txt`）。Blender は要らない。

## ファイル

- `species.py` 種ごとの表（骨の位置 = 届いたモデルを 0.05 の格子で撮った絵から読んだ値・太さ・口の線・属性・体力・狩場）。ヴェイラーンは、届いた姿が右の脚を前へ踏み出しているので、右の脚だけ別の値（`fore_r`・`hind_r`）
- `build_wyvern.py` 骨 49（胴・首 2・頭・あご・尾 5・脚 5×4・翼 7×2 = 腕 2・手首・指 4）・重み・動き（`params` = 構えの値、`pose` = 骨の回転と脚の IK）・GLB の書き出し
- `bake_wyvern.py` 部位（`PARTS`）・攻撃（`ATTACKS`）・地面の判定（`HAZARDS`）・技の移動（`MOVES`）・回る技（`SPINS`）・AI の表（`CHOICES`）・素材・依頼・登録簿の案
- `gen_equipment.py` 系列の装備、`field_setup.py` 狩場、`ensure.mjs` `ensure_assets.py` 確かめて、無ければ作る
- `data/<種>_opening_report.json` 後隙の反撃の区間で測った値（bake の出力）、`data/bestiary_<種>.json` 登録簿の案（`npm run bestiary:import` へ渡した物）

## 体と動きの決まり

- 座標は Y 上・+Z 前・m。+X が体の左。ヴェイラーン = 全長 10.0m・全幅 6.0m（翼）、イグナヴォルグ = 全長 9.6m・全幅 9.0m（翼）。
- 重みは、骨の線（区間）からの近さ ÷ 線の太さで混ぜ、皮の上で 4 回ならす。胴・首・尾の線は、下へは狭く測る（腹より下の足先を胴へ付けない）。
- 脚は IK。肘・膝の向きは、基準の姿の向き（前脚の肘は後ろ・後脚の膝は前）を保つ。首を曲げても、頭の向きはあまり変えない（`head - 0.9 × neck`）。
- 届いた姿は翼を高く上げているので、地上では少し下ろしてたたむ（`WING_REST`）。空へ上がる技（空からの雨・急降下・退き）は、胴の骨を持ち上げ、脚は体に付いていく。
- 攻撃の後は、首を下げて頭を地面の近くで止める（`REC`）。後隙の反撃の区間は、ここから bake が測る（11 の技の全部にある）。
- 骨・動きの名前と長さを変えたら bake し、`ensure_assets.py` の数と tests/wyvern.test.ts を合わせる。

## まだのこと

- 専用の声・効果音は無い（ほかの種の合成音を使う）。壊した頭・尾の見た目は変わらない（翼だけ、指の骨が縮む）。尾の切断は無い。
- 原画が無い（図鑑の絵は、モデルをゲームの画面で撮ったもの）。装備の専用の形は無い。
- 値（体力・威力・間合い）は机上の値。人の手での狩り・iPhone での重さは確かめていない。

## 歩き（v0.116.0）

脚の歩き・走りと、技で進む時の踏み替えは `tools/gaitkit.py`（docs/spec.md の 50.1）。歩幅を変えたら、描画の rig の歩幅も同じ値にする。
