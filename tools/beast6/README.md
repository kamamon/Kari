# ★6 の大型 = 雷套竜ラメルザード（monster.lamelzard）・轟管獣オルガノス（monster.organos）のモデルと戦闘データ

v0.124.0（2026-12-02）。利用者の指示「★６のモンスター実装」と、Hi3D で作ったモデル 2 体（「リアルな幻想恐竜」「リアルな神話生物」）。
これまでの選び方（技・生態・属性・狩場は Claude が仮に決めて一通り作る。D-218・D-219・D-221・D-222）に沿って、
**初級の ★6** で初めて出る種として作った。決まりは docs/spec.md の 56 章、決めたことは docs/decisions.md の D-233。

2 種は、同じ作り（四足・首・尾 5 節と尾の先・脚 5×4）なので、道具を 1 つにまとめ、種の違いは `species/<種>.py` の表に書いた。
作りは tools/narvarg/（氷鬚獣ナルヴァーグ）と同じ。

## 出どころ

- 体の形と絵: 利用者の Hi3D のモデル（約 200 万三角形・絵 4096 の PNG 2 枚・骨なし。**同じ体が 4 つ並んだ三面図の立体**。元はリポジトリに入れていない。SHA-256 は種の表の `sourceSha`）。
- `../../art-source/monster/<種>/hi3d/<種>_hi3d.glb`: `prepare.py` が、下の段の左の横向きの体を切り出し、頭を +X・地面 y = 0・脚の間を z = 0 へ動かし、
  gltfpack 0.25 で約 20 万三角形へ減らし、絵を 4096・2048 の JPEG へ直したもの。形と絵は、ここから変えていない（build.py が前を +Z へ回し、`S` 倍する）。
- 骨・重み・動き・戦闘データ・素材・依頼・装備・生態の案は、すべて Claude（値は仮）。

## 作り方

| コマンド | すること |
| --- | --- |
| `npm run lamelzard:build`・`organos:build` | モデル `public/assets/models/monsters/<種>_game.glb`（リポジトリに入れない。約 12MB・31 の動き）を確かめ、無ければ作る（20 秒ほど）。dev・build・test・assets:validate の前に走る |
| `npm run lamelzard:bake`・`organos:bake` | モデルの動きから、戦闘データ（`public/data/*<種>*.json` のうち monsters・actions・tracks・curves・follow・items・loot・quests）と、登録簿の案（`data/bestiary_<種>.json`）を作り直す |
| `npm run lamelzard:equipment`・`organos:equipment` | 系列の装備 `public/data/equipment_<種>.json`（武器 33・防具 15・レシピ 48。初級・中級・上級）を作り直す |
| `python3 tools/beast6/field_setup.py <種>` | 狩場（玻璃裂原 `glassplain`・響礫回廊 `echohall`）へ、巡り方と大型の出口を書く（何度走らせても同じ） |
| `python3 tools/beast6/prepare.py <利用者の GLB> <種> <出力>` | 一度だけの道具: 元のモデルを art-source へ作る（npx で gltfpack 0.25 を使う） |

Python の環境は、ほかの種と同じ（numpy・scipy・Pillow。`tools/frostald/requirements.txt`）。Blender は要らない。

## ファイル

- `species/lamelzard.py`・`species/organos.py` 種の表: `SP`（骨の位置 = 輪切りで測った値・太さ・口の線・脚の線の届く所・属性・体力・狩場）、
  `ATT`（技の名前 → 動きの形・長さ・判定の区間）、`MOVES`・`TRAVEL`（技の移動と足の運び）、`combat()`（部位・威力・地面の判定・AI の表・壊すと出さない技）、`TEXT`（素材・依頼・装備の名前・生態）
- `build.py` 骨（胴・首 N・頭・あご・尾 5・尾の先・脚 5×4）・重み・動き（`params` = 構えの値、`pose` = 骨の回転と脚の IK）・GLB の書き出し。
  動きの形は narvarg と同じもの（bite・sweep・shoulder・charge・spit・backspit・tail_slam・press）に、`burst`（身を低くして震え、首を振り上げて体のまわりへ放つ）と
  `head_slam`（首を引き上げ、頭の飾りごと前へ振り下ろす）を足した
- `bake.py` 戦闘データ・素材・依頼・登録簿の案。`gen_equipment.py` 系列の装備。`field_setup.py` 狩場。`ensure.mjs`・`ensure_assets.py` 確かめて、無ければ作る
- `data/<種>_opening_report.json` 後隙の反撃の区間で測った値（bake の出力）、`data/bestiary_<種>.json` 登録簿の案（`npm run bestiary:import` へ渡した物）

## 体と動きの決まり

- 座標は Y 上・+Z 前・m。+X が体の左。雷套竜は `S` = 11（全長 9.2m・全高 6.5m（尾扇の先）・全幅 8.4m（横へ曲げた尾））、轟管獣は `S` = 10（全長 8.0m・全高 6.2m（頭の管の先）・全幅 8.6m（横へ伸ばした尾））。
- 届いた姿を、そのまま基準の姿にする（雷套竜は尾を右へ曲げてから立てる。轟管獣は頭を少し左へ向け、尾を右の横へ伸ばし、脚を前後にずらした歩きの途中）。
  左右の脚がずれている所は、右の脚の表（`fore_r`・`hind_r`）に別に書いた。
- 重みは narvarg と同じ（骨の線からの近さ ÷ 太さで混ぜ、皮の上で 4 回ならす）。足したこと: 頭の飾り（轟管獣の管 = `crest`）は頭へ付ける。
  脚の線は、背の高さ `legTop` より上・前の限り `legFrontZ` より前（首の前に垂れる鱗の外套・喉袋）・体の中心から `legInner` より内へは届かない。
- 体の上下・前後の動き（`dy`・`dz`）と歩幅は、体の大きさに合わせて `gaitScale` 倍。歩幅を変えたら、描画 src/render/beast6Rig.ts の `stride` も同じ値にする（GLB の extras.stride）。
- 攻撃の後は、首を下げて頭を地面の近くで止める（`REC`。雷套竜は首が長いので深く下ろす）。後隙の反撃の区間は bake が測る（雷套竜は、多くの技で、低く垂れる鱗の外套）。
- 骨・動きの名前と長さを変えたら bake し、`ensure_assets.py` の数と tests/beast6.test.ts を合わせる。

## 技（それぞれ 11）

- 雷套竜: 長い首の噛みつき・尾扇の薙ぎ払い（その場で一回り）・左右の体当たり・突進・雷の吐き出し（地面に雷の線）・三連・跳び退きながら・
  尾扇の叩きつけ（周りに雷）・**外套の放電**（身を低くして鱗を震わせ、体のまわりへ雷）・のしかかり。外套を壊すと放電を、尾扇を壊すと叩きつけを出さない。
- 轟管獣: 噛みつき・尾と体の回し打ち・左右の体当たり・突進・**管の轟き**（音の衝撃が一列に走る。気絶）・三連・跳び退きながら・
  **共鳴の大轟き**（体のまわり一面。気絶）・**頭の管の叩きつけ**（前の地面が割れる）・のしかかり。頭の管を壊すと大轟きを、喉袋を壊すと三連を出さない。
- 壊すと出さない技は src/game/monster.ts の `BREAK_LOCKS`（種の表の `locks` と同じ。検査で照合する）。

## まだのこと

- 専用の声・効果音は無い（ほかの種の合成音: 雷 = `zap`、轟き = `bell_boom`）。壊れた外套・管・喉袋の見た目は変わらない（雷套竜の尾扇だけ、縮む）。尾の切断は無い。
- 原画が無い。装備の専用の形は無い。値（体力・威力・間合い）は机上の値。人の手での狩り・iPhone での重さは確かめていない。
