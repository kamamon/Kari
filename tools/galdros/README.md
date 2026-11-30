# tools/galdros — ガルドロスの Hi3D モデルを、骨へ付ける

`npm run galdros:build`（`ensure.mjs`）が、`art-source/monster/galdros/hi3d/galdros_hi3d_review.glb`（利用者が Hi3D で作り、ChatGPT が減らした静止モデル）から、
ゲームが読む `public/assets/models/monsters/galdros_hi3d.glb` を作る（リポジトリに入れない。dev・build・test・assets:validate の前に走る。
元のモデル・`rig_rest.json`・`hi3d_build.py` のどれかが変わった時だけ作り直す。`--force` で必ず作り直す）。Python は numpy・scipy・Pillow（ほかの種と同じ環境）。

| ファイル | 役目 |
|---|---|
| `hi3d_build.py` | 重み・骨の基準の姿勢への合わせ・口と尾の切り分け・壊した形・書き出し（`--debug` で、確認用の `tools/out/galdros_hi3d/fit.glb` と `stage.npz`） |
| `rig_rest.json` | 骨 79 本の基準の姿勢の控え。`tests/galdros-hi3d.test.ts` が、描画の骨（`src/render/galdrosRig.ts`）と同じことを確かめる。骨の位置を変えたら、`GALDROS_HI3D_WRITE=1 npx vitest run tests/galdros-hi3d.test.ts` で書き直す |
| `ensure.mjs` | 出力が無い・古い時に、道具を走らせる |

## 道具がしていること（docs/spec.md の 39 章）

1. **モデルの関節**（`LEGS`・`TRUNK_Z`・`HEAD`・尾の中心線）を、モデルの座標で持つ。モデルは、歩いている途中の姿（脚が前後にずれ、尾が左へ曲がり、頭が低い）。
2. **重み**: 体の中（3cm のボクセル）を通る道のりを、骨の太さで割って比べる（腹の皮が、近くの脚の骨に付かない）。
   前脚の付け根は、胴 → 肩甲 → 上腕の 2 段（`split_shoulder`）。脇と腹の一部は、胸郭（呼吸）。
3. **骨の基準の姿勢へ合わせる**（`fit_transforms`）。**大きさ**（`SIZE`。v0.97.0。D-206）: 届いたモデルは、全長を 5.8m にそろえた分、胴と頭が小さいので、骨ごとの動きに、部位ごとの倍率と持ち上げを足して、設定図 v1 の大きさにする（胴 横 1.5 倍・0.25m 上げる、首、頭 1.2 倍、脚の太さ 1.3 倍、尾の付け根 1.3 倍）。大きさは、設定図に横と正面から重ねて確かめる（docs/spec.md の 39.5）。
   **ゲームの中の大きさは、この道具の外**（v0.98.0。D-207）: GLB は、この大きさ（倍率 1。骨と同じ）のまま作り、ゲームが `public/data/monsters/galdros.json` の `scale`（1.4655）だけ大きくして置く（`src/render/monsterRig.ts` の `mountMonsterRig`）。全体を大きくしたい時は、この道具ではなく `scale` を変える（当たり・技も付いて来る）。
   合わせ方: 骨ごとの剛体の動きを、重みで混ぜる。胴は前後へ少し伸ばし、頭は上げ、尾は伸ばして下げ、脚は立った姿へ戻す。
   足は、骨の足の位置へ（横は、骨より少し内側 = `FOOT_X`）。
4. **口**: くちびるの線（`LIP_Y`・`LIP_SLOPE`・`MOUTH_END`・`MOUTH_FRONT`）で上下に切り、下の側を、あごの骨へ。口の中のふた（頂点の色）。
5. **尾**: 切る節（`tail_05`）の面で切り、先の側は、その節から先の骨だけにする（描画が、その節を縮めると、先が切り口の 1 点へ消える）。切り口のふたと、切り落とした先（`tail_drop`）。
6. **前脚の、隠れた上腕（そで）**: 前腕の皮の写しを、骨の付け根（肩）からひじまでに置く。眼の骨（`eye_l`・`eye_r`）を借りる（描画の `driveSleeves` が、太さを決める）。
7. **壊した形**（モーフ `head_broken`・`back_broken`）と、岩の印（`_ROCK`）、部位の番号（`_PART`）。
8. **光る所の絵**（`glow_image`）: 色の絵の、橙で鮮やかな所（岩の間の晶）。描画が、怒りと級で明るさを変える。

## 変える時

- モデルを差し替える（Hi3D で作り直す・面数を変える）: `SRC`・`SRC_SHA` と、モデルの関節の表を合わせ直す（`--debug` の `fit.glb` を Blender などで見る）。
  `tests/galdros-hi3d.test.ts` の元のモデルのハッシュ・三角形の範囲、素材台帳、`tools/smoke.mjs` の三角形の範囲も合わせる。
- 骨の名前・数・並び・基準の位置は、変えない（戦闘の追従の表 `public/data/follow/galdros.json` は、これまでの体から作ったもの）。
