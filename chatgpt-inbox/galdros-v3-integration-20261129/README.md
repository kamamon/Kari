# ガルドロス V3 — 利用者承認済みモデルの組み込み（2026-11-29）

利用者の指示「いいかんじ！ゲーム本体に反映して」「差し替えて」。**採用済みV3の外観を変更・再生成しない**。既存ガルドロスのID・依頼・装備・セーブは変更しない。

## 提出物と転送状態
- `galdrosV3Rig.ts`：実ゲーム用の試験ローダーと79関節のリターゲット、V3クリップ再生。旧リグを判定と既存の部位破壊効果の基準として残す。
- `install_v3.py`：原本のSHA-256・バイト数、39クリップ、79関節、現行の行動時間を照合し、ソースの6箇所のアンカーを検査してから組み込む。既定は dry run。main/master/gh-pages では書かない。
- **原本のGLBは未転送**：この接続でローカルバイナリの直接アップロードができないため、利用者のチャットで提供する `Galdros_V3_game_asset.zip` をこのフォルダへ追加する必要がある。ZIP内の `galdros_v3.glb` は承認済み原本 28,866,980 bytes、SHA-256 `c31614de5957fa57ca792d5834cc77e0cfcea660bc8092013d4af1ef47ac5301`。別モデルで代用しない。ZIPはGitHubのブラウザアップロード上限25MiBを下回る。公開ブランチはまだ変更していない。

## Claude に依頼する取り込み手順
このPRのブランチを最新mainに合わせた作業ブランチで使用する。原本ZIPがこのフォルダに置かれたことを確認し、リポジトリ直下で以下を実施。
```sh
python3 chatgpt-inbox/galdros-v3-integration-20261129/install_v3.py --asset chatgpt-inbox/galdros-v3-integration-20261129/Galdros_V3_game_asset.zip
python3 chatgpt-inbox/galdros-v3-integration-20261129/install_v3.py --asset chatgpt-inbox/galdros-v3-integration-20261129/Galdros_V3_game_asset.zip --apply
npm ci
npm run typecheck
npm run test
npm run assets:validate
npm run build
npm run smoke
```
書き込み先は `public/assets/models/monsters/galdros_v3.glb`、`src/render/galdrosV3Rig.ts`、`src/render/view.ts`、`src/app.ts`。ZIPではなく展開したGLBを正式素材とし、素材台帳とテストを整備する。通常URLは既存モデルのまま。
- `?galdrosV3=1`：V3外観＋既存戦闘リグの姿勢を逆バインド行列を使って転写する。攻撃の時間・既存の判定は変更しない。ただし骨位置・皮膚表面とのズレは検査が必要。
- `?galdrosV3=clips`：実体V3モデル＋39収録クリップの状態・戦闘動作を試験再生。既存の判定と同じではない。正式狩猟用にはまだ使用しない。専用麻痺・摂食の状態接続は未整備。睡眠・気絶・転倒・部位破壊は試験用の接続。破壊した岩板を縮小し、切断の落とし物は旧リグの代理。旧リグを保持するためメモリ負荷も測定する。

## 正式差し替えの受け入れ条件（省略しない）
1. 読み込みエラー、黒いマテリアル、原点・向きのズレ、骨のねじれ、皮の破れが無いこと。V3のプレビューと比較。79骨の名称・階層・スケール検査。
2. 通常・怒り・瀕死・睡眠・捕獲・転倒・起き上がり・死亡、全27行動、尾切断・頭破壊・背殻破壊をブラウザで検査。部位破壊の専用外観と落ちた尾を作り込み、旧代理のまま完成扱いにしない。
3. 24戦闘クリップを使う場合は **GLBの実際の60Hz姿勢から攻撃の軌道と部位追従を再計算**。既存の follow/galdros.json、tracks、後隙反撃区間の整合を確認。生成器と tests/galdrosFollow.ts、tests/monster-bake.test.ts、tests/follow.test.ts の正本を揃える。反撃可能な時間・攻撃窓・判定のズレを測定し、元の数値を黙って変更しない。GLBからの再ベイクは本PR未実施。
4. 実プレイで出発・狩猟・部位破壊・討伐/捕獲・帰還を完走し、iPhone Safariで読み込み時間、FPS、メモリ、画質を確認。すべて通った後にのみV3を既定にして公開。失敗時は旧モデルのまま。モデルの軽量化は別版として利用者承認を受ける。

## 確認済み
- 承認済みGLB原本：409,717三角形、238,442頂点、79骨（78にウェイト）、39クリップ、15枚の1024px PBRマップ、退化三角形0。ファイルの構造検査済み。SHA-256・バイト数を再確認。
- 2026-11-29取得のmain(v0.84.0)の2行動ファイルの27行動・24固有クリップ：V3側の名称とdurationTicksの不一致0。
- app.ts/view.tsのパッチ対象6箇所が各1件存在することを確認。
- ローカルのネットワーク制限によりリポジトリの完全取得、npm ci、型検査、本番ビルド、ブラウザ実機、Blender、判定再ベイクは未実施。コードはこのPRでレビュー・検査すること。
- 原画は採用済みPDFの側面JPEGを直接使用。未取得の面は推定。原画を変更しない。本PRは準備段階なのでDraft、未マージ。
