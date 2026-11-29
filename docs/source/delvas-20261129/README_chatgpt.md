# 砂潜蛇 デルヴァス / Delvas V1

Kari（kamamon/Kari、確認時 v0.87.0）の★3・第6大型候補。採用案Dを13.4m（初回の案）の長胴獣としてモデル化した。生成画像の制作シートに記載されていた24–28mは採用しない。+Z前、Y上、m、60Hz。原画と完全一致する手作業スカルプではなく、実際に変形する手続き型のV1ゲームモデル。Blenderで編集可能なglTF 2.0 / GLBの原本。

## 1. 同梱物

- `models/delvas_game.glb` 184,096三角形、105,055頂点、15,830,036 bytes。ゲーム標準候補。
- `models/delvas_mobile.glb` 128,024三角形、72,782頂点、12,962,580 bytes。軽量候補。
- `models/delvas_master.glb` 409,704三角形、228,778頂点、26,950,524 bytes。編集用高密度候補。
- 全版共通：67ボーン、連続した25節の長胴・尾、顎・舌・眼・まぶた、左右の掘削前脚と4趾、スキン、42クリップ、8材質、12枚の埋め込みテクスチャ（色、法線、AO/粗さ/金属度）。
- `source/build_delvas.py` モデリング、骨格、スキン、PBR、アニメーション、GLB生成。
- `source/bake_delvas.py` 骨の動きから60Hzの攻撃軌道、6tick間隔の部位追従、後隙、AI、素材、狩猟、図鑑候補を生成。
- `source/blender_prepare.py` Blenderで高密度GLBを読み込み、編集用.blendへ保存するスクリプト（未実行）。BlenderのGUIでもファイル→インポート→glTF 2.0で直接開ける。
- `source/ensure_assets.py` Kariのビルド前処理用。生成元のSHA-256を見てモデル再生成、戦闘clip名・時間の照合を行う。
- `source/validate_delvas.py` 出力済みGLBそのものの構造・スキン・アニメーション・FKと戦闘軌道の一致検査。
- `data/` ゲーム用候補8ファイル、図鑑登録用JSON、後隙レポート。初級★3/中級★5/上級★7の3クエスト。星はquest_boardの値、rank.1は初級（上級rank.3とは別）。
- `integration/` 描画アダプター、掲示、地域経路案、潜行機能の仕様、導入スクリプト（既定はdry-run）。
- `validation.json` 実測値とモデルのSHA-256。原画画像は再生成していない。

## 2. 再現手順（ソースだけでも生成可能）

```sh
python -m pip install -r requirements.txt
python source/build_delvas.py --quality game
python source/build_delvas.py --quality mobile
python source/build_delvas.py --quality master
python source/bake_delvas.py
python source/validate_delvas.py
```

Blenderがインストールされた環境で実行する場合：

```sh
blender -b --python source/blender_prepare.py -- --input models/delvas_master.glb --output models/delvas_master.blend
```

Blenderの骨・タイムライン・NLAを用いて調整できる。高密度版をゲームにそのまま入れない。モーション編集後はGLBの変換軸・bone name・durationを再検証し、戦闘データを同じ姿勢からbakeし直すこと（現在のbakeは同梱生成器の姿勢を正本とするため、Blenderで独自に編集したclipをそのまま再bakeする機能は未実装）。

## 3. 戦闘・仕様

- 6部位（頭、左右前脚、背殻、胴、尾）16本の追従カプセル。4部位破壊、捕獲、怒り。無属性、水・氷弱点。初期HP2350。通常狩猟はボルガム初級の完了後、硝砂海岸に出現。
- 技16種：噛みつき、二連噛み、頭叩き、鋤突き、左右掘爪、左右尾薙ぎ、左右胴薙ぎ、突進、砂中突進、飛び出し、起き上がり叩き、砂払い、巻き込み噛み。砂中突進と飛び出しはデータとclipはあるが、初期AIに登録していない（詳細はburrow_contract）。
- 反撃の固定姿勢：全16技42〜66tick、6tick刻み、低い頭部。実GLBのFKと攻撃判定軌道のgrip/dirは60Hzで照合済み。長い尾・胴の固定長カプセルの実長近似誤差は最大約3.84cm（開発者要検討）。
- 地中潜行は最大2.25m下降するアニメーション。地中無敵、押し合い解除、予告の砂煙・砂山、砂地制限、途中で怯んだ際の状態復帰はゲーム実装が必要。
- 生物の外形は砂褐色の楔形頭・前脚2本、長胴と腹鱗。背殻は破壊判定あり、見た目の破壊は未制作。頭冠と爪先の破壊は縮小による仮表現。装備モデルは未制作。

## 4. Claudeへの導入手順

`AGENTS.md`に従い、ChatGPTの直接変更はchatgpt-inbox内の提出物のみ。ゲーム本体はClaudeが検査後に統合する。専用ブランチで行う。

1. 生成済みデータがなければ上記再現手順を実行。`validation.json`とハッシュ、CLIPの時間を確認。
2. `npm ci`。`npm run bestiary:import -- /path/to/Delvas_V1/data/bestiary_delvas.json --dry`。
3. `python /path/to/Delvas_V1/integration/install_candidate.py --repo /path/to/Kari` で差分の適用箇所を確認。現行v0.87.0の`src/render/view.ts`と`src/app.ts`のアンカーを使う。変更があれば停止する設計。`--apply`は作業ブランチでの明示実行のみ。Gitへのcommit/pushは行わない。
4. `npm run bestiary:import -- /path/to/Delvas_V1/data/bestiary_delvas.json` を実行。登録後のNoは自動付与。地域フィールド生成器に`route_candidate.json`を登録し、大型用出口の接続・障害物・旋回幅を検証。生成済みfield JSONを直接編集しない。
5. `npm run delvas:build`、`npm run delvas:bake`、`npm run typecheck`、`npm run assets:validate`、`npm run test`、`npm run build`。図鑑・受付の件数・smoke ROSTER・asset登録を現行規格に合わせて追加する。
6. 初級の地上行動だけで狩猟、回避、ガード、怯み、捕獲、時間切れ、エリア移動を実機検証。13.4mの長胴は静的な押し合いカプセルと動的な胴の曲げを合わせる必要がある。近接武器が胴に埋まらないか確認。
7. `burrow_contract.json`の機能を作り、実機検証後に潜行2技をAIへ追加する。攻撃窓とbake済み軌道を変更する場合は再検証。iPhoneのFPS、メモリ、負荷を測り、必要ならmobile版に切り替える。

## 5. 検証結果 / 制限

- 実行済み：Python生成3版、23アクションと16攻撃軌道、部位追従、素材参照、GLBヘッダー・buffer・index・skin weights・FK・clip duration・座標・後隙の検査。`validation.json`に結果。
- Blender本体・bpyが環境に存在せず、pipによる導入もネットワーク名前解決エラー。Blenderネイティブのスカルプ、.blend生成、Blenderによるレンダリングは未実行。高密度GLBはBlenderへ読み込み可能な標準形式だが実機インポート未検証。手続き生成のため原画品質との一致、可動時の継ぎ目・貫通、足接地のIK等は改善余地あり。
- Kari全体のcheckoutはコンテナの通信制限でできず、npm ci/typecheck/test/smoke/実機確認は未実施。GitHub connectorで既存仕様、ボルガムの生成器、データ構造、描画クラス、クエスト掲示と海岸地形を読んだ上で候補を作成した。
- ゲーム公開・mainへのマージはしていない。今回の成果物は実体のあるGLBと統合候補であり、完全実装済みではない。
