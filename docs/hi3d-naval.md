# 海戦の物を Hi3D で作る（docs/hi3d-naval.md。v0.115.0）

海戦（v0.114.0。docs/spec.md の 49 章）の船・海のモンスター・小物は、いまは手続きで作った仮の形。
利用者が Hi3D（画像から 3D を作る道具）で作り直すための画像と、作る時の決まりをまとめる（利用者の指示 2026-12-01 22:08）。

## 届いた物（v0.121.0。2026-12-02）

- 船・バリスタ（弩）・大砲・槍（銛）・爆雷・岩の 6 つが届き、ゲームに入れた（docs/spec.md の 49.9。`npm run naval:models`）。どれも三面図の 4 つの向きが並んだ立体で、1 つを切り出して使っている。
- 弩は奥行きが薄い（幅の 2 割）ので、伸ばして使っている。
- 渦鰭竜アルドイドも届いた（v0.122.0。docs/spec.md の 49.10）。正面の向きの体を切り出し、節の道に沿って曲げて使う。これで依頼 13 の物は全部そろった。

## 画像の作り方

```
npm run build
CHROME=<chrome> node tools/naval/hi3d-shots.mjs      # tools/out/hi3d/naval/<物>/*.png（2048×2048）
python3 tools/naval/hi3d-pack.py                      # tools/out/hi3d_naval.zip と一覧の絵 hi3d_naval_sheet.png
```
（`npm run naval:hi3d` で両方。どれもリポジトリに入れない）

- いまのゲームの形を、平行投影・白い背景・影なし・どの向きも同じ縮尺と中心で撮る（tools/hi3d-shots.mjs と同じ決まり）。
- 向きは 6 つ: 正面 `front`・背面 `back`・左 `left`・右 `right`・上 `top`・斜め前 `three_quarter`（左前・少し上）。
  **Hi3D の「Multi-view to 3D」には、正面・背面・左・右の 4 枚を入れる**（上と斜め前は、形の確認と、1 枚から作る時の入力用）。
- 左 = その物の左の面（頭・舳先が画面の左を向く）。右 = 右の面。
- 海は形ではない（波・泡・渦は、海面のシェーダーで描く。src/render/navalView.ts）。Hi3D で作る物は無い。

## 作る物（大きさは、いまのゲームの値。m）

| 物 | フォルダ | 幅 × 高さ × 長さ | 三角形の目安 | 気をつけること |
| --- | --- | --- | --- | --- |
| 船（漁師の帆船） | `ship` | 10.0 × 18.6 × 21.7（帆柱と突き棒を含む。船体は 6 × 17） | 8〜15 万 | 前 = 舳先（+Z）。帆は張った形。綱は細すぎて Hi3D では出ないので、無くてよい（ゲームで線を描く）。舷側の大砲・舳先の弩・艫の樽・小屋は、別に作る物と重なってよい |
| 渦鰭竜アルドイド（全身） | `aldoid` | 14.3 × 9.3 × 40.6（胸鰭を広げた幅） | 15〜20 万 | まっすぐ伸ばした姿（口は閉じ気味）。**体は節に沿って曲げて動かす**ので、まっすぐのまま作る。正面・背面は細いので、形は左・右・上と頭の寄りで読む |
| アルドイドの頭（寄り） | `aldoid_head` | 3.5 × 4.7 × 9.1 | — | 頭の細部の資料（全身と一緒に入れる、または頭だけ別に作る時に使う）。角 2 本・目・上下の歯・えらの襞 |
| 岩の小島 | `islet` | 22 × 20 × 23 | 2〜4 万 | 海から出ている岩。上に草。4 つの小島で、大きさを変えて使い回す |
| 舷側の大砲 | `cannon` | 2.3 × 0.9 × 1.1 | 3,000〜8,000 | 正面 = 砲口。台車と砲身。左右の舷に 3 門ずつ並べる |
| 船首の槍と弩 | `ballista` | 3.7 × 1.5 × 4.4 | 5,000〜1 万 | 正面 = 槍の向き。弓の腕と台と槍。撃つと槍だけ飛ぶので、**槍は別の物として分けられると良い** |
| 爆雷の樽 | `charge` | 0.8 × 0.85 × 0.8 | 1,000〜3,000 | 鉄の帯の付いた木の樽。艫に 10 個並べる |

## 届いた GLB の置き場所（モンスターと同じ決まり）

- `hi3d-inbox/<ID>.glb` に置く（届いた物は資料。ゲームが読むのは、面数・大きさ・向きを合わせた後の物）。
- ID は `naval_ship`・`naval_aldoid`・`naval_islet`・`naval_cannon`・`naval_ballista`・`naval_spear`・`naval_charge` を使う。
- 入れ替えても、当たりは simulation の値のまま（船は芯の線分と太さ、アルドイドは 15 の節の円）。見た目の大きさだけを、上の表に合わせる。
- アルドイドは、届いた形に 15 の節に沿った骨を付け、いまの「節をたどる体」の動きをそのまま使う予定（手続きの皮の代わり）。

## もっと良い元の絵がほしい時（画像を作る AI へのプロンプトの案）

いまの形は手続きの仮の形なので、Hi3D に入れると、その粗さがそのまま出る。画像を作る AI（ChatGPT など）で、同じ向き・白い背景の絵を描かせてから Hi3D に入れると、細かい形になる。
どれも「白い無地の背景・影なし・平行投影の正面図（または左側面図）・1 体だけ・切れない」を付ける。

- **船**: A small wooden fishing sailing ship from a fantasy hunting village, single mast with one large square cream canvas sail with a red wave emblem, dark tarred wooden hull with plank texture, a red waterline stripe, a small cabin at the stern, three black iron cannons on each side, a mounted harpoon ballista at the bow, a rack of wooden barrels at the stern, realistic materials, orthographic side view, plain white background, no shadow, full object in frame.
- **アルドイド（全身）**: A gigantic sea serpent dragon about 34 meters long, long armored eel-like body, dark teal back with overlapping scales fading to a pale cream belly, glowing cyan spots along its flanks, a row of tall translucent teal dorsal fins with dark spines, a pair of large paddle-like pectoral fins, a whale-like horizontal tail fluke with jagged edges, a crocodile-like armored head with two backward-curving bone horns, yellow eyes and rows of sharp teeth, body straight and fully extended, mouth slightly closed, orthographic side view, plain white background, no shadow, entire body in frame.
- **アルドイドの頭**: Close-up of the head of the same sea serpent dragon: long armored crocodile-like skull, two backward-curving pale bone horns, a short bony crest, yellow eyes, interlocking sharp teeth, fan-shaped gill frills behind the jaw, dark teal scales with a pale lower jaw, orthographic side view, plain white background, no shadow.
- **岩の小島**: A small rocky islet rising from the sea, weathered grey-brown sea stack with cracks and ledges, patches of green grass and moss on top, no water, isolated object, three-quarter view, plain white background, no shadow.
- **大砲**: A small black cast-iron naval cannon on a simple wooden carriage with small wheels, 17th-century style, orthographic side view, plain white background, no shadow.
- **船首の弩と槍**: A ship-mounted heavy ballista for harpooning sea monsters, wooden frame on a pivot stand, iron bow arms, a long iron harpoon with a brass barbed tip loaded on the rail, orthographic side view, plain white background, no shadow.
- **爆雷の樽**: A wooden depth-charge barrel with two black iron bands and a small fuse cap on top, orthographic front view, plain white background, no shadow.
