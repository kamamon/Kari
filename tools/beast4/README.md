# ★4 の 4 種のモデルと戦闘データ

v0.118.0 に作り、v0.119.0（2026-12-02）で初級の ★4 へ置いた。利用者の指示「★４モンスター追加」（Hi3D で作ったモデル 4 体 `_4A1.glb`〜`_4A4.glb` を添付）で、
Claude が種ごとに名前・技・生態・属性・狩場を仮に決めて、狩れる種として作った（それまでの Hi3D の種と同じく、決めるのは Claude の方を選んでいる）。
決まりは docs/spec.md の 53 章、決めたことは docs/decisions.md の D-228。

| 種 | 届いたモデル | 体 | 属性・状態異常 | 狩場 | 図鑑 |
| --- | --- | --- | --- | --- | --- |
| 轟嚢熊ドゥルガンド `monster.durgand` | `_4A1.glb`（茶色の熊・のどに袋 2 つ） | 全長 7.9m・骨 35・動き 28 | 風・気絶（轟嚢の咆哮） | 錆星高原 | No.17 |
| 噴鼻獣ナズロク `monster.nazrok` | `_4A2.glb`（橙色・大きな鼻の穴・長い尾） | 全長 8.7m・骨 36・動き 28 | 水（鼻の水噴射） | 雨裂断崖 | No.18 |
| 毒尾蜥スコルヴァ `monster.skorva` | `_4A3.glb`（赤い大蜥蜴・巻き上げた尾の先に針） | 全長 10.0m・骨 38・動き 29 | 毒（尾の針・吐きかけ）。尾は切れる | 枯響河床 | No.19 |
| 熾甲獣バルカドン `monster.balkadon` | `_4A4.glb`（黒褐色の太い体・肩に赤い甲殻） | 全長 8.2m・骨 35・動き 28 | 火（火の息・叩きつけの火の噴き出し） | 伏熱石原 | No.20 |

どれも初級の ★4 の狩猟（`quest.<種>.r1`。依頼の掲示の `progression` の ★4 = ★4 の緊急 2 件の後に開く。docs/spec.md の 52 章）が 1 件。中級（★4）と上級（★6）の狩猟もデータとして 1 件ずつあるが、いまは受付に出ない。初級の装備はまだ無い。

## 出どころ

- 体の形と絵: 利用者の Hi3D のモデル（約 200 万三角形・絵の PNG・骨なし・静止の姿。元はリポジトリに入れていない。SHA-256 は species.py の sourceSha）。
- `../../art-source/monster/<種>/hi3d/<種>_hi3d.glb`: 元の絵を 4096（色）・2048（金属と粗さ）の JPEG（品質 90）へ直してから、gltfpack 0.25 の `-si 0.1 -noq` で約 20 万三角形へ減らしたもの。
  形と絵は、ここから変えていない（向き = Y の回りに species.py の yaw 度回して +Z を前へ・x を dx ずらす。大きさ = S 倍）。
- 骨・重み・動き・戦闘データ・素材・依頼・装備・生態の案は、すべて Claude（値は仮）。

## 作り方

| コマンド | すること |
| --- | --- |
| `npm run <種>:build`（4 種まとめて `npm run beast4:build`） | モデル `public/assets/models/monsters/<種>_game.glb`（リポジトリに入れない。11〜12MB）を確かめ、無ければ作る（1 種 1〜2 分）。dev・build・test・assets:validate の前に走る |
| `npm run <種>:bake` | モデルの動きから、戦闘データ（`public/data/*<種>*.json` のうち monsters・actions・tracks・curves・follow・items・loot・quests）と、登録簿の案（`data/bestiary_<種>.json`）・掲示の案（`data/<種>_board.json`）を作り直す |
| `npm run <種>:equipment` | 系列の装備 `public/data/equipment_<種>.json`（武器 22・防具 10・レシピ 32。中級を作り、上級は強化。初級の段は、まだ無い）を作り直す |
| `python3 tools/beast4/field_setup.py --species <種>` | 狩場へ、巡り方と大型の出口を書く（何度走らせても同じ） |
| `python3 tools/beast4/concept_art.py` | 図鑑の絵（`art-source/monster/concepts/<種>_model_v1.png`）を、ゲームの描画で撮った斜め前の絵（tools/hi3d-shots.mjs）から作る |

Python の環境は、ほかの種と同じ（numpy・scipy・Pillow。`tools/frostald/requirements.txt`）。Blender は要らない。
`build_beast.py`・`species.py`・元のモデルのどれかを変えると、4 種とも作り直しになる（確かめの鍵に入っている）。

## ファイル

- `species.py` 種ごとの表（向き・大きさ・骨の位置・脚の足の位置・太さ・口・袋・属性・狩場・体力）
- `build_beast.py` 骨（`Species`）・重み（`weights`）・技の表（`ATTACKS`。技の種類 kind ごとに動きを共有）・動き（`params`・`pose`）・GLB の書き出し
- `bake_beast.py` 部位（`PARTS`）・攻撃の形（`attack_shape`）・地面の判定（`HAZARDS`）・技の移動・AI の表・素材・依頼・生態の案
- `gen_equipment.py` 系列の装備、`field_setup.py` 狩場、`ensure.mjs` `ensure_assets.py` 確かめて、無ければ作る、`concept_art.py` 図鑑の絵
- `data/` 後隙の反撃の区間で測った値・登録簿の案・掲示の案（bake の出力）

## 体と動きの決まり

- 座標は Y 上・+Z 前・m。+X が体の左。骨は root・body・pelvis・chest・neck_1・neck_2・head（snout = 鼻先の印）・jaw（lip）・尾（種で 2〜7 本と先の印 tail_tip）・前脚 5×2・後脚 5×2。轟嚢熊だけ、のどの袋 sac_l・sac_r（大きさを動かす）。
- 届いた姿は、左右の足を前後にずらして立っている。脚の骨は、左の並びを書いて右へ裏返し、届いた足の位置（feet）へ下の骨ほど寄せる。肘・膝の曲がる向きは、届いた姿のまま保つ。
- 重みは、骨の線からの近さ（胴・首・尾は下へ狭く。左右は体の真ん中の線で分ける）で混ぜ、皮の上で 4 回ならす。
- 毒尾蜥の針（`sting`）: 尾の付け根を前へ倒し、先の巻きを少しほどいて、針を背の上から体の真ん中へ振り下ろす（`STING`。届いた尾で針が最も前へ出る組を探した値）。尾を切ると（部位 tail の sever）、針の技は噛みつきに替わる（AI の ifSevered）。描画は tail_4 から先を消す。
- 攻撃の後は、頭を下げて低くかがんで止まる（`REC`）。後隙の反撃の区間は、ここから bake が測る（4 種の全部の技にある）。

## まだのこと

- 専用の声・効果音は無い（ほかの種の合成音を使う）。部位を壊した見た目は、轟嚢がしぼむのと、切った尾が消えるのだけ。壊した部位で技が弱まる仕組みは、毒尾蜥の尾の切断だけ。
- 原画が無い（図鑑の絵は、モデルをゲームの描画で撮ったもの）。装備の専用の形は無い。
- 値（体力・威力・間合い）は机上の値。人の手での狩り・iPhone での重さは確かめていない。
