# 沼呑蛙グラボッグ（monster.grabog）のモデルと戦闘データ

v0.109.0（2026-12-01）。利用者の指示「９体目実装」（Hi3D で作った巨大ツノガエルのモデル Hi3D_9巨大ツノガエル.glb を添付）と、
作り方の選択「A」（技・生態・狩場まで Claude が仮に決めて一通り作る）で、Claude が狩れる種として作った。
決まりは docs/spec.md の 45 章、決めたことは docs/decisions.md の D-218。

## 出どころ

- 体の形と絵: 利用者の Hi3D のモデル（200 万三角形・絵 8192×8192 が 2 枚・骨なし・静止の姿。SHA-256 2ee09e58307e7840d135d09cbf73c3f2daaf4918aaf0356d3269bb177a4d945a。
  元はリポジトリに入れていない）。
- `../../art-source/monster/grabog/hi3d/grabog_hi3d.glb`: 元を gltfpack 0.25 の `-si 0.1 -noq` で 199,988 三角形へ減らし、絵を 4096（色）・2048（金属と粗さ）の JPEG（品質 90）へ直したもの。
  形と絵は、ここから変えていない（向き = 届いたまま +Z が前、大きさ = 5.5 倍）。
- 骨・重み・舌・動き・戦闘データ・素材・依頼・装備・生態の案は、すべて Claude（値は仮）。

## 作り方

| コマンド | すること |
| --- | --- |
| `npm run grabog:build` | モデル `public/assets/models/monsters/grabog_game.glb`（リポジトリに入れない。11.5MB・200,888 三角形・33 関節・34 の動き）を確かめ、無ければ作る（12 秒ほど）。dev・build・test・assets:validate の前に走る |
| `npm run grabog:bake` | モデルの動きから、戦闘データ（`public/data/*grabog*.json` のうち monsters・actions・tracks・curves・follow・items・loot・quests）と、登録簿の案（`data/bestiary_grabog.json`）を作り直す |
| `npm run grabog:equipment` | 系列の装備 `public/data/equipment_grabog.json`（武器 33 = 麻痺・防具 15・レシピ 48）を作り直す |
| `python3 tools/grabog/field_setup.py` | 沈根沢地（`public/data/fields/sunkenroot.json`）へ、巡り方と大型の出口を書く（何度走らせても同じ） |

Python の環境は、ほかの種と同じ（numpy・scipy・Pillow。`tools/frostald/requirements.txt`）。Blender は要らない。

## ファイル

- `build_grabog.py` 骨（`BONES`。届いたモデルの座標で、手で読んだ位置）・重み（`weights`）・舌（`tongue_mesh`）・動き（`params` = 構えの値、`pose` = 骨の回転と脚の IK）・GLB の書き出し
- `bake_grabog.py` 部位（`PARTS`）・攻撃（`ATTACKS`）・地面の判定（`HAZARDS`）・技の移動（`MOVES`）・回る技（`SPINS`）・AI の表（`CHOICES`）・素材・依頼・登録簿の案
- `gen_equipment.py` 系列の装備、`field_setup.py` 狩場、`ensure.mjs` `ensure_assets.py` 確かめて、無ければ作る
- `data/opening_report.json` 後隙の反撃の区間で測った値（bake の出力）、`data/bestiary_grabog.json` 登録簿の案（`npm run bestiary:import` へ渡した物）

## 体と動きの決まり

- 座標は Y 上・+Z 前・m。+X が体の左。全長 5.5m・全高 3.65m・全幅 5.2m。腹を地面につけて座った姿が基準。
- 骨 33: root・body・pelvis・chest・head（snout = 鼻先の印）・jaw（lip = 下くちびるの印）・舌 4 本・throat（鳴き袋。大きさを動かす）・前脚 5×2・後脚 5×2。
  名前・数・親子を変えたら、`ensure_assets.py` の数・描画（`src/render/grabogRig.ts`）・戦闘データを合わせる。
- 舌は、伸ばしていない時は舌の付け根の骨を 0.04 倍に縮めて口の奥へ隠す。伸ばす時は、舌の骨の間（3 つ）を等しく伸ばす（最長 9m）。
- 後脚は皮が胴とつながっていて、伸ばすと皮が大きく伸びる。跳ぶ時・蹴る時は、後脚を畳んだまま少しだけ動かす（`hop` の後脚の後ろへの量は `back × 0.3`）。
- 攻撃の後は、低くかがんで止まる（`REC`）。後隙の反撃の区間は、ここから bake が測る（14 の技の全部にある）。

## まだのこと

- 専用の声・効果音は無い（ほかの種の合成音を使う）。壊した背の角・頭の見た目は変わらない（鳴き袋だけ、しぼむ）。
- 原画が無い（図鑑の絵は、モデルを撮ったもの）。装備の専用の形は無い。
- 値（体力・威力・間合い）は机上の値。人の手での狩り・iPhone での重さは確かめていない。

## 歩き（v0.116.0）

脚の歩き・走りと、技で進む時の踏み替えは `tools/gaitkit.py`（docs/spec.md の 50.1）。歩幅を変えたら、描画の rig の歩幅も同じ値にする。
