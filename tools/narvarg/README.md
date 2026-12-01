# ★4 の大型 = 氷鬚獣ナルヴァーグ（monster.narvarg）のモデルと戦闘データ

v0.113.0（2026-12-01）。利用者の指示「★４モンスターA2実装」と、Hi3D で作ったモデル `A2.glb`（灰青の厚い皮・口の鬚・首の鬣・
左へ曲がって高く巻き上がる尾と、鯨のような尾びれを持つ四足の獣）。これまでの選び方（技・生態・属性・狩場は Claude が仮に決めて一通り作る）に沿って、
★4（中級）で初めて出る種として作った。決まりは docs/spec.md の 48 章、決めたことは docs/decisions.md の D-222。

## 出どころ

- 体の形と絵: 利用者の Hi3D のモデル（102 万頂点・198 万三角形・絵 4096 の PNG 2 枚・骨なし・静止の姿・+X が前。元はリポジトリに入れていない。SHA-256 は spec.py の `sourceSha`）。
- `../../art-source/monster/narvarg/hi3d/narvarg_hi3d.glb`: 元を gltfpack 0.25 の `-si 0.1 -noq` で 198,464 三角形へ減らし、絵を 4096（色）・2048（金属と粗さ）の JPEG（品質 90）へ直したもの。
  形と絵は、ここから変えていない（build_narvarg.py が、前を +Z へ回し、5.5 倍する）。
- 骨・重み・動き・戦闘データ・素材・依頼・装備・生態の案は、すべて Claude（値は仮）。

## 作り方

| コマンド | すること |
| --- | --- |
| `npm run narvarg:build` | モデル `public/assets/models/monsters/narvarg_game.glb`（リポジトリに入れない。約 12MB・36 関節・31 の動き）を確かめ、無ければ作る（15 秒ほど）。dev・build・test・assets:validate の前に走る |
| `npm run narvarg:bake` | モデルの動きから、戦闘データ（`public/data/*narvarg*.json` のうち monsters・actions・tracks・curves・follow・items・loot・quests）と、登録簿の案（`data/bestiary_narvarg.json`）を作り直す |
| `npm run narvarg:equipment` | 系列の装備 `public/data/equipment_narvarg.json`（武器 22・防具 10・レシピ 32。中級と上級の 2 級）を作り直す |
| `python3 tools/narvarg/field_setup.py` | 鉛雲高地（`public/data/fields/leadcloud.json`）へ、巡り方と大型の出口を書く（何度走らせても同じ） |

Python の環境は、ほかの種と同じ（numpy・scipy・Pillow。`tools/frostald/requirements.txt`）。Blender は要らない。

## ファイル

- `spec.py` 種の表（骨の位置 = 届いたモデルを輪切りにして測った値・太さ・口の線・属性・体力・狩場）。右の脚は、届いた姿で少しずれているので別の値（`fore_r`・`hind_r`）
- `build_narvarg.py` 骨 36（胴・首 2・頭・あご・尾 5・尾びれ・脚 5×4）・重み・動き（`params` = 構えの値、`pose` = 骨の回転と脚の IK）・GLB の書き出し。
  作りは tools/wyvern/build_wyvern.py と同じ（翼と、飛んでエリアを移る動きは無い）
- `bake_narvarg.py` 部位（`PARTS`）・攻撃（`ATTACKS`）・地面の判定（`HAZARDS`）・技の移動（`MOVES`）・回る技（`SPINS`）・AI の表（`CHOICES`）・素材・依頼・登録簿の案
- `gen_equipment.py` 系列の装備、`field_setup.py` 狩場、`ensure.mjs` `ensure_assets.py` 確かめて、無ければ作る
- `data/opening_report.json` 後隙の反撃の区間で測った値（bake の出力）、`data/bestiary_narvarg.json` 登録簿の案（`npm run bestiary:import` へ渡した物）

## 体と動きの決まり

- 座標は Y 上・+Z 前・m。+X が体の左。全長 8.55m・全高 4.58m（立てた尾びれの先。背は約 3.0m）・全幅 3.78m。
- 届いた姿は、頭を少し右へ向け、尾を左へ曲げて上へ巻き上げている。これを基準の姿にする（骨の位置も、その形に沿って置いた）。
- 重みは、骨の線（区間）からの近さ ÷ 線の太さで混ぜ、皮の上で 4 回ならす。脚の線は、背の高さより上へは届かない。胴・首の線は下へは狭く測る。
- 口は鬚に隠れているので、あごは小さく開く（`jaw × 0.6`）。口の線は、右へ寄った頭の中心（`mouth.x0`）から測る。
- 尾は、根元の 2 節が上下（tpitch）をよく効かせ、先の節は弱く、左右（tyaw）は先ほど強い。尾びれの骨（`fluke`）は、尾びれだけを振る。
- 攻撃の後は、首を下げて頭を地面の近くで止める（`REC`）。後隙の反撃の区間は、ここから bake が測る（11 の技の全部にあり、どれも頭）。
- 骨・動きの名前と長さを変えたら bake し、`ensure_assets.py` の数と tests/narvarg.test.ts を合わせる。

## 技（11）と、そのほかの動き

噛みつき・尾びれの薙ぎ払い（その場で一回り）・左右の体当たり（肩から横へ）・突進・凍える息（地面に氷の線）・三連の氷の息・跳び退きながらの息・
尾びれの叩きつけ（振り上げてから後ろへ叩きつけ、周りに氷が突き出る）・腹滑り（倒れ込んで長く滑る）・のしかかり。
ほかに、咆哮・威嚇（尾びれを立てて振る）・跳び退き・向き直り 4 つ・歩き・速歩・走り・足を引きずる歩き・怯み・転倒・気絶・眠り・罠・麻痺・捕獲・討伐。
尾びれを壊すと、尾びれの叩きつけを出さない（src/game/monster.ts）。描画は src/render/narvargRig.ts（壊した尾びれは骨を 0.72 倍・怒ると青白く光る）。

## まだのこと

- 専用の声・効果音は無い（ほかの種の合成音を使う）。壊した頭の見た目は変わらない（尾びれだけ、縮む）。尾の切断は無い。
- 原画が無い（図鑑の絵は、モデルをゲームの画面で撮ったもの）。装備の専用の形は無い。
- 値（体力・威力・間合い）は机上の値。人の手での狩り・iPhone での重さは確かめていない。

## 歩き（v0.116.0）

脚の歩き・走りと、技で進む時の踏み替えは `tools/gaitkit.py`（docs/spec.md の 50.1）。歩幅を変えたら、描画の src/render/narvargRig.ts の STRIDE も同じ値にする。技の移動の表 `MOVES` は build_narvarg.py にあり、bake が読む。
