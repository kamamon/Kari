# Spinegale / 疾棘竜

`npm run spinegale:build` で、採用原画から生成したゲーム用 GLB を再現する。predev / pretest / prebuild で存在・構造を検証し、無ければ再生成する。Python 3.11 以上と requirements.txt の依存関係を使用。必要時は tools/out 内の venv にインストールする。外部生成サービスは使用しない。

ゲーム用モデル: 171,772 triangles, 77 joints, 53 clips, 8 materials, 1024 textures. 元のゲーム用 GLB SHA-256: `1af14a068028067aadef271b5ae9c42876a1804a6883061d985320b8c7f60b42`。生成環境により圧縮差が出る場合は形状・関節数・クリップ名と長さを検査する。

全11系統の装備定義・69アイコンを収録。現在の7系統のみ利用可能とし、残り4系統は当該武器のモーションセットとともに有効になる。既存モンスター・装備・セーブIDを改変しない。図鑑 No.87、登場順はガルドロス討伐後。

## Hi3D の体（v0.101.0。docs/spec.md の 41 章、D-211）

`npm run spinegale:build` の後半（`hi3d_ensure.mjs`）が、`art-source/monster/spinegale/hi3d/spinegale_hi3d_source.glb`（利用者が Hi3D で作った `Hi3D-2.glb` を減らした静止モデル）を、
上のゲーム用モデル（`spinegale_v3_game.glb`）の骨 77 本と 53 の動きへ付けて、ゲームが読む `public/assets/models/monsters/spinegale_hi3d.glb` を作る（リポジトリに入れない。
元のモデル・これまでの体・`hi3d_build.py` のどれかが変わった時だけ作り直す。`node tools/spinegale/hi3d_ensure.mjs --force` で必ず作り直す）。描画（`src/render/spinegaleRig.ts`）は、こちらを先に読み、読めなければ、これまでの体。`?spinegale=classic` で、これまでの体。

| ファイル | 役目 |
|---|---|
| `hi3d_build.py` | 重み・骨の基準の姿勢への合わせ・口と尾の切り分け・書き出し（`--debug` で、確認用の `tools/out/spinegale_hi3d/fit.glb`・`model_m.glb`・`stage.npz`） |
| `hi3d_ensure.mjs` | 出力が無い・古い時に、道具を走らせる |
| `hi3d_source/` | 元の Hi3D の出力（200 万三角形・絵 8K。リポジトリに無い）を減らした、一度だけの道具（Blender の Decimate と、絵の詰め直し。ビルドでは走らない） |

道具がしていること: モデルの関節の表（`SPINE` = 背の線・`TRUNK_Z`・`HEAD_Z`・`HINGE`・`LEGS`・`ARMS`・`DEWLAP`・`FAN_TIPS`。モデルの座標）から、
体の中（3cm のボクセル）を通る近さで重みを決め（尾は背の線へ下ろした所で決め、尾扇は最後の節だけ。腕の翼の膜は、腕と胴の骨だけ）、骨ごとの動きで骨の基準の姿勢へ合わせる
（腕は折りたたまずに胸と一緒に運ぶ。尾は 1.62 倍に伸ばす。尾扇は伸ばさずに回して 2 枚を上下に立てる）。口は 30° 閉じる。尾を切る節（`tail_05`）の前後で重みを分ける。

モデルを差し替える時は、`SRC`・`SRC_SHA` と、関節の表を合わせ直す（`--debug` の `fit.glb` を Blender などで見る）。`tests/spinegale-hi3d.test.ts` の大きさ・三角形の数も合わせる。
