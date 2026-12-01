# ★5 採用5体の設定資料

このフォルダには採用5体の制作設定を置きます。`settings.json` の schema は `kari.monster-design.v1` です。**現行ゲームのmonster JSONやbestiary JSONを置換する形式ではありません。** 図鑑・クエストの導入用データとHi3D画像は納品全体の別ファイルを参照します。

| 候補 | 種名 | 予約ID | 設定 |
|---|---|---|---|
| 01 | 折肢獣 ガザルド | `monster.gazaldo` | [gazaldo/design.md](gazaldo/design.md) / [settings.json](gazaldo/settings.json) |
| 03 | 偏鉗蟲 オルメク | `monster.olmek` | [olmek/design.md](olmek/design.md) / [settings.json](olmek/settings.json) |
| 09 | 双殻獣 ベルサルム | `monster.belsalm` | [belsalm/design.md](belsalm/design.md) / [settings.json](belsalm/settings.json) |
| 10 | 錨腕獣 ザルメド | `monster.zalmed` | [zalmed/design.md](zalmed/design.md) / [settings.json](zalmed/settings.json) |
| 29 | 裂地獣 ザルバノク | `monster.zalbanok` | [zalbanok/design.md](zalbanok/design.md) / [settings.json](zalbanok/settings.json) |

全5種とも★5。ムルガントの★4→★5昇格担当を維持し、ザルバノクをその代替や★6昇格ボスとして扱いません。

採用済みなのは種・名称・基本造形です。寸法の補助値・生態・技・素材・狩場は制作提案。ザルバノクの全長38mと肩高14mは採用した超大型案のまま保ちます。

この設計のJSON構文と5種・各6部位・各7技・各6素材の整合をローカルで確認します。ランタイム・図鑑スキーマへの適合をここで主張しません。
