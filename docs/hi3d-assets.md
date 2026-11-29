# Hi3D で作る素材の一覧（里・野営地・狩場の物）

`tools/hi3d-env.py` の出力（手で編集しない。直す時は、その道具の表 `CATALOG`）。v0.95.0。docs/spec.md の 38.3。

- **作り方**: 絵のある物は、その絵を Hi3D の「Image to 3D」へ（`1_front` と `4_right` がある物は「Multi-view」の Front と Right へ）。
  絵の無い物は、下のプロンプトを Hi3D の「文から絵」へ貼って、出た絵から 3D にする。
- **Hi3D の設定**: 解像度 1024（表の「解像度」が 1536 の物だけ 1536）・テクスチャあり・面数は最小（100,000）・形式 GLB。
- **届け方**: ファイル名を、表の ID にする（例 `hub_workshop.glb`）。このチャットへ添付するか、リポジトリの `hi3d-inbox/` へ置く。
- 大きさ（幅 × 奥行 × 高さ m）と三角形の数は、ゲームへ入れる時に Claude が合わせる目安（Hi3D の側では気にしなくてよい）。

## 第 1 便: いま里と野営地に建っている物と、どの狩場でも使う物

### 里の建物（14）

| ID | 名前 | 使う所 | 大きさ m | 三角形 | 解像度 | 元の絵 |
| --- | --- | --- | --- | --- | --- | --- |
| `hub_workshop` | 工房 | 里・炉の段。武器と防具を作る所 | 7.2 × 5.0 × 5.2 | 12,000 | 1536 | あり（1_front・4_right） |
| `hub_shop` | 商店 | 里・広場。道具を売り買いする所 | 7.0 × 4.2 × 4.4 | 12,000 | 1536 | あり（1_front・4_right） |
| `hub_board` | 広場の依頼板（初級） | 里・広場。初級の依頼を受ける所 | 2.6 × 0.5 × 3.0 | 2,500 | 1024 | あり（1_front・4_right） |
| `hub_chest_tent` | 装備箱の天幕 | 里・広場。装備を替える所 | 3.2 × 3.2 × 3.4 | 5,000 | 1024 | あり（1_front・4_right） |
| `hub_inn` | 狩人の宿 | 里・暮らしの段 | 9.0 × 6.5 × 7.0 | 15,000 | 1536 | — |
| `hub_house_a` | 住居 A | 里・暮らしの段 | 6.0 × 5.0 × 4.6 | 9,000 | 1536 | — |
| `hub_house_b` | 住居 B | 里・暮らしの段（A と形を変える） | 7.0 × 5.5 × 4.8 | 9,000 | 1536 | — |
| `hub_hall` | 集会所 | 里・灯見の台 | 11.0 × 7.0 × 6.5 | 15,000 | 1536 | — |
| `hub_storehouse` | 資材庫 | 里・水音の庭 | 6.0 × 4.5 × 4.5 | 8,000 | 1536 | — |
| `hub_mill` | 水車小屋（水車なし） | 里・水音の庭。水車は別の物（回すため） | 4.2 × 3.8 × 4.8 | 8,000 | 1536 | — |
| `hub_mill_wheel` | 水車 | 里・水音の庭。回る部品 | 3.2 × 0.9 × 3.2 | 3,000 | 1024 | — |
| `hub_shed` | 半屋外の作業場 | 里・炉の段 | 6.4 × 4.6 × 3.6 | 7,000 | 1536 | — |
| `hub_watch` | 見張りの灯 | 里・灯見の台 | 2.6 × 2.6 × 7.5 | 5,000 | 1536 | — |
| `hub_lift` | 荷揚げの昇降台 | 里・水音の庭と炉の段のあいだ | 3.0 × 3.0 × 8.0 | 5,000 | 1536 | — |

### 里の小物（10）

| ID | 名前 | 使う所 | 大きさ m | 三角形 | 解像度 | 元の絵 |
| --- | --- | --- | --- | --- | --- | --- |
| `route_lamp` | 道しるべの灯 | 里と狩場の道ぞい（いまは 14 本） | 0.9 × 0.3 × 3.3 | 800 | 1024 | あり（1_front） |
| `closed_route_sign` | 通行止めの柵 | 里の出口 | 2.2 × 0.5 × 1.8 | 900 | 1024 | あり（1_front） |
| `record_board` | 記録の板 | 里・広場の記録台 | 1.2 × 0.1 × 0.9 | 300 | 1024 | あり（1_front） |
| `supply_cart` | 荷車 | 里・広場 | 3.2 × 1.5 × 1.7 | 4,000 | 1024 | あり（1_front） |
| `replaceable_parts` | 替えの部品の包み | 里・工房の前 | 1.0 × 0.7 × 0.4 | 800 | 1024 | あり（1_front） |
| `crates_stack` | 材料の箱 | 里・炉の段と荷揚げ場 | 1.5 × 1.2 × 1.4 | 600 | 1024 | — |
| `logs_pile` | 丸太置き場 | 里・炉の段 | 2.2 × 1.3 × 1.0 | 700 | 1024 | — |
| `cooling_tank` | 冷却槽 | 里・工房の横 | 1.6 × 0.9 × 0.7 | 400 | 1024 | — |
| `anvil_stump` | 金床 | 里・工房の前 | 0.8 × 0.5 × 0.85 | 500 | 1024 | — |
| `firewood_rack` | 薪棚 | 里・宿の横 | 2.0 × 0.6 × 1.5 | 700 | 1024 | — |

### 野営地（5）

| ID | 名前 | 使う所 | 大きさ m | 三角形 | 解像度 | 元の絵 |
| --- | --- | --- | --- | --- | --- | --- |
| `camp_tent` | 野営地の天幕 | どの狩場の野営地にも | 4.2 × 3.2 × 2.6 | 3,000 | 1024 | あり（1_front） |
| `supply_box` | 支給箱 | 野営地。支給品を受け取る箱 | 1.3 × 0.8 × 0.8 | 600 | 1024 | — |
| `delivery_box` | 納品箱 | 野営地。採った品を納める箱 | 1.3 × 0.8 × 0.9 | 600 | 1024 | — |
| `campfire` | 焚き火 | 野営地 | 1.4 × 1.4 × 1.3 | 700 | 1024 | — |
| `camp_bedroll` | 寝床 | 野営地の天幕の中 | 2.0 × 0.9 × 0.3 | 400 | 1024 | — |

### 採取点（5）

| ID | 名前 | 使う所 | 大きさ m | 三角形 | 解像度 | 元の絵 |
| --- | --- | --- | --- | --- | --- | --- |
| `ore_bronze` | 採掘点・青銅色の晶脈 | 風礫盆地の採掘点 | 1.9 × 1.3 × 0.7 | 900 | 1024 | あり（1_front） |
| `herb_broadleaf` | 採集点・薬草 | 風礫盆地の採集点 | 0.9 × 0.9 × 0.7 | 900 | 1024 | あり（1_front） |
| `bone_pile_small` | 骨の採取点（小） | どの狩場にも | 1.2 × 1.0 × 0.5 | 800 | 1024 | — |
| `bug_log` | 虫の採取点・朽ち木 | どの狩場にも | 1.6 × 0.6 × 0.6 | 800 | 1024 | — |
| `fishing_stake` | 釣り場の目印 | 釣りのできる池のふち | 1.0 × 0.8 × 1.2 | 600 | 1024 | — |

### 岩・木・草（12）

| ID | 名前 | 使う所 | 大きさ m | 三角形 | 解像度 | 元の絵 |
| --- | --- | --- | --- | --- | --- | --- |
| `rock_r01` | 岩 R-01 | どの狩場にも置く岩（いまは、この図から形を作っている） | 1.67 × 1.23 × 0.45 | 900 | 1024 | あり（1_front・4_right） |
| `rock_r05` | 岩 R-05 | どの狩場にも置く岩（いまは、この図から形を作っている） | 2.83 × 2.27 × 1.0 | 900 | 1024 | あり（1_front・4_right） |
| `rock_r09` | 岩 R-09 | どの狩場にも置く岩（いまは、この図から形を作っている） | 3.13 × 2.16 × 1.22 | 900 | 1024 | あり（1_front・4_right） |
| `rock_r13` | 岩 R-13 | どの狩場にも置く岩（いまは、この図から形を作っている） | 6.6 × 5.51 × 2.12 | 900 | 1024 | あり（1_front・4_right） |
| `rock_r17` | 岩 R-17 | どの狩場にも置く岩（いまは、この図から形を作っている） | 7.19 × 5.06 × 0.81 | 900 | 1024 | あり（1_front・4_right） |
| `rock_r20` | 岩 R-20 | どの狩場にも置く岩（いまは、この図から形を作っている） | 6.03 × 4.87 × 2.86 | 900 | 1024 | あり（1_front・4_right） |
| `stones_cluster` | 小石のかたまり | 草地に散らす | 0.9 × 0.6 × 0.35 | 300 | 1024 | あり（1_front） |
| `dry_shrub` | 低い茂み | 草地に散らす | 1.2 × 1.0 × 0.7 | 1,200 | 1024 | あり（1_front） |
| `bronze_crystal_rock` | 青銅色の晶の岩 | 晶脈のある狩場 | 0.9 × 0.7 × 0.6 | 500 | 1024 | あり（1_front） |
| `dead_branch` | 枯れ枝 | 地面に散らす | 1.3 × 0.6 × 0.35 | 300 | 1024 | あり（1_front） |
| `broadleaf_tree` | 広葉樹 | 崖の向こうの森と、里のまわり | 6.0 × 6.0 × 9.0 | 5,000 | 1536 | — |
| `conifer_tree` | 針葉樹 | 崖の向こうの森と、里のまわり | 4.0 × 4.0 × 11.0 | 4,000 | 1536 | — |

### 狩りの道具（1）

| ID | 名前 | 使う所 | 大きさ m | 三角形 | 解像度 | 元の絵 |
| --- | --- | --- | --- | --- | --- | --- |
| `bind_trap` | 拘束罠（置いた姿） | 狩りの道具。地面に置く | 1.4 × 1.4 × 0.3 | 700 | 1024 | — |

## 第 2 便: 里の施設と暮らしの小物・道具

### 里の建物（14）

| ID | 名前 | 使う所 | 大きさ m | 三角形 | 解像度 | 元の絵 |
| --- | --- | --- | --- | --- | --- | --- |
| `hub_board_r2` | 西の依頼所（中級） | 里・広場の西 | 3.6 × 1.6 × 3.4 | 4,000 | 1024 | — |
| `hub_board_r3` | 東の調査所（上級） | 里・広場の東 | 4.2 × 3.0 × 3.6 | 6,000 | 1536 | — |
| `hub_board_r4` | 帰路の詰所（極級） | 里・広場の北 | 4.5 × 3.2 × 4.2 | 7,000 | 1536 | — |
| `hub_dining` | 山里の食事処 | 里・広場 | 6.0 × 4.5 × 4.0 | 9,000 | 1536 | — |
| `hub_bath` | 水音の湯 | 里・水音の庭 | 6.0 × 5.0 × 3.8 | 8,000 | 1536 | — |
| `hub_trade` | 山越えの交易所 | 里・水音の庭 | 5.0 × 3.6 × 3.6 | 7,000 | 1536 | — |
| `hub_mix` | 炉の調合工房 | 里・炉の段 | 4.5 × 3.5 × 3.6 | 7,000 | 1536 | — |
| `hub_research` | 灯見の研究所 | 里・灯見の台 | 5.5 × 4.5 × 4.4 | 8,000 | 1536 | — |
| `hub_expedition` | 探索隊の詰所 | 里・水音の庭 | 5.0 × 4.0 × 3.4 | 7,000 | 1536 | — |
| `hub_farm_hut` | 農場の管理小屋 | 里・暮らしの段 | 3.0 × 2.6 × 3.0 | 4,000 | 1024 | — |
| `hub_gallery` | 狩人の展示室 | 里・暮らしの段 | 4.5 × 3.5 × 3.8 | 6,000 | 1536 | — |
| `hub_mine_entrance` | 坑道の入口 | 里・炉の段 | 4.0 × 3.0 × 3.6 | 6,000 | 1536 | — |
| `hub_pond_gate` | 養魚池の入口 | 里・水音の庭 | 3.2 × 1.0 × 3.2 | 3,000 | 1024 | — |
| `hub_ranch_barn` | 畜産場の小屋 | 里・暮らしの段 | 6.0 × 4.5 × 4.6 | 8,000 | 1536 | — |

### 里の小物（25）

| ID | 名前 | 使う所 | 大きさ m | 三角形 | 解像度 | 元の絵 |
| --- | --- | --- | --- | --- | --- | --- |
| `wash_basin` | 洗い場 | 里・水音の庭 | 2.4 × 1.4 × 0.9 | 600 | 1024 | — |
| `laundry_poles` | 物干し | 里・暮らしの段 | 3.0 × 0.6 × 2.0 | 700 | 1024 | — |
| `survey_desk` | 調査の机 | 里・灯見の台 | 1.8 × 0.9 × 1.1 | 700 | 1024 | — |
| `crop_plant` | 畑の作物 | 里・段々農場（並べて畑にする） | 0.5 × 0.5 × 0.4 | 400 | 1024 | — |
| `bean_poles` | 豆の支柱 | 里・段々農場 | 1.2 × 1.2 × 1.9 | 700 | 1024 | — |
| `fence_section` | 柵（1 区画 2m） | 里と野営地。つなげて使う | 2.0 × 0.2 × 1.1 | 300 | 1024 | — |
| `barrel` | 樽 | 里の各所 | 0.7 × 0.7 × 0.95 | 400 | 1024 | — |
| `sacks_pile` | 麻袋の山 | 里の各所 | 1.2 × 0.9 × 0.7 | 500 | 1024 | — |
| `weapon_rack` | 武器立て | 里・稽古場と工房 | 1.8 × 0.6 × 1.8 | 700 | 1024 | — |
| `training_dummy` | 稽古の的 | 里・稽古場 | 0.9 × 0.5 × 1.9 | 800 | 1024 | — |
| `bench` | 長椅子 | 里の各所 | 1.6 × 0.4 × 0.5 | 200 | 1024 | — |
| `water_trough` | 水桶（飼葉桶） | 里・畜産場 | 1.6 × 0.5 × 0.5 | 300 | 1024 | — |
| `hay_bale` | 干し草の束 | 里・畜産場 | 1.0 × 0.6 × 0.6 | 300 | 1024 | — |
| `chicken_coop` | 鶏小屋 | 里・畜産場 | 1.6 × 1.2 × 1.5 | 900 | 1024 | — |
| `fish_drying_rack` | 魚の干し棚 | 里・養魚池 | 2.0 × 0.6 × 1.8 | 800 | 1024 | — |
| `pier` | 木桟橋 | 里・養魚池 | 6.0 × 1.6 × 1.2 | 1,200 | 1024 | — |
| `fish_cage` | 養魚いけす | 里・養魚池 | 2.0 × 2.0 × 1.0 | 800 | 1024 | — |
| `mine_cart` | 鉱山の手押し車 | 里・坑道 | 1.5 × 0.9 × 1.0 | 1,200 | 1024 | — |
| `mine_support` | 坑道の支え木 | 里・坑道（並べて使う） | 2.6 × 0.4 × 2.4 | 300 | 1024 | — |
| `hanging_lantern` | 吊り灯籠 | 里の軒先・坑道 | 0.3 × 0.3 × 0.5 | 300 | 1024 | — |
| `room_bed` | 自室の寝台 | 里・自室 | 2.1 × 1.1 × 0.9 | 600 | 1024 | — |
| `room_desk` | 自室の机 | 里・自室 | 1.5 × 0.7 × 0.8 | 500 | 1024 | — |
| `room_chest` | 自室の箱 | 里・自室 | 1.3 × 0.65 × 0.7 | 500 | 1024 | — |
| `room_rack` | 自室の装備掛け | 里・自室 | 1.0 × 0.6 × 1.8 | 600 | 1024 | — |
| `room_lamp` | 自室の灯 | 里・自室 | 0.4 × 0.4 × 1.5 | 300 | 1024 | — |

### 狩りの道具（9）

| ID | 名前 | 使う所 | 大きさ m | 三角形 | 解像度 | 元の絵 |
| --- | --- | --- | --- | --- | --- | --- |
| `calm_orb` | 鎮静玉 | 狩りの道具。投げる玉 | 0.14 × 0.14 × 0.14 | 200 | 1024 | — |
| `marker_orb` | 標識玉 | 狩りの道具。投げる玉 | 0.14 × 0.14 × 0.14 | 200 | 1024 | — |
| `heal_tonic` | 回復液の瓶 | 狩りの道具 | 0.1 × 0.1 × 0.2 | 200 | 1024 | — |
| `whetstone` | 研磨石 | 狩りの道具 | 0.2 × 0.08 × 0.05 | 150 | 1024 | — |
| `coating_bottle` | 弓のビン | 狩りの道具。環弓に付ける | 0.07 × 0.07 × 0.16 | 200 | 1024 | — |
| `pickaxe` | つるはし | 採掘の道具 | 0.6 × 0.08 × 0.9 | 300 | 1024 | — |
| `bug_net` | 虫網 | 虫取りの道具 | 0.4 × 0.4 × 1.3 | 300 | 1024 | — |
| `fishing_rod` | 釣り竿 | 釣りの道具 | 0.1 × 0.1 × 2.2 | 250 | 1024 | — |
| `carving_knife` | 剥ぎ取りの小刀 | 剥ぎ取りの道具 | 0.06 × 0.03 × 0.32 | 200 | 1024 | — |

## 第 3 便: 狩場ごとの岩・木・採取点

### 採取点（11）

| ID | 名前 | 使う所 | 大きさ m | 三角形 | 解像度 | 元の絵 |
| --- | --- | --- | --- | --- | --- | --- |
| `bone_pile_large` | 骨の採取点（大） | 巣と荒れ地 | 2.6 × 1.6 × 1.3 | 1,500 | 1024 | — |
| `ore_iron` | 採掘点・鉄 | 岩の多い狩場 | 1.8 × 1.3 × 0.9 | 900 | 1024 | — |
| `ore_copper` | 採掘点・銅 | 銅苔段丘 | 1.8 × 1.3 × 0.9 | 900 | 1024 | — |
| `crystal_amber` | 採掘点・琥珀色の晶 | 晶脈のある狩場 | 1.4 × 1.2 × 1.3 | 1,000 | 1024 | — |
| `ice_crystal` | 採掘点・氷晶 | 白霧氷谷 | 1.4 × 1.2 × 1.4 | 1,000 | 1024 | — |
| `glass_shard_node` | 採掘点・硝子層 | 硝砂海岸 | 1.6 × 1.2 × 0.9 | 900 | 1024 | — |
| `mushroom_cluster` | 採集点・きのこ | 森と湿原 | 0.8 × 0.7 × 0.5 | 700 | 1024 | — |
| `berry_bush` | 採集点・実のなる茂み | どの狩場にも | 1.2 × 1.0 × 0.9 | 1,200 | 1024 | — |
| `marsh_reed` | 採集点・湿原の葦 | 根絡み湿原 | 0.9 × 0.9 × 1.6 | 800 | 1024 | — |
| `frost_flower` | 採集点・霜の花 | 白霧氷谷 | 0.7 × 0.7 × 0.5 | 700 | 1024 | — |
| `flower_shrub` | 虫の採取点・花の茂み | どの狩場にも | 1.2 × 1.0 × 1.0 | 1,200 | 1024 | — |

### 岩・木・草（21）

| ID | 名前 | 使う所 | 大きさ m | 三角形 | 解像度 | 元の絵 |
| --- | --- | --- | --- | --- | --- | --- |
| `rock_r02` | 岩 R-02 | どの狩場にも置く岩（いまは、この図から形を作っている） | 1.29 × 1.01 × 0.19 | 900 | 1024 | あり（1_front・4_right） |
| `rock_r03` | 岩 R-03 | どの狩場にも置く岩（いまは、この図から形を作っている） | 1.09 × 0.91 × 0.54 | 900 | 1024 | あり（1_front・4_right） |
| `rock_r04` | 岩 R-04 | どの狩場にも置く岩（いまは、この図から形を作っている） | 1.13 × 1.08 × 0.44 | 900 | 1024 | あり（1_front・4_right） |
| `rock_r06` | 岩 R-06 | どの狩場にも置く岩（いまは、この図から形を作っている） | 2.54 × 2.08 × 1.43 | 900 | 1024 | あり（1_front・4_right） |
| `rock_r07` | 岩 R-07 | どの狩場にも置く岩（いまは、この図から形を作っている） | 3.58 × 2.64 × 0.51 | 900 | 1024 | あり（1_front・4_right） |
| `rock_r08` | 岩 R-08 | どの狩場にも置く岩（いまは、この図から形を作っている） | 2.91 × 2.37 × 1.29 | 900 | 1024 | あり（1_front・4_right） |
| `rock_r10` | 岩 R-10 | どの狩場にも置く岩（いまは、この図から形を作っている） | 2.7 × 1.21 × 1.68 | 900 | 1024 | あり（1_front・4_right） |
| `rock_r11` | 岩 R-11 | どの狩場にも置く岩（いまは、この図から形を作っている） | 2.86 × 2.38 × 1.02 | 900 | 1024 | あり（1_front・4_right） |
| `rock_r12` | 岩 R-12 | どの狩場にも置く岩（いまは、この図から形を作っている） | 2.76 × 2.19 × 1.19 | 900 | 1024 | あり（1_front・4_right） |
| `rock_r14` | 岩 R-14 | どの狩場にも置く岩（いまは、この図から形を作っている） | 6.34 × 5.5 × 3.05 | 900 | 1024 | あり（1_front・4_right） |
| `rock_r15` | 岩 R-15 | どの狩場にも置く岩（いまは、この図から形を作っている） | 6.86 × 4.25 × 2.86 | 900 | 1024 | あり（1_front・4_right） |
| `rock_r16` | 岩 R-16 | どの狩場にも置く岩（いまは、この図から形を作っている） | 2.45 × 2.24 × 4.56 | 900 | 1024 | あり（1_front・4_right） |
| `rock_r18` | 岩 R-18 | どの狩場にも置く岩（いまは、この図から形を作っている） | 5.95 × 4.88 × 3.17 | 900 | 1024 | あり（1_front・4_right） |
| `rock_r19` | 岩 R-19 | どの狩場にも置く岩（いまは、この図から形を作っている） | 6.35 × 5.29 × 2.67 | 900 | 1024 | あり（1_front・4_right） |
| `dead_tree` | 枯れ木 | 岩の多い狩場 | 3.5 × 3.0 × 6.0 | 2,500 | 1024 | — |
| `twisted_tree` | ねじれた低木 | 風礫盆地の高い所 | 4.0 × 3.0 × 3.5 | 3,000 | 1024 | — |
| `fallen_log` | 倒木 | 森と湿原 | 4.0 × 0.9 × 0.9 | 900 | 1024 | — |
| `stump` | 切り株 | 森と里のまわり | 1.0 × 1.0 × 0.6 | 500 | 1024 | — |
| `fern_clump` | シダの株 | 森と湿原 | 1.0 × 1.0 × 0.7 | 900 | 1024 | — |
| `monster_nest` | 大型の巣 | 巣のエリア | 6.0 × 6.0 × 1.0 | 2,500 | 1024 | — |
| `skull_remains` | 大きな頭骨 | 巣と荒れ地 | 1.8 × 1.2 × 1.0 | 1,200 | 1024 | — |

### 狩場ごとの自然物（19）

| ID | 名前 | 使う所 | 大きさ m | 三角形 | 解像度 | 元の絵 |
| --- | --- | --- | --- | --- | --- | --- |
| `wind_pillar` | 風礫盆地・風で削れた岩の柱 | 風礫盆地 | 3.0 × 2.6 × 7.0 | 2,500 | 1536 | — |
| `ice_pillar` | 白霧氷谷・氷の柱 | 白霧氷谷 | 2.2 × 2.0 × 5.0 | 2,000 | 1536 | — |
| `snow_boulder` | 白霧氷谷・雪をかぶった岩 | 白霧氷谷 | 2.4 × 2.0 × 1.6 | 900 | 1024 | — |
| `frozen_tree` | 白霧氷谷・凍った枯れ木 | 白霧氷谷 | 3.0 × 2.6 × 5.5 | 2,500 | 1024 | — |
| `ice_slab` | 白霧氷谷・割れた氷板 | 白霧氷谷 | 2.6 × 1.8 × 0.9 | 700 | 1024 | — |
| `swamp_tree` | 根絡み湿原・板根の木 | 根絡み湿原 | 6.0 × 6.0 × 9.0 | 5,000 | 1536 | — |
| `root_arch` | 根絡み湿原・根のアーチ | 根絡み湿原 | 5.0 × 2.0 × 3.0 | 2,500 | 1024 | — |
| `mossy_stump` | 根絡み湿原・苔むした大株 | 根絡み湿原 | 2.2 × 2.0 × 1.4 | 1,200 | 1024 | — |
| `giant_trunk` | 霧灯樹海・大樹の幹（根元） | 霧灯樹海 | 6.0 × 6.0 × 9.0 | 4,000 | 1536 | — |
| `lantern_plant` | 霧灯樹海・灯の実の草 | 霧灯樹海 | 0.8 × 0.8 × 1.4 | 900 | 1024 | — |
| `giant_root` | 霧灯樹海・地を這う大根 | 霧灯樹海 | 7.0 × 1.6 × 1.4 | 1,500 | 1024 | — |
| `shelf_fungus_log` | 霧灯樹海・棚きのこの倒木 | 霧灯樹海 | 3.5 × 1.0 × 1.3 | 1,200 | 1024 | — |
| `glass_slab` | 硝砂海岸・硝子の板岩 | 硝砂海岸 | 3.0 × 2.0 × 1.6 | 900 | 1024 | — |
| `sea_stack` | 硝砂海岸・海食の岩柱 | 硝砂海岸 | 4.0 × 3.5 × 8.0 | 2,500 | 1536 | — |
| `driftwood` | 硝砂海岸・流木 | 硝砂海岸 | 3.0 × 1.0 × 0.8 | 600 | 1024 | — |
| `shell_cluster` | 硝砂海岸・貝のかたまり | 硝砂海岸 | 0.9 × 0.7 × 0.4 | 600 | 1024 | — |
| `copper_rock` | 銅苔段丘・銅脈の苔岩 | 銅苔段丘 | 2.6 × 2.0 × 1.5 | 1,000 | 1024 | — |
| `moss_mound` | 銅苔段丘・苔の丘 | 銅苔段丘 | 1.8 × 1.5 × 0.6 | 500 | 1024 | — |
| `spring_basin` | 銅苔段丘・湧水の石 | 銅苔段丘 | 1.8 × 1.5 × 0.7 | 700 | 1024 | — |

## プロンプト（全部）

共通の文（様式・撮り方）は、どのプロンプトにも入っている。物を足す時は、道具の表に 1 行足す。

**`hub_workshop`** 工房

```
A small mountain-village blacksmith workshop: fieldstone walls, heavy timber frame, moss-green slate roof, a stone chimney, a wide dark doorway, a forge hearth and an anvil under the eave. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`hub_shop`** 商店

```
A small village general store: open timber stall front with a red-and-cream striped canvas awning, a plank counter, shelves of jars and sacks, crates and a barrel beside it, slate roof. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`hub_board`** 広場の依頼板（初級）

```
A freestanding wooden quest notice board with two thick posts, a small shingled roof and several blank parchment sheets pinned to the planks. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`hub_chest_tent`** 装備箱の天幕

```
A square open canvas pavilion on four timber posts with bronze brackets; under it a large iron-banded equipment chest and an empty wooden weapon rack. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`hub_inn`** 狩人の宿

```
A two-storey mountain inn for hunters: fieldstone ground floor, timber-framed upper floor with a narrow balcony, steep moss-green slate roof, stone chimney, a blank hanging signboard and a lantern by the door. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`hub_house_a`** 住居 A

```
A small one-storey mountain cottage: low fieldstone plinth, dark plank walls, steep slate roof, one stone chimney, a plank door, two shuttered windows. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`hub_house_b`** 住居 B

```
A small L-shaped mountain cottage with a lean-to porch on timber posts, fieldstone plinth, plank walls, slate roof, a rain barrel at the corner. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`hub_hall`** 集会所

```
A village assembly hall: long timber building on a stone base with a wide gable slate roof, big double doors with bronze hinges, a bronze bell hanging under the front eave. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`hub_storehouse`** 資材庫

```
A raised-floor timber storehouse standing on short stone piers, windowless plank walls, a heavy door with a bronze bar lock, slate roof, a short ladder at the door. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`hub_mill`** 水車小屋（水車なし）

```
A small water mill house without its wheel: fieldstone lower storey, plank upper storey, gable slate roof, one door, and a round bronze-rimmed axle hole in the side wall. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`hub_mill_wheel`** 水車

```
A wooden water wheel alone, about three meters across, with thick spokes, paddle boards, iron bands and a short wooden axle, seen from the side at a slight angle. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`hub_shed`** 半屋外の作業場

```
An open-sided work shed: six timber posts carrying a mono-pitch shingled roof, with a heavy workbench, a round grindstone on a stand and a tool crate under it. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`hub_watch`** 見張りの灯

```
A lookout beacon tower: square fieldstone base, braced timber frame above, a small roofed platform at the top holding a large bronze lantern cage. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`hub_lift`** 荷揚げの昇降台

```
A cargo hoist: tall braced timber frame with a big wooden pulley wheel at the top, thick ropes, and a square plank cargo platform with low rails hanging at the bottom. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`route_lamp`** 道しるべの灯

```
A wooden route marker post with bronze bands and a short bracket arm from which a bronze-framed lantern hangs. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`closed_route_sign`** 通行止めの柵

```
A wooden road barrier: two thick posts, crossed planks and a blank hanging plank sign on ropes, bronze corner plates. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`record_board`** 記録の板

```
A thick rounded wooden clipboard-style record board with a bronze clip at the top, blank face. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`supply_cart`** 荷車

```
A two-wheeled wooden hand cart loaded with strapped crates, rolled canvas and a basket of jars, iron-rimmed spoked wheels, two long pull shafts. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`replaceable_parts`** 替えの部品の包み

```
A repair kit laid on canvas: strapped timber planks, bronze brackets and pins, a coil of rope and a wooden mallet in a leather roll. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`crates_stack`** 材料の箱

```
A stack of three rough wooden supply crates of different sizes with rope handles and bronze corner plates, one tilted on top. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`logs_pile`** 丸太置き場

```
A neat pile of six short debarked logs held between four upright wooden stakes. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`cooling_tank`** 冷却槽

```
A low rectangular quenching trough made of fieldstone blocks with a dark still water surface and iron tongs resting on the rim. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`anvil_stump`** 金床

```
A black iron anvil bolted to a wide oak stump, with a smith hammer lying on the stump. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`firewood_rack`** 薪棚

```
A firewood rack: a simple timber frame with a small shingled cover, tightly stacked split logs inside. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`camp_tent`** 野営地の天幕

```
A ridge tent of undyed canvas on a timber frame with rope guys and wooden pegs, the front flaps tied open, a lantern hanging on the front post. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`supply_box`** 支給箱

```
A sturdy wooden supply chest with bronze bands, a curved lid and a wide blue-grey cloth strap across it. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`delivery_box`** 納品箱

```
A sturdy open-topped wooden delivery crate with bronze bands and a dull red cloth strap, a short pole with a small plain red pennant fixed to one corner. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`campfire`** 焚き火

```
A campfire place without flames: a ring of fieldstones with charred logs, and an iron cooking pot hanging from a three-legged wooden tripod. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`camp_bedroll`** 寝床

```
A hunter bedroll: a thick straw-filled canvas mattress with a rolled wool blanket and a leather pack as a pillow. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`ore_bronze`** 採掘点・青銅色の晶脈

```
A low grey-brown rock outcrop split by a bright amber-bronze crystal vein, with a few small bronze crystals at one end. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`herb_broadleaf`** 採集点・薬草

```
A knee-high medicinal herb: a rosette of large grey-green veined leaves around three stems of pale closed buds. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`bone_pile_small`** 骨の採取点（小）

```
A small weathered pile of large animal bones: several ribs, two long bones and one jawbone half sunk in dry earth. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`bug_log`** 虫の採取点・朽ち木

```
A short rotting log lying on its side with bore holes, peeling bark, moss and a few shelf fungi. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`fishing_stake`** 釣り場の目印

```
A fishing spot marker: a clump of thick marsh reeds with a wooden stake driven in beside it, a cork float and a small wicker creel hanging on the stake. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`rock_r01`** 岩 R-01

```
A single weathered grey-brown boulder with cracked, layered faces and a little dry moss in the cracks. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`rock_r05`** 岩 R-05

```
A single weathered grey-brown boulder with cracked, layered faces and a little dry moss in the cracks. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`rock_r09`** 岩 R-09

```
A single weathered grey-brown boulder with cracked, layered faces and a little dry moss in the cracks. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`rock_r13`** 岩 R-13

```
A single weathered grey-brown boulder with cracked, layered faces and a little dry moss in the cracks. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`rock_r17`** 岩 R-17

```
A single weathered grey-brown boulder with cracked, layered faces and a little dry moss in the cracks. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`rock_r20`** 岩 R-20

```
A single weathered grey-brown boulder with cracked, layered faces and a little dry moss in the cracks. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`stones_cluster`** 小石のかたまり

```
A small cluster of four grey angular stones of different sizes resting together. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`dry_shrub`** 低い茂み

```
A low dense shrub with small grey-green leaves on stiff woody twigs. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`bronze_crystal_rock`** 青銅色の晶の岩

```
A small brown rock with blocky bronze-colored crystal faces and thin amber cracks. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`dead_branch`** 枯れ枝

```
A fallen dead branch with a broken end and a few short side twigs, grey bark. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`broadleaf_tree`** 広葉樹

```
A mature broadleaf mountain tree with a thick trunk, a few big branches and a full rounded crown of dense dull green foliage shown as solid leafy clumps. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`conifer_tree`** 針葉樹

```
A tall mountain conifer with a straight trunk and five heavy tiers of dark blue-green drooping boughs shown as solid masses. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`bind_trap`** 拘束罠（置いた姿）

```
A hunting snare trap set on the ground: a round bronze base plate with four folded iron jaws and a coiled hemp rope net around it. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`hub_board_r2`** 西の依頼所（中級）

```
A roofed quest counter: a wide wooden notice board with blank parchments under a shingled lean-to roof, a writing shelf in front, a small bronze bell and a rack of scroll boxes. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`hub_board_r3`** 東の調査所（上級）

```
A survey office booth: open-front timber hut with a slate roof, a large map table, racks of rolled maps, and a brass surveying instrument on a wooden tripod. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`hub_board_r4`** 帰路の詰所（極級）

```
A mountain pass guard post: low fieldstone base, heavy dark timber upper wall, slate roof, an iron-banded blank notice board on the front and a big signal lantern on the corner. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`hub_dining`** 山里の食事処

```
An open-front village eatery: timber posts and slate roof, a stone cooking hearth with an iron pot, a plank counter, two benches and a cream canvas awning. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`hub_bath`** 水音の湯

```
A small hot-spring bathhouse: a timber changing hut with slate roof beside a round fieldstone-rimmed pool, a wooden water spout and a stack of wooden buckets. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`hub_trade`** 山越えの交易所

```
A trading post stall: canvas roof on timber posts, a counter with a bronze balance scale, pack saddles, bundled furs and roped crates stacked at the side. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`hub_mix`** 炉の調合工房

```
A small apothecary workshop hut: timber frame, slate roof, an open front bench with a stone mortar, clay jars, bundles of dried herbs hanging from a rail and a small clay furnace. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`hub_research`** 灯見の研究所

```
A field research hut: timber walls on a stone base, slate roof with a small skylight, shelves of bones and specimen jars under the eave, a slanted drawing desk by the door. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`hub_expedition`** 探索隊の詰所

```
An expedition station: a canvas-walled timber hut with stacked backpacks, coiled ropes, climbing poles in a rack and a blank route board on an easel. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`hub_farm_hut`** 農場の管理小屋

```
A tiny farm tool hut with plank walls and a shingled roof, hoes and a rake leaning by the door, seed sacks and a watering bucket. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`hub_gallery`** 狩人の展示室

```
A small open display pavilion: timber posts and slate roof over three empty wooden trophy stands and one empty armor stand. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`hub_mine_entrance`** 坑道の入口

```
A mine adit entrance set into a rough rock face: heavy timber portal frame, dark tunnel mouth, short wooden rail track coming out, a lantern on the frame. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`hub_pond_gate`** 養魚池の入口

```
A simple timber gateway to a fish pond: two posts and a shingled crossbeam, a landing net and a wicker fish basket hanging on one post. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`hub_ranch_barn`** 畜産場の小屋

```
A small livestock barn: plank walls on a stone base, slate roof, a half door, a hay loft opening with a pulley beam, a water trough at the side. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`wash_basin`** 洗い場

```
A communal washing place: a long fieldstone basin with a wooden spout, a washboard and two wooden tubs on the rim. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`laundry_poles`** 物干し

```
A laundry rack: two forked wooden posts carrying a thick pole with three plain cloths in cream, dull green and faded blue hanging stiffly. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`survey_desk`** 調査の机

```
An outdoor survey desk: a slanted plank table with a blank map held by stone weights, a brass compass, rolled maps in a box beside it. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`crop_plant`** 畑の作物

```
One leafy root-vegetable plant growing from a small mound of dark soil, broad dull green leaves. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`bean_poles`** 豆の支柱

```
A cone of four tied wooden poles covered with a thick climbing bean plant, shown as solid leafy masses. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`fence_section`** 柵（1 区画 2m）

```
One straight section of rustic timber fence: two thick posts and two horizontal split rails, seen from the front at a slight angle. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`barrel`** 樽

```
An oak barrel with three dull bronze hoops and a wooden lid. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`sacks_pile`** 麻袋の山

```
A pile of four full hemp sacks tied with rope, one leaning on the others. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`weapon_rack`** 武器立て

```
An empty wooden weapon rack with two notched crossbars and bronze brackets, standing on two wide feet. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`training_dummy`** 稽古の的

```
A training dummy: a thick wooden post with a straw-wrapped body, a crossbar for arms bound with rope and a dented round wooden shield. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`bench`** 長椅子

```
A simple heavy plank bench on two solid log legs. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`water_trough`** 水桶（飼葉桶）

```
A livestock water trough carved from half a log, set on two short log supports, with a dark still water surface. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`hay_bale`** 干し草の束

```
A rectangular bale of pale hay bound with two hemp ropes. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`chicken_coop`** 鶏小屋

```
A small raised chicken coop on four legs with plank walls, a shingled roof, a round door hole and a short ramp. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`fish_drying_rack`** 魚の干し棚

```
A fish drying rack: a timber frame with three poles carrying rows of split dried fish, shown as thick flat shapes. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`pier`** 木桟橋

```
A short wooden fishing pier: plank deck on six round posts with one mooring post wrapped in rope. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`fish_cage`** 養魚いけす

```
A square floating fish pen: a timber frame with thick woven wicker sides and a hinged plank lid. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`mine_cart`** 鉱山の手押し車

```
A small wooden mine cart with iron bands and four iron wheels, half filled with grey ore rocks. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`mine_support`** 坑道の支え木

```
One mine tunnel support frame: two thick upright timbers and a heavy crossbeam with wooden wedges, seen from the front at a slight angle. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`hanging_lantern`** 吊り灯籠

```
A bronze-framed hanging lantern with four horn panes, a ring handle and a short chain of three thick links. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`room_bed`** 自室の寝台

```
A sturdy timber bed with a carved headboard, a thick straw mattress, a folded wool blanket in dull green and a fur throw. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`room_desk`** 自室の机

```
A heavy plank writing desk with one drawer and a three-legged stool, a blank book and an unlit candle holder on top. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`room_chest`** 自室の箱

```
A wide storage chest of dark timber with bronze bands, a curved lid and a big bronze latch. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`room_rack`** 自室の装備掛け

```
An empty wooden armor stand: a cross-shaped post on a round base with a rounded head block and shoulder bar. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`room_lamp`** 自室の灯

```
A floor lamp: a turned wooden pole on a round base carrying a bronze lantern with horn panes. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`calm_orb`** 鎮静玉

```
A fist-sized throwing orb of dull blue-green fired clay wrapped in a cross of hemp cord with a short fuse cord. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`marker_orb`** 標識玉

```
A fist-sized throwing orb of dull pink fired clay wrapped in a cross of hemp cord with a wax seal. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`heal_tonic`** 回復液の瓶

```
A small squat flask of dark green glazed clay with a cork stopper tied down with cord and a leather neck loop. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`whetstone`** 研磨石

```
A rectangular grey whetstone, worn hollow in the middle, with a leather wrist loop through one end. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`coating_bottle`** 弓のビン

```
A narrow horn vial with a bronze cap and a bronze clip on its side. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`pickaxe`** つるはし

```
A hunter pickaxe: a short ash handle with leather grip wrap and a double-pointed dark iron head. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`bug_net`** 虫網

```
An insect net: a wooden handle with a round bentwood hoop and a deep bag of coarse cream netting shown as a solid soft shape. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`fishing_rod`** 釣り竿

```
A sturdy fishing rod of jointed dark cane with bronze ferrules, a cork grip and a small wooden reel, shown straight and upright. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`carving_knife`** 剥ぎ取りの小刀

```
A short broad carving knife with a dark iron blade, a bronze guard and an antler handle wrapped in cord. Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. Worn, practical, hand-built, with sturdy chunky shapes and no thin wires. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`rock_r02`** 岩 R-02

```
A single weathered grey-brown boulder with cracked, layered faces and a little dry moss in the cracks. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`rock_r03`** 岩 R-03

```
A single weathered grey-brown boulder with cracked, layered faces and a little dry moss in the cracks. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`rock_r04`** 岩 R-04

```
A single weathered grey-brown boulder with cracked, layered faces and a little dry moss in the cracks. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`rock_r06`** 岩 R-06

```
A single weathered grey-brown boulder with cracked, layered faces and a little dry moss in the cracks. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`rock_r07`** 岩 R-07

```
A single weathered grey-brown boulder with cracked, layered faces and a little dry moss in the cracks. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`rock_r08`** 岩 R-08

```
A single weathered grey-brown boulder with cracked, layered faces and a little dry moss in the cracks. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`rock_r10`** 岩 R-10

```
A single weathered grey-brown boulder with cracked, layered faces and a little dry moss in the cracks. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`rock_r11`** 岩 R-11

```
A single weathered grey-brown boulder with cracked, layered faces and a little dry moss in the cracks. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`rock_r12`** 岩 R-12

```
A single weathered grey-brown boulder with cracked, layered faces and a little dry moss in the cracks. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`rock_r14`** 岩 R-14

```
A single weathered grey-brown boulder with cracked, layered faces and a little dry moss in the cracks. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`rock_r15`** 岩 R-15

```
A single weathered grey-brown boulder with cracked, layered faces and a little dry moss in the cracks. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`rock_r16`** 岩 R-16

```
A single weathered grey-brown boulder with cracked, layered faces and a little dry moss in the cracks. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`rock_r18`** 岩 R-18

```
A single weathered grey-brown boulder with cracked, layered faces and a little dry moss in the cracks. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`rock_r19`** 岩 R-19

```
A single weathered grey-brown boulder with cracked, layered faces and a little dry moss in the cracks. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`dead_tree`** 枯れ木

```
A dead standing tree with a pale grey trunk, a split top and five thick bare branches, no leaves. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`twisted_tree`** ねじれた低木

```
A low wind-bent mountain tree with a twisted trunk leaning to one side and a flat crown of dull green foliage shown as solid clumps. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`fallen_log`** 倒木

```
A large fallen tree trunk lying on its side with broken root stubs at one end, moss on top and peeling bark. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`stump`** 切り株

```
A wide old tree stump with spreading roots, a jagged broken top and moss on one side. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`fern_clump`** シダの株

```
A clump of broad fern fronds arching outward from the center, dull green, shown as thick leaf shapes. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`monster_nest`** 大型の巣

```
A large ground nest of a big beast: a wide shallow ring of piled broken branches, dry grass and a few big bones, with a trampled hollow in the middle. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`skull_remains`** 大きな頭骨

```
A weathered skull of a large horned beast lying on its side, one horn broken, cracks and dry moss on the bone. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`bone_pile_large`** 骨の採取点（大）

```
A weathered ribcage of a large beast: a curved row of thick ribs rising from a spine half buried in dry earth. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`ore_iron`** 採掘点・鉄

```
A dark grey rock outcrop with rusty brown streaks and blocks of dull blue-grey iron ore showing in its cracks. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`ore_copper`** 採掘点・銅

```
A mossy rock outcrop with thick bands of copper-colored ore and patches of green verdigris. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`crystal_amber`** 採掘点・琥珀色の晶

```
A cluster of thick opaque amber-colored crystal columns growing from a brown rock base. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`ice_crystal`** 採掘点・氷晶

```
A cluster of thick opaque pale blue ice crystal spikes growing from a snow-covered rock base. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`glass_shard_node`** 採掘点・硝子層

```
A low outcrop of dull dark green volcanic glass in layered slabs with sharp broken edges, pale sand in the gaps, opaque and not shiny. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`mushroom_cluster`** 採集点・きのこ

```
A cluster of seven thick-stemmed mushrooms with dull ochre caps growing from a patch of moss. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`berry_bush`** 採集点・実のなる茂み

```
A round bush with dense dull green leaves shown as solid clumps and clusters of dark red berries. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`marsh_reed`** 採集点・湿原の葦

```
A tall clump of thick marsh reeds with brown seed heads rising from a small muddy mound. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`frost_flower`** 採集点・霜の花

```
A low alpine plant with thick silver-grey leaves in a rosette and three pale blue star-shaped flowers, dusted with frost. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`flower_shrub`** 虫の採取点・花の茂み

```
A flowering shrub with dense dull green foliage shown as solid clumps and many small pale yellow blossoms. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`wind_pillar`** 風礫盆地・風で削れた岩の柱

```
A tall wind-carved rock pillar of layered grey-brown stone, narrower at the base than at the top, with thin bronze-colored veins. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`ice_pillar`** 白霧氷谷・氷の柱

```
A thick column of opaque pale blue ice with a snow cap and a wide frozen base, ridged surface. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`snow_boulder`** 白霧氷谷・雪をかぶった岩

```
A dark grey boulder with a thick cap of snow and short blunt icicles under its overhang. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`frozen_tree`** 白霧氷谷・凍った枯れ木

```
A dead tree coated in frost and rime: pale trunk, five thick bare branches with snow lying on them. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`ice_slab`** 白霧氷谷・割れた氷板

```
A tilted slab of thick opaque blue-white ice, broken at the edges, resting on smaller ice blocks. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`swamp_tree`** 根絡み湿原・板根の木

```
A swamp tree with huge buttress roots spreading from a thick trunk, a low wide crown of dark foliage shown as solid clumps, thick hanging moss. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`root_arch`** 根絡み湿原・根のアーチ

```
An arch formed by two giant intertwined tree roots rising from mud and joining at the top, moss on the upper side, wide enough to walk under. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`mossy_stump`** 根絡み湿原・苔むした大株

```
A huge rotten tree stump covered in thick moss with hollow sides and thick roots gripping the ground. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`giant_trunk`** 霧灯樹海・大樹の幹（根元）

```
The lower part of a giant ancient tree: a massive ridged trunk nine meters tall with flaring roots, cut off flat at the top, dark bark with moss and pale lichen. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`lantern_plant`** 霧灯樹海・灯の実の草

```
A forest plant with one thick curved stem, broad dark leaves and three hanging pale yellow lantern-shaped seed pods, opaque. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`giant_root`** 霧灯樹海・地を這う大根

```
A long thick tree root snaking across the ground, half buried at both ends, dark bark with moss on top. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`shelf_fungus_log`** 霧灯樹海・棚きのこの倒木

```
A fallen forest log covered with rows of large pale shelf fungi and thick moss. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`glass_slab`** 硝砂海岸・硝子の板岩

```
A tilted slab of dull dark green volcanic glass with conchoidal broken edges, wind-polished on top, opaque and not shiny, standing in pale sand. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`sea_stack`** 硝砂海岸・海食の岩柱

```
A sea stack: a tall pale grey rock tower undercut at the base, with horizontal erosion ledges and dried seaweed marks. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`driftwood`** 硝砂海岸・流木

```
A bleached silver-grey driftwood trunk with smooth worn branch stubs. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`shell_cluster`** 硝砂海岸・貝のかたまり

```
A cluster of large thick spiral and fan shells in pale cream and dull pink, half set in sand. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`copper_rock`** 銅苔段丘・銅脈の苔岩

```
A stepped terrace rock covered in thick moss on top, with bands of copper-colored ore and green verdigris on its broken faces. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`moss_mound`** 銅苔段丘・苔の丘

```
A low rounded mound of thick deep green moss over stones, with a few small ferns. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```

**`spring_basin`** 銅苔段丘・湧水の石

```
A natural spring stone: a mossy rock with a shallow bowl holding dark still water and copper-green stains where the water runs over the rim. Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands. One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.
```
