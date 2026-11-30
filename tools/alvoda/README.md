# 瀑鰭獣アルヴォーダ（monster.alvoda）のモデルと戦闘データ

v0.89.0（2026-11-29）。利用者の指示「アルヴォーダも同じように作り込んで出力して」（狩れる所まで、と確かめた）で、ChatGPT の Pull Request #60 の届け物を、狩れる種としてゲームへつないだ。
決まりは docs/spec.md の 37 章、決めたことは docs/decisions.md の D-193〜D-195。ChatGPT の説明・検査の記録・組み込みの案は docs/source/alvoda-20261129/。

## 出どころ

- ChatGPT の Pull Request #60（ブランチ `chatgpt/alvoda-v1-water-20261129`。コミット 4ef6b9c）の
  `chatgpt-inbox/alvoda-v1-water-20261129/Alvoda_V1_reproducible_source.zip`（SHA-256 ba55f4ce6867…5c2f721。README の値と一致）。
- 中身は、作り直せる元（Python。数値と絵だけ。通信は無いことを、読んで確かめた）:
  `build_alvoda.py`（形・骨 106・皮・絵・動き 41・GLB の書き出し）、`bake_alvoda.py`（戦闘データ）、`validate_alvoda.py`、`blender_prepare.py`（使っていない）。
  組み込みの案（`integration/`。水場の状態・描画・本体へのパッチ 30 か所・導入の道具）は、**走らせていない**。読んで、資料にした（docs/source/alvoda-20261129/integration）。
- 届いたままの `build_alvoda.py` で作ったモデルは、ChatGPT の出力とバイトまで同じだった（SHA-256 23e27c967074…c637e536）。
  **いまのモデルは、下の 2 か所を直したので、その値と合わない**（f4edf7fb… から、さらに潜る動きを直した後の値。形・骨・絵・ほかの動きは同じ）。

## Claude が変えた所（`Kari（Claude` と書いてある所）

- `build_alvoda.py`（2 か所）:
  - **転倒・討伐・捕獲の姿**: もとは、体の軸を上げて 66° 回すだけで、胴が地面から 0.5m 浮き、下の脚が地面の 0.7m 下・上の脚が 2.8m の高さで固まり、尾の先が地面の下にあった。
    胴の脇が地面に着くまで下げ、下の脚を腹の側へ畳み、上の脚を垂らし、首と頭を地面へ落とし、尾を地面に沿わせた（`TOPPLE_DROP`・`TOPPLE_TAIL`）。
  - **潜って給水する動きの、沈む速さ**（`DIVE_DEPTH`）: 当たらなくなる 30 tick から 1.5 秒かけて沈んでいたのを、0.6 秒に。上がる時も、岸へ着く直前の 0.47 秒で浮く（「見えているのに当たらない」間を短く）。
- `bake_alvoda.py`: 出力の置き場所、潜水の `invulnerable`（Kari に無い欄）→ `burrow`（デルヴァスの砂と同じ仕組み）、依頼の解禁（デルヴァスの初級の後）、1 つの狩場で出る所。
  威力は、届いたまま（検査の狩人が、4 系統とも力尽きずに狩り切った）。
- 星は 2・4・6（届いた案は 3・5・7。`public/data/quest_board.json`）。中級・上級の体力 5100・8700 は Claude の仮の値（`src/game/rank.ts`）。
- `field_setup.py`（Claude）: 銅苔段丘のエリア 2・3・7（v0.93.0 から。表 `POOLS`。エリア 3 は ChatGPT の案の位置）と、1 つの狩場の地図へ、深い水場・巡り方・大型の出口を書く。水場の位置を変えたら、`tests/alvoda.test.ts` の「水場は…離れている」が、中心・道・着く所・採取点からの遠さを確かめる。
- `ensure.mjs`・`ensure_assets.py`（Claude。デルヴァスと同じ作り）、`gen_equipment.py`（Claude。届け物に装備は無かった）。
- 水場と潜水の仕組みは、Claude が本体の作りで書いた（`src/game/monster.ts` の `alvoda`・`src/game/world.ts` の `pools`・`src/render/poolView.ts`・`src/render/alvodaRig.ts`）。量と tick は、ChatGPT の案のまま。

## v0.91.0: 原画に合わせた形と絵（Claude。D-198。docs/spec.md の 37.8）

利用者の指示「アルヴォーダも同じように作り込んで出力して」で、皮の形・細部・絵を、原画（`art-source/monster/concepts/alvoda_concept_d.png`・`alvoda_model_sheet.png`）に合わせて作り直した。
**骨 106・動き 41 は `build_alvoda.py` のまま**（戦闘データは、骨の動きだけから作るので、変わらない）。

| ファイル | もの |
| --- | --- |
| `art_model.py` | 形: 胴と尾（丸い鱗・腹の板・背のとげ）、頭（鰐に似た口・歯・目・とげ・えら・貯水嚢）、背鰭と尾鰭（条と膜）、四肢（鱗・とげ・指・爪・水かき） |
| `art_textures.py` | 絵: 鱗の図集（2048）・鰭の膜 2 枚・細かい鱗・爪・口・目。色は、設定シートの「配色」から測った値 |
| `../sculptkit.py` | 共通の道具（デルヴァスと同じ） |
| `blender_ao.py` | Blender（Cycles）で、陰を頂点へ焼く道具。出力が `blender_ao.npz`（リポジトリに入れてある） |

- 形を変えた時: `python3 tools/alvoda/blender_ao.py` → `npm run alvoda:build` → 出た三角形の数を `ensure_assets.py`・`tests/alvoda.test.ts`・`docs/asset-manifest.json` へ。
- 材質の名前 `fin`（背鰭の膜）・`finblue`（尾鰭の膜）は変えない（`src/render/alvodaRig.ts` が、壊した鰭をくすませるのに使う）。
- 背鰭は、原画に合わせて高くした。当たりは、v0.92.0 で同じ高さへ合わせた（`bake_alvoda.py` の PARTS の fin）。壊した部位は、`src/render/alvodaRig.ts` の `BREAK_SCALE` が、骨を縮めて形を変える。ChatGPT の V1 の形は、`python build_alvoda.py --v1`。

## v0.100.0: 利用者の Hi3D のモデル（Claude。D-210。docs/spec.md の 40 章）

利用者の指示「７体目のモンスター実装」（Hi3D-7.glb を添付）で、体を、利用者が Hi3D で作ったモデルにした（既定）。

| ファイル | もの |
| --- | --- |
| `../../art-source/monster/alvoda/hi3d/alvoda_hi3d.glb` | 元（届いた 200 万三角形・絵 8K を、gltfpack 0.25 `-si 0.1 -noq` で 199,956 三角形へ減らし、絵を 4096・2048 の JPEG へ） |
| `hi3d_rig.py` | 骨 106 の基準の位置（モデルの体つきから読んだ表）。名前・親子・動きは `build_alvoda.py` のまま |
| `hi3d_body.py` | 重み（胴と脚は皮の上の道のりで分ける・背鰭と尾鰭の条・壊す部位の骨・口を上下に分けて中を帯でつなぐ）と材質 |

- 戦闘データは、新しい骨から `npm run alvoda:bake` で作り直す（`bake_alvoda.py` の `HI3D_PARTS`・`HI3D_COLLISION`・`STOP_DIST`）。
- `ALVODA_BODY=art` で、v0.98.0 までの体（下の v0.91.0 の形）と骨・当たり。
- モデルを差し替える時: `hi3d_rig.py` の表と、`hi3d_body.py` の `LIP`・`GIRTH` を合わせ直し、`node tools/alvoda/ensure.mjs --bake` → 出た三角形の数を `ensure_assets.py`・`tests/alvoda.test.ts`・`docs/asset-manifest.json` へ。

## 作り方

| コマンド | すること |
| --- | --- |
| `npm run alvoda:build` | モデル `public/assets/models/monsters/alvoda_game.glb`（リポジトリに入れない。v0.100.0 から 13.8MB・200,282 三角形。v0.91.0〜v0.98.0 は 28.4MB・191,098）を確かめ、無ければ作る（約 10 秒）。dev・build・test・assets:validate の前に走る |
| `npm run alvoda:bake` | モデルの動きから、戦闘データ（`public/data/*alvoda*.json` のうち monsters・actions・tracks・curves・follow・items・loot・quests）を作り直す |
| `npm run alvoda:equipment` | 系列の装備 `public/data/equipment_alvoda.json` を作り直す |
| `python3 tools/alvoda/field_setup.py` | 銅苔段丘の水場・巡り方・大型の出口を書き直す（何度走らせても同じ） |

## まだのこと

- 見た目は、v0.91.0 で、原画に合わせて作り直した（上）。原画と違う所: 姿勢（脚を立てて尾を巻く姿は、動きの側）・頭のとがった大きな板・ぬれたつやと膜の透け方。
- 水場は、平らな地面の上に描いた水面（掘っていない。水の底・狩人が泳ぐ仕組みは無い）。水場は、エリア 2・3・7（v0.93.0。エリア 4 には無い = そこでは給水できない）。
- 壊した鰭は、色がくすむだけ（形は変わらない）。専用の声と水の音は無い（ガルドロスの音と、里の水の音を借りている）。装備の専用の形と絵は無い。
