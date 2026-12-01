# ★4 の大型 = 紡嵐蛛アラグネル（monster.aragnel）のモデルと戦闘データ

v0.112.0（2026-12-01）。利用者の指示「★4モンスター実装A3」と、Hi3D で作ったモデル（A3.glb = 10 本の脚と、上へ立てた毛の腹を持つ蜘蛛。
腹の先は、ひだの縁取りのある漏斗）。★4（中級）から出る新しい種として、技・生態・属性・狩場を Claude が仮に決めて一通り作った。
決まりは docs/spec.md の 47 章、決めたことは docs/decisions.md の D-221。

## 出どころ

- 体の形と絵: 利用者の Hi3D のモデル（200 万三角形・絵 4096 の PNG 2 枚・骨なし・静止の姿・+Z が前。元はリポジトリに入れていない。SHA-256 は species.py の `originalSha`）。
- `../../art-source/monster/aragnel/hi3d/aragnel_hi3d.glb`: 元を gltfpack 0.25 の `-si 0.1 -noq` で約 20 万三角形へ減らし、絵を 4096（色）・2048（金属と粗さ）の JPEG（品質 90）へ直したもの（`hi3d_source/prepare.py`）。
  形と絵は、ここから変えていない（build_aragnel.py が `S` 倍する）。
- 骨・重み・動き・戦闘データ・素材・依頼・装備・生態の案は、すべて Claude（値は仮）。

## 作り方

| コマンド | すること |
| --- | --- |
| `npm run aragnel:build` | モデル `public/assets/models/monsters/aragnel_game.glb`（リポジトリに入れない。約 12MB・49 関節・32 の動き）を確かめ、無ければ作る（20 秒ほど）。dev・build・test・assets:validate の前に走る |
| `npm run aragnel:bake` | モデルの動きから、戦闘データ（`public/data/*aragnel*.json` のうち monsters・actions・tracks・curves・follow・items・loot・quests）と、登録簿の案（`data/bestiary_aragnel.json`）を作り直す |
| `npm run aragnel:equipment` | 系列の装備 `public/data/equipment_aragnel.json`（武器 22・防具 10・レシピ 32。中級で作り、上級は強化）を作り直す |
| `python3 tools/aragnel/field_setup.py` | 狩場（灰繭窪地）へ、巡り方と大型の出口を書く（何度走らせても同じ） |

Python の環境は、ほかの種と同じ（numpy・scipy・Pillow。`tools/frostald/requirements.txt`）。Blender は要らない。

## ファイル

- `species.py` 種の表（骨の位置 = 届いたモデルの面を脚の先から面の上の距離でたどった中心の線から読んだ値・太さ・あごの範囲・属性・体力・狩場）
- `build_aragnel.py` 骨 49（頭胸部・頭・牙 2・腹柄・腹 3・脚 5 本 × 左右 × 付け根・膝・足・先）・重み・動き（`params` = 構えの値、`pose` = 骨の回転と脚の IK）・GLB の書き出し
- `bake_aragnel.py` 部位（`PARTS`）・攻撃（`ATTACKS`）・地面の判定（`HAZARDS`）・技の移動（`MOVES`）・回る技（`SPINS`）・AI の表（`CHOICES`）・素材・依頼・登録簿の案
- `gen_equipment.py` 系列の装備、`field_setup.py` 狩場、`ensure.mjs` `ensure_assets.py` 確かめて、無ければ作る
- `data/aragnel_opening_report.json` 後隙の反撃の区間で測った値（bake の出力）、`data/bestiary_aragnel.json` 登録簿の案（`npm run bestiary:import` へ渡した物）
- 描画は src/render/wyvernRig.ts（霧翼竜・焔殻竜と同じ描画。種の表 `KINDS` の `aragnel`）

## 体と動きの決まり

- 座標は Y 上・+Z 前・m。+X が体の左。全長 7.8m・全高 7.0m（立てた腹の先）・全幅 8.7m（脚）。
- 重みは、骨の線（区間）からの近さ ÷ 線の太さで混ぜ、皮の上で 4 回ならす。脚の線は、胴の幅（|x| < 0.10）の内では測らない（胴の腹を脚へ付けない）。
- 脚は IK（付け根・膝・足の 2 本の骨。足先は足の子）。膝の向きは、基準の姿の向き（上と外）を保つ。歩みは、左右と前後で交互の 2 組に、前から後ろへ少しずつ遅らせた波。
- 腹は 3 節（腹柄から曲げを 3:3.5:3.5 に分ける）。`abd` が + で前へ倒れる（腹の叩きつけ・風・糸）。腹の先（abd_3）は、大きさの鍵で開く（`flare`）。
- 攻撃の後は、頭胸部を下げて頭を地面の近くで止める（`REC`）。後隙の反撃の区間は、ここから bake が測る（12 の技の全部にある）。
- 骨・動きの名前と長さを変えたら bake し、`ensure_assets.py` の数と tests/aragnel.test.ts を合わせる。

## まだのこと

- 専用の声・効果音は無い（ほかの種の合成音を使う）。糸と風の見た目は、地面の判定の灰白（ash）を使う（専用の糸の見た目は無い）。
- 壊した頭の見た目は変わらない（風嚢だけ、腹の先がしぼむ）。脚の切断は無い。原画が無い（図鑑の絵は、モデルをゲームの画面で撮ったもの）。装備の専用の形は無い。
- 値（体力・威力・間合い）は机上の値。人の手での狩り・iPhone での重さは確かめていない。

## 歩き（v0.116.0）

脚の歩き・走りと、技で進む時の踏み替えは `tools/gaitkit.py`（docs/spec.md の 50.1）。歩幅を変えたら、描画の rig の歩幅も同じ値にする。
