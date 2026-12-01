# Hi3D入力画像 — ★5採用5体

使用するのは次の**単体画像5枚**です。白背景、文字なし、人物なし、地形・攻撃効果なしの全身像です。原画の質感と器官を保ち、口を閉じた接地姿勢へ整理しました。ザルメドは吸盤を示すため2腕だけを持ち上げています。オルメクの鋏の左右非対称は形態の特徴なので維持します。

| 種 | 使用するPNG | 形状確認 |
|---|---|---|
| ガザルド | [gazaldo/gazaldo_hi3d_main_v1.png](gazaldo/gazaldo_hi3d_main_v1.png) | 四脚、低い頭、長く折れる脚。肩から頭への輪郭は採用原画を維持 |
| オルメク | [olmek/olmek_hi3d_main_v2.png](olmek/olmek_hi3d_main_v2.png) | 六歩脚と大小二鉗。個体左が大鉗 |
| ベルサルム | [belsalm/belsalm_hi3d_main_v2.png](belsalm/belsalm_hi3d_main_v2.png) | 六肉質脚と二枚の縦殻。小さな頭 |
| ザルメド | [zalmed/zalmed_hi3d_main_v2.png](zalmed/zalmed_hi3d_main_v2.png) | 四支持腕と二挙上腕。計六腕。短い漏斗、連続した吸盤付きの腕端 |
| ザルバノク | [zalbanok/zalbanok_hi3d_main_v1.png](zalbanok/zalbanok_hi3d_main_v1.png) | 四柱脚、二本の下向き牙、短い鼻、厚い肩と短い鬣 |

## 渡し方と寸法

1体につき上のPNGを1枚ずつ入力に使います。比較シートやこのREADMEの一覧を入力しません。入力画像の各ピクセルは、現実のメートルへ直接対応するものではありません。生成されたモデルの寸法は `../monsters/<種>/settings.json` の全長・肩高・幅へ合わせ、前後左右の器官数と大きさを確認します。

ザルバノクの全長38m・肩高14mを、他4体と同じ画面内の大きさで描いたことを理由に縮めないでください。同じキャンバスへの収まりは入力画像の都合です。

## 旧版

- `olmek_hi3d_main_v1.png`：歩脚が8本に増えていたため不採用。v2を使います。
- `belsalm_hi3d_main_v1.png`：余分な小脚があり7脚に見えるため不採用。v2を使います。
- `zalmed_hi3d_main_v1.png`：支持脚6本＋挙上腕2本になっていたため不採用。v2を使います。

旧版は変更履歴として保存しました。`prompt_v1.txt` は元生成指示、3種の `prompt_v2.txt` は器官数を直す編集指示です。生成指示と画像が一致しなかった箇所も隠さず残しています。ガザルドのv1指示内の「short neck」は原画比率の記述と合わず、設定本文と原画を優先します。

## 制作物の範囲

この納品は**Hi3D用の画像**です。Hi3Dへのアップロード、画像からの3D生成、GLBの取得、リグ付け、ゲーム登録は行っていません。モデル化後の死角・接合部・接地・可動域は、設定書に従って確認してください。

## プレビュー

### 折肢獣 ガザルド

![折肢獣 ガザルド](gazaldo/gazaldo_hi3d_main_v1.png)

### 偏鉗蟲 オルメク

![偏鉗蟲 オルメク](olmek/olmek_hi3d_main_v2.png)

### 双殻獣 ベルサルム

![双殻獣 ベルサルム](belsalm/belsalm_hi3d_main_v2.png)

### 錨腕獣 ザルメド

![錨腕獣 ザルメド](zalmed/zalmed_hi3d_main_v2.png)

### 裂地獣 ザルバノク

![裂地獣 ザルバノク](zalbanok/zalbanok_hi3d_main_v1.png)
