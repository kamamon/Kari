# ガルドロス V3 — 利用者承認済みモデルの組み込み・戦闘同期候補

2026-11-29 更新、対象 main v0.85.0。利用者の「差し替えて」「すすめて」への続き。承認済みV3の形状・質感を維持する。

## 最新の取り込み手順（旧 install_v3.py の手順に優先）

**未転送の唯一の必須素材はチャットで提供した `Galdros_V3_integration_ready.zip`（17,170,075 bytes）です。** 原本GLB＋突進のモーション差分＋8攻撃軌道の候補＋全27行動・3状態の部位追従候補＋検査結果とインストーラを収録。ZIP SHA-256: `70708113c883f537a4076f7fd50a2cb2114350056abf6e2efb409d6cd75122f8`。以前の `Galdros_V3_game_asset.zip` ではなくこの完全版をこの提出フォルダへ追加する。ChatGPTのGitHub接続はローカルのバイナリを直接転送できず、ZIPはまだ登録していない。

専用の作業ブランチで、リポジトリ直下から:
```sh
python3 chatgpt-inbox/galdros-v3-integration-20261129/install_candidate.py --asset chatgpt-inbox/galdros-v3-integration-20261129/Galdros_V3_integration_ready.zip
python3 chatgpt-inbox/galdros-v3-integration-20261129/install_candidate.py --asset chatgpt-inbox/galdros-v3-integration-20261129/Galdros_V3_integration_ready.zip --apply
npm ci
npm run typecheck
npm run test
npm run assets:validate
npm run build
npm run smoke
```
初回はdry run。ZIP・スクリプト・原本・差分・候補JSONのSHA-256、現行の行動・軌道・被攻撃形状の指紋、パッチ対象ソースを検査。不一致なら停止。再実行可。main/master/gh-pages には書き込まない。旧 `install_v3.py` は履歴保管用として残す。新しいインストーラはPython標準ライブラリだけで動く。

## 試験モード
- 通常URL: 旧モデル・旧戦闘データ（従来どおり）。
- `?galdrosV3=1`: 承認原本のV3外観に既存リグの姿勢を転写。骨位置・皮膚のズレを実機確認する。
- `?galdrosV3=clips`: 突進の尾を補正した別GLB、39クリップ、候補の攻撃軌道8本と追従表を同時に使用。既存の技ID・時間・ダメージ・当たり半径を維持するが軌道が変わるためバランスの再検証必須。旧テーブルは上書きせず、URL指定時だけ loader が差し替える。
- 眠りと捕獲は現行の静止追従表に合わせて同じ最終睡眠姿勢を表示。遷移中の判定、気絶中の専用動作、罠・起床の動きは引き続き課題。頭・背殻破壊は縮小代理、落とした尾は旧リグの代理。正式な破壊モデルは未完成。

## 数値検査（ローカルの承認GLB、現行v0.85.0の抽出データ）
| 項目 | 結果 |
|---|---|
| 27行動・24固有戦闘クリップ | クリップ名と時間は全件一致 |
| 元の攻撃軌道19窓 | 4窓で該当部位のサンプル表面が重ならないtickを検出 |
| 再計算した前脚・尾払いの8軌道 | 補正候補で19窓すべてに表面の重なりを確認（ゲーム内の命中保証ではない） |
| 既存18反撃区間 | 突進のみ2.90cm/tick → 0.18cm/tick、局所形状の基準18/18 |
| 突進の補正 | 尾8本の回転キーだけ、133〜185tick、変化5430バイト、ほかのバイトは原本と一致 |
| 補正部の全頂点接地 | 54姿勢×238442頂点、最低-0.02031m、-8cm超0姿勢 |
| 追従候補 | 全27行動＋topple190/flinch46/stun164＋静止sleep、6tick刻み |
| ローカル取込試験 | 照合・dry run・apply・再apply成功（現行抽出データとソースアンカーのfixture。実ゲームの完全checkoutではない） |

実データ照合: tracks=0a4e5d3429aa8c81、actions=7b5c7285b9b52b95、parts=e2781c70f26b0cfb（0.0001単位の幾何・時間指紋をGitHubと手元で独立計算し一致）。原本 SHA-256 `c31614de5957fa57ca792d5834cc77e0cfcea660bc8092013d4af1ef47ac5301`、候補GLB SHA-256 `6bd426137aa2b54ea62ab2bf7cf0cfe979351a986e2cef286916cd1064054b95`。完全な監査JSONと再計算コードはZIP内。

## 正式反映の受け入れ条件
1. ブラウザの実モデル読込、正面/側面/背面、UV/法線、関節変形を確認。通常URLとの差分も確認。
2. 既存27行動の攻撃判定と反撃可能性（openingLab の回避・到達テスト）、回避・ガード・ヒットストップをゲームで検証。候補の6tick間の誤差・地形接地・状態優先順位も測る。
3. 頭/背殻の破壊・尾切断の専用外観、落ちた尾の新モデル、睡眠/捕獲/起床遷移を仕上げる。ダメージや狩猟のバランスを無断で変更しない。
4. `tests/galdrosFollow.ts`、`tests/follow.test.ts`、`tests/monster-bake.test.ts` 等の正本を候補GLBに対応させ、旧リグ試験も保持し、再ベイクで消えない仕組みにする。
5. 出発→討伐/捕獲→帰還まで完走。iPhone Safari でFPS・読み込み・メモリを確認。二つのGLBを配信する試験構成は最終的に整理する。すべて通過してから通常URLをV3へ切り替え、mainへ取り込む。
6. 今回は GitHub に組込コードを提出しただけで、原本ZIPの転送、完全な npm/実機検査、本番反映は未実施。Draftのまま。合格していないものを完成として扱わない。

原画は採用済みPDFの側面を参照。未取得面は推定。Blender本体は未検証。承認原本は再生成しない。