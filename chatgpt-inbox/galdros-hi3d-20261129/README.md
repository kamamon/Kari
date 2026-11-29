# 利用者支給 Hi3D ガルドロス — v0.94.0 組み込み候補

利用者の直接依頼（2026-11-29 23:49 JST）: 「ガルロドスのモデルを作成した。ゲーム本体に実装して」。対象は既存の岩殻獣 `monster.galdros`。新種は増やさない。#58 の V3 とは別の支給モデルなので、旧 V3 の SHA を流用しない。

## 受領・確認
- 原本 `hi3d-galdros_1.glb`: 50,860,824 bytes, SHA-256 `8ac81d28a66281b1102975b77c9bde38244c48b5c314017d44069c2a680a1468`。
- glTF 2.0、1 mesh/1 primitive、1,015,832 頂点・2,000,000 三角形、8,192px JPEG 2 枚（baseColor, metallicRoughness）。スキン、骨、モーション、法線属性なし。実測で +Y 上、+Z 頭。
- 手元で VTK の UV 属性付き QEM 減面と法線計算、2K JPEG への縮小、原点補正を実行。レビュー用 `galdros_hi3d_review.glb`: 7,330,740 bytes、105,830 頂点、179,999 三角形、SHA-256 `fc7500f35ff9e8e576457496c69e6c8e2878312aaad032e7bfba97172fe3507d`。trimesh で再読込し頂点・面・UV・法線を確認。
- 全長5.8mに等方拡大し、鼻先+2.4m、尾先-3.4m、床Y=0に設定（採用設定図 galdros_turnaround_v1.md）。幅約2.32m、高さ約2.23m。既存骨格の脚の位置と原本の左右で異なる歩幅は合っていないので、自動重みは初期候補であり、接地調整が必要。
- **バイナリはこの PR に未転送**。GitHub コネクタの blob 書き込みは文字列引数で、50MB の添付または7MB の生成物を渡すローカルファイル入力が無い。ローカル ZIP を利用者が Claude に添付する。原本を改変して上書きしない。

## 返したファイル
- `export-bind.mjs`: 既存 GaldrosRig の基準形状、79骨の順序・部位・頂点重みを viewer から取り出す。既存 export-galdros-mesh.mjs と異なりアトラスを書き換えない。
- `bind_hi3d.py`: 既存メッシュの近接8頂点から、同一部位内で最大4骨の重みを補間し、レビュー用モデル用のバイナリ重みを作る。
- `galdrosHi3dPreview.ts`: 読込、ハッシュ・骨名検査、既存 Skeleton への結合と、失敗時の旧表示保持。頭・背殻破壊または尾切断では旧表示へ戻す（破壊済みの新モデルがまだ無いため）。
- `install_preview.py`: 明示 `--apply` でのみ候補を src/render と public/assets/models へ組み込む。通常のゲーム表示は変更せず、URL クエリ `hi3dGaldros=1` で試す。src/public/main はこの PR 自体では変更しない。

## Claude 側での導入・受け入れ手順
1. 利用者が添付する ZIP の `galdros_hi3d_review.glb` を取り出す。上記 SHA-256 と照合。原本が届いた時は原本を art-source の別ファイルとして保全。ZIP 内 prepare_hi3d.py は原本の再変換用。
2. Kari v0.94.0 以降の最新 main を基準にこの PR の inbox を取得。Node 22 以上で `npm ci && npm run build`。Chrome のパスを必要に応じて CHROME に設定。
3. リポジトリのルートで:
```sh
D=chatgpt-inbox/galdros-hi3d-20261129
node "$D/export-bind.mjs" "$D/bind-reference.json"
python "$D/bind_hi3d.py" /path/to/galdros_hi3d_review.glb "$D/bind-reference.json" "$D/output"
python "$D/install_preview.py" "$D/output"
python "$D/install_preview.py" "$D/output" --apply
npm run typecheck && npm run test && npm run build
```
Python の依存は numpy, scipy。生成した JSON/skin.bin は GLB と同じ配布フォルダーへ。
4. `viewer.html?subject=galdros&hi3dGaldros=1`、通常ゲームの URL にも `?hi3dGaldros=1` を付けて確認。旧 URL は現行表示のまま。表示候補が読めない場合は旧表示にフォールバック。
5. 前脚と後脚の付け根・足先、顎、背岩、尾の各部位の重みをチェックし、現行の基準骨位置へのメッシュ合わせを行う（必要なら Blender で手修正）。近接距離が大きい部分・左右の脚の混線に注意。
6. 歩行/旋回/突進/両腕叩き/尾払い/怯み/転倒/捕獲/討伐で床・攻撃判定・被弾判定との一致を確認。頭・背殻・尾の破壊済み新モデル（切断面と落ちた尾を含む）を作り、旧モデルへの切り替えを廃止。79骨・技ID・タイミング・当たり判定データを維持。見た目の変更に伴う追従修正は既存テストに追加。
7. Safari/iPhone のフレーム時間、読み込み時間、メモリを確認。必要ならLOD（60〜90k面/1K）、破壊時の状態・エフェクト・発光を実装し、すべて合格したら正式表示に変更し公開する。

## 守れなかった点・決めた点・未確認
- 本体への公開は未完。バイナリ未転送、リポジトリ規約に従い main 直接 push なし。配布 ZIP の添付が必要。
- 180k面/2K、等方スケールは ChatGPT が暫定で選択。自動重み転写は近似なので合格ではない。
- ローカルで実施済みは原本の検査、静的レビュー GLB の生成・再読込。組み込みスクリプトは現行ソースを読んで用意したが、環境のネットワーク制約でリポジトリを clone できず、実際の viewer・npm・iPhone での動作は未検証。転送後に上記を実施すること。
