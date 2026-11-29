#!/usr/bin/env python3
"""Hi3D（画像から 3D を作る道具）で、里・野営地・狩場の物を作るための、プロンプトと画像をまとめる（v0.95.0。docs/spec.md の 38.3）。

モンスター以外（建物・小物・野営地・採取点・岩と木・狩りの道具）の一覧 CATALOG が正本。1 つの物に、
  ・プロンプト（英語。Hi3D の「文から絵」→「絵から 3D」へ、そのまま貼る）
  ・あれば、元になる絵（art-source の設定図・原画を、1 つずつ切り出して、正方形へそろえたもの）
  ・ゲームでの大きさ（幅 × 奥行 × 高さ m）と、取り込む時の三角形の目安
を持たせる。出力:
  docs/hi3d-assets.md            一覧と、全部のプロンプト（この道具の出力。手で編集しない）
  tools/out/hi3d_env/pack/       物ごとのフォルダ（1_front.jpg … と prompt.txt）と hi3d_env_images.zip
  tools/out/hi3d_env/page/       スマホで見る 1 ページ（index.html・assets.json・img/）= アーティファクトとして公開する
使い方: python3 tools/hi3d-env.py     （tools/out は、リポジトリに入れない）
"""
import json
import shutil
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
ART = ROOT / 'art-source'
OUT = ROOT / 'tools/out/hi3d_env'
PACK = OUT / 'pack'
PAGE = OUT / 'page'

# ---- プロンプトの共通の文 ----
STYLE = ('Asset for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, muted earthy colors: '
         'weathered grey-brown timber, dull bronze fittings, grey fieldstone, moss-green slate shingles, undyed cream canvas, hemp rope. '
         'Worn, practical, hand-built, with sturdy chunky shapes and no thin wires.')
NATURE = ('Natural scenery object for a grounded fantasy hunting game set in a misty mountain frontier. Hand-painted semi-realistic look, '
          'muted natural colors, believable geology and botany, sturdy chunky shapes with no thin strands.')
SHOT = ('One single object only, complete and uncropped, centered, filling about 70 percent of a square frame. '
        'Three-quarter view from the front-left, camera slightly above. Plain pure white background, soft even studio light, '
        'no cast shadow, no ground, no scenery, no people, no animals, no text, no letters, no glow, no smoke, matte opaque materials.')

GROUPS = {
    'hub_bld': '里の建物', 'hub_prop': '里の小物', 'camp': '野営地', 'node': '採取点',
    'nature': '岩・木・草', 'region': '狩場ごとの自然物', 'tool': '狩りの道具',
}
BATCHES = {1: '第 1 便: いま里と野営地に建っている物と、どの狩場でも使う物', 2: '第 2 便: 里の施設と暮らしの小物・道具', 3: '第 3 便: 狩場ごとの岩・木・採取点'}
R = ART / 'env/rocks'
S = ART / 'story'
E = ART / 'env'


def a(i, batch, group, jp, use, size, tris, desc, art=None, res=1024, nature=False, note=''):
    return dict(id=i, batch=batch, group=group, jp=jp, use=use, size=size, tris=tris, desc=desc, art=art or [], res=res, nature=nature, note=note)


def rock(n, batch):
    return a(f'rock_r{n:02d}', batch, 'nature', f'岩 R-{n:02d}', 'どの狩場にも置く岩（いまは、この図から形を作っている）', None, 900,
             'A single weathered grey-brown boulder with cracked, layered faces and a little dry moss in the cracks.', art=[(R / f'rock_r{n:02d}_v1.png', 'rock')], nature=True)


CATALOG = [
    # ================= 第 1 便 =================
    a('hub_workshop', 1, 'hub_bld', '工房', '里・炉の段。武器と防具を作る所', (7.2, 5.0, 5.2), 12000,
      'A small mountain-village blacksmith workshop: fieldstone walls, heavy timber frame, moss-green slate roof, a stone chimney, a wide dark doorway, a forge hearth and an anvil under the eave.',
      art=[(E / 'bld_workshop_v1.png', 'pair')], res=1536),
    a('hub_shop', 1, 'hub_bld', '商店', '里・広場。道具を売り買いする所', (7.0, 4.2, 4.4), 12000,
      'A small village general store: open timber stall front with a red-and-cream striped canvas awning, a plank counter, shelves of jars and sacks, crates and a barrel beside it, slate roof.',
      art=[(E / 'bld_shop_v1.png', 'pair')], res=1536),
    a('hub_board', 1, 'hub_bld', '広場の依頼板（初級）', '里・広場。初級の依頼を受ける所', (2.6, 0.5, 3.0), 2500,
      'A freestanding wooden quest notice board with two thick posts, a small shingled roof and several blank parchment sheets pinned to the planks.',
      art=[(E / 'bld_board_v1.png', 'pair')]),
    a('hub_chest_tent', 1, 'hub_bld', '装備箱の天幕', '里・広場。装備を替える所', (3.2, 3.2, 3.4), 5000,
      'A square open canvas pavilion on four timber posts with bronze brackets; under it a large iron-banded equipment chest and an empty wooden weapon rack.',
      art=[(E / 'bld_chest_v1.png', 'pair')]),
    a('hub_inn', 1, 'hub_bld', '狩人の宿', '里・暮らしの段', (9.0, 6.5, 7.0), 15000,
      'A two-storey mountain inn for hunters: fieldstone ground floor, timber-framed upper floor with a narrow balcony, steep moss-green slate roof, stone chimney, a blank hanging signboard and a lantern by the door.', res=1536),
    a('hub_house_a', 1, 'hub_bld', '住居 A', '里・暮らしの段', (6.0, 5.0, 4.6), 9000,
      'A small one-storey mountain cottage: low fieldstone plinth, dark plank walls, steep slate roof, one stone chimney, a plank door, two shuttered windows.', res=1536),
    a('hub_house_b', 1, 'hub_bld', '住居 B', '里・暮らしの段（A と形を変える）', (7.0, 5.5, 4.8), 9000,
      'A small L-shaped mountain cottage with a lean-to porch on timber posts, fieldstone plinth, plank walls, slate roof, a rain barrel at the corner.', res=1536),
    a('hub_hall', 1, 'hub_bld', '集会所', '里・灯見の台', (11.0, 7.0, 6.5), 15000,
      'A village assembly hall: long timber building on a stone base with a wide gable slate roof, big double doors with bronze hinges, a bronze bell hanging under the front eave.', res=1536),
    a('hub_storehouse', 1, 'hub_bld', '資材庫', '里・水音の庭', (6.0, 4.5, 4.5), 8000,
      'A raised-floor timber storehouse standing on short stone piers, windowless plank walls, a heavy door with a bronze bar lock, slate roof, a short ladder at the door.', res=1536),
    a('hub_mill', 1, 'hub_bld', '水車小屋（水車なし）', '里・水音の庭。水車は別の物（回すため）', (4.2, 3.8, 4.8), 8000,
      'A small water mill house without its wheel: fieldstone lower storey, plank upper storey, gable slate roof, one door, and a round bronze-rimmed axle hole in the side wall.', res=1536),
    a('hub_mill_wheel', 1, 'hub_bld', '水車', '里・水音の庭。回る部品', (3.2, 0.9, 3.2), 3000,
      'A wooden water wheel alone, about three meters across, with thick spokes, paddle boards, iron bands and a short wooden axle, seen from the side at a slight angle.'),
    a('hub_shed', 1, 'hub_bld', '半屋外の作業場', '里・炉の段', (6.4, 4.6, 3.6), 7000,
      'An open-sided work shed: six timber posts carrying a mono-pitch shingled roof, with a heavy workbench, a round grindstone on a stand and a tool crate under it.', res=1536),
    a('hub_watch', 1, 'hub_bld', '見張りの灯', '里・灯見の台', (2.6, 2.6, 7.5), 5000,
      'A lookout beacon tower: square fieldstone base, braced timber frame above, a small roofed platform at the top holding a large bronze lantern cage.', res=1536),
    a('hub_lift', 1, 'hub_bld', '荷揚げの昇降台', '里・水音の庭と炉の段のあいだ', (3.0, 3.0, 8.0), 5000,
      'A cargo hoist: tall braced timber frame with a big wooden pulley wheel at the top, thick ropes, and a square plank cargo platform with low rails hanging at the bottom.', res=1536),

    a('route_lamp', 1, 'hub_prop', '道しるべの灯', '里と狩場の道ぞい（いまは 14 本）', (0.9, 0.3, 3.3), 800,
      'A wooden route marker post with bronze bands and a short bracket arm from which a bronze-framed lantern hangs.', art=[(S / 'prop_story_route_lamp_on_v1.png', 'single')]),
    a('closed_route_sign', 1, 'hub_prop', '通行止めの柵', '里の出口', (2.2, 0.5, 1.8), 900,
      'A wooden road barrier: two thick posts, crossed planks and a blank hanging plank sign on ropes, bronze corner plates.', art=[(S / 'prop_story_closed_route_sign_v1.png', 'single')]),
    a('record_board', 1, 'hub_prop', '記録の板', '里・広場の記録台', (1.2, 0.1, 0.9), 300,
      'A thick rounded wooden clipboard-style record board with a bronze clip at the top, blank face.', art=[(S / 'prop_story_record_board_v1.png', 'single')]),
    a('supply_cart', 1, 'hub_prop', '荷車', '里・広場', (3.2, 1.5, 1.7), 4000,
      'A two-wheeled wooden hand cart loaded with strapped crates, rolled canvas and a basket of jars, iron-rimmed spoked wheels, two long pull shafts.', art=[(S / 'prop_story_supply_cart_v1.png', 'single')]),
    a('replaceable_parts', 1, 'hub_prop', '替えの部品の包み', '里・工房の前', (1.0, 0.7, 0.4), 800,
      'A repair kit laid on canvas: strapped timber planks, bronze brackets and pins, a coil of rope and a wooden mallet in a leather roll.', art=[(S / 'prop_story_replaceable_parts_v1.png', 'single')]),
    a('crates_stack', 1, 'hub_prop', '材料の箱', '里・炉の段と荷揚げ場', (1.5, 1.2, 1.4), 600,
      'A stack of three rough wooden supply crates of different sizes with rope handles and bronze corner plates, one tilted on top.'),
    a('logs_pile', 1, 'hub_prop', '丸太置き場', '里・炉の段', (2.2, 1.3, 1.0), 700,
      'A neat pile of six short debarked logs held between four upright wooden stakes.'),
    a('cooling_tank', 1, 'hub_prop', '冷却槽', '里・工房の横', (1.6, 0.9, 0.7), 400,
      'A low rectangular quenching trough made of fieldstone blocks with a dark still water surface and iron tongs resting on the rim.'),
    a('anvil_stump', 1, 'hub_prop', '金床', '里・工房の前', (0.8, 0.5, 0.85), 500,
      'A black iron anvil bolted to a wide oak stump, with a smith hammer lying on the stump.'),
    a('firewood_rack', 1, 'hub_prop', '薪棚', '里・宿の横', (2.0, 0.6, 1.5), 700,
      'A firewood rack: a simple timber frame with a small shingled cover, tightly stacked split logs inside.'),

    a('camp_tent', 1, 'camp', '野営地の天幕', 'どの狩場の野営地にも', (4.2, 3.2, 2.6), 3000,
      'A ridge tent of undyed canvas on a timber frame with rope guys and wooden pegs, the front flaps tied open, a lantern hanging on the front post.',
      art=[(E / 'props/ref_village_tent_v1.png', 'single')]),
    a('supply_box', 1, 'camp', '支給箱', '野営地。支給品を受け取る箱', (1.3, 0.8, 0.8), 600,
      'A sturdy wooden supply chest with bronze bands, a curved lid and a wide blue-grey cloth strap across it.'),
    a('delivery_box', 1, 'camp', '納品箱', '野営地。採った品を納める箱', (1.3, 0.8, 0.9), 600,
      'A sturdy open-topped wooden delivery crate with bronze bands and a dull red cloth strap, a short pole with a small plain red pennant fixed to one corner.'),
    a('campfire', 1, 'camp', '焚き火', '野営地', (1.4, 1.4, 1.3), 700,
      'A campfire place without flames: a ring of fieldstones with charred logs, and an iron cooking pot hanging from a three-legged wooden tripod.'),
    a('camp_bedroll', 1, 'camp', '寝床', '野営地の天幕の中', (2.0, 0.9, 0.3), 400,
      'A hunter bedroll: a thick straw-filled canvas mattress with a rolled wool blanket and a leather pack as a pillow.'),

    a('ore_bronze', 1, 'node', '採掘点・青銅色の晶脈', '風礫盆地の採掘点', (1.9, 1.3, 0.7), 900,
      'A low grey-brown rock outcrop split by a bright amber-bronze crystal vein, with a few small bronze crystals at one end.',
      art=[(E / 'props/ref_fureki_prop_ore_v1.png', 'single')], nature=True),
    a('herb_broadleaf', 1, 'node', '採集点・薬草', '風礫盆地の採集点', (0.9, 0.9, 0.7), 900,
      'A knee-high medicinal herb: a rosette of large grey-green veined leaves around three stems of pale closed buds.',
      art=[(E / 'props/ref_fureki_prop_herb_v1.png', 'single')], nature=True),
    a('bone_pile_small', 1, 'node', '骨の採取点（小）', 'どの狩場にも', (1.2, 1.0, 0.5), 800,
      'A small weathered pile of large animal bones: several ribs, two long bones and one jawbone half sunk in dry earth.', nature=True),
    a('bug_log', 1, 'node', '虫の採取点・朽ち木', 'どの狩場にも', (1.6, 0.6, 0.6), 800,
      'A short rotting log lying on its side with bore holes, peeling bark, moss and a few shelf fungi.', nature=True),
    a('fishing_stake', 1, 'node', '釣り場の目印', '釣りのできる池のふち', (1.0, 0.8, 1.2), 600,
      'A fishing spot marker: a clump of thick marsh reeds with a wooden stake driven in beside it, a cork float and a small wicker creel hanging on the stake.', nature=True),

    rock(1, 1), rock(5, 1), rock(9, 1), rock(13, 1), rock(17, 1), rock(20, 1),
    a('stones_cluster', 1, 'nature', '小石のかたまり', '草地に散らす', (0.9, 0.6, 0.35), 300,
      'A small cluster of four grey angular stones of different sizes resting together.', art=[(E / 'sprite_props_basin_v1.png', 'grid0')], nature=True),
    a('dry_shrub', 1, 'nature', '低い茂み', '草地に散らす', (1.2, 1.0, 0.7), 1200,
      'A low dense shrub with small grey-green leaves on stiff woody twigs.', art=[(E / 'sprite_props_basin_v1.png', 'grid1')], nature=True),
    a('bronze_crystal_rock', 1, 'nature', '青銅色の晶の岩', '晶脈のある狩場', (0.9, 0.7, 0.6), 500,
      'A small brown rock with blocky bronze-colored crystal faces and thin amber cracks.', art=[(E / 'sprite_props_basin_v1.png', 'grid2')], nature=True),
    a('dead_branch', 1, 'nature', '枯れ枝', '地面に散らす', (1.3, 0.6, 0.35), 300,
      'A fallen dead branch with a broken end and a few short side twigs, grey bark.', art=[(E / 'sprite_props_basin_v1.png', 'grid3')], nature=True),
    a('broadleaf_tree', 1, 'nature', '広葉樹', '崖の向こうの森と、里のまわり', (6.0, 6.0, 9.0), 5000,
      'A mature broadleaf mountain tree with a thick trunk, a few big branches and a full rounded crown of dense dull green foliage shown as solid leafy clumps.', res=1536, nature=True),
    a('conifer_tree', 1, 'nature', '針葉樹', '崖の向こうの森と、里のまわり', (4.0, 4.0, 11.0), 4000,
      'A tall mountain conifer with a straight trunk and five heavy tiers of dark blue-green drooping boughs shown as solid masses.', res=1536, nature=True),

    a('bind_trap', 1, 'tool', '拘束罠（置いた姿）', '狩りの道具。地面に置く', (1.4, 1.4, 0.3), 700,
      'A hunting snare trap set on the ground: a round bronze base plate with four folded iron jaws and a coiled hemp rope net around it.'),

    # ================= 第 2 便 =================
    a('hub_board_r2', 2, 'hub_bld', '西の依頼所（中級）', '里・広場の西', (3.6, 1.6, 3.4), 4000,
      'A roofed quest counter: a wide wooden notice board with blank parchments under a shingled lean-to roof, a writing shelf in front, a small bronze bell and a rack of scroll boxes.'),
    a('hub_board_r3', 2, 'hub_bld', '東の調査所（上級）', '里・広場の東', (4.2, 3.0, 3.6), 6000,
      'A survey office booth: open-front timber hut with a slate roof, a large map table, racks of rolled maps, and a brass surveying instrument on a wooden tripod.', res=1536),
    a('hub_board_r4', 2, 'hub_bld', '帰路の詰所（極級）', '里・広場の北', (4.5, 3.2, 4.2), 7000,
      'A mountain pass guard post: low fieldstone base, heavy dark timber upper wall, slate roof, an iron-banded blank notice board on the front and a big signal lantern on the corner.', res=1536),
    a('hub_dining', 2, 'hub_bld', '山里の食事処', '里・広場', (6.0, 4.5, 4.0), 9000,
      'An open-front village eatery: timber posts and slate roof, a stone cooking hearth with an iron pot, a plank counter, two benches and a cream canvas awning.', res=1536),
    a('hub_bath', 2, 'hub_bld', '水音の湯', '里・水音の庭', (6.0, 5.0, 3.8), 8000,
      'A small hot-spring bathhouse: a timber changing hut with slate roof beside a round fieldstone-rimmed pool, a wooden water spout and a stack of wooden buckets.', res=1536),
    a('hub_trade', 2, 'hub_bld', '山越えの交易所', '里・水音の庭', (5.0, 3.6, 3.6), 7000,
      'A trading post stall: canvas roof on timber posts, a counter with a bronze balance scale, pack saddles, bundled furs and roped crates stacked at the side.', res=1536),
    a('hub_mix', 2, 'hub_bld', '炉の調合工房', '里・炉の段', (4.5, 3.5, 3.6), 7000,
      'A small apothecary workshop hut: timber frame, slate roof, an open front bench with a stone mortar, clay jars, bundles of dried herbs hanging from a rail and a small clay furnace.', res=1536),
    a('hub_research', 2, 'hub_bld', '灯見の研究所', '里・灯見の台', (5.5, 4.5, 4.4), 8000,
      'A field research hut: timber walls on a stone base, slate roof with a small skylight, shelves of bones and specimen jars under the eave, a slanted drawing desk by the door.', res=1536),
    a('hub_expedition', 2, 'hub_bld', '探索隊の詰所', '里・水音の庭', (5.0, 4.0, 3.4), 7000,
      'An expedition station: a canvas-walled timber hut with stacked backpacks, coiled ropes, climbing poles in a rack and a blank route board on an easel.', res=1536),
    a('hub_farm_hut', 2, 'hub_bld', '農場の管理小屋', '里・暮らしの段', (3.0, 2.6, 3.0), 4000,
      'A tiny farm tool hut with plank walls and a shingled roof, hoes and a rake leaning by the door, seed sacks and a watering bucket.'),
    a('hub_gallery', 2, 'hub_bld', '狩人の展示室', '里・暮らしの段', (4.5, 3.5, 3.8), 6000,
      'A small open display pavilion: timber posts and slate roof over three empty wooden trophy stands and one empty armor stand.', res=1536),
    a('hub_mine_entrance', 2, 'hub_bld', '坑道の入口', '里・炉の段', (4.0, 3.0, 3.6), 6000,
      'A mine adit entrance set into a rough rock face: heavy timber portal frame, dark tunnel mouth, short wooden rail track coming out, a lantern on the frame.', res=1536),
    a('hub_pond_gate', 2, 'hub_bld', '養魚池の入口', '里・水音の庭', (3.2, 1.0, 3.2), 3000,
      'A simple timber gateway to a fish pond: two posts and a shingled crossbeam, a landing net and a wicker fish basket hanging on one post.'),
    a('hub_ranch_barn', 2, 'hub_bld', '畜産場の小屋', '里・暮らしの段', (6.0, 4.5, 4.6), 8000,
      'A small livestock barn: plank walls on a stone base, slate roof, a half door, a hay loft opening with a pulley beam, a water trough at the side.', res=1536),

    a('wash_basin', 2, 'hub_prop', '洗い場', '里・水音の庭', (2.4, 1.4, 0.9), 600,
      'A communal washing place: a long fieldstone basin with a wooden spout, a washboard and two wooden tubs on the rim.'),
    a('laundry_poles', 2, 'hub_prop', '物干し', '里・暮らしの段', (3.0, 0.6, 2.0), 700,
      'A laundry rack: two forked wooden posts carrying a thick pole with three plain cloths in cream, dull green and faded blue hanging stiffly.'),
    a('survey_desk', 2, 'hub_prop', '調査の机', '里・灯見の台', (1.8, 0.9, 1.1), 700,
      'An outdoor survey desk: a slanted plank table with a blank map held by stone weights, a brass compass, rolled maps in a box beside it.'),
    a('crop_plant', 2, 'hub_prop', '畑の作物', '里・段々農場（並べて畑にする）', (0.5, 0.5, 0.4), 400,
      'One leafy root-vegetable plant growing from a small mound of dark soil, broad dull green leaves.', nature=True),
    a('bean_poles', 2, 'hub_prop', '豆の支柱', '里・段々農場', (1.2, 1.2, 1.9), 700,
      'A cone of four tied wooden poles covered with a thick climbing bean plant, shown as solid leafy masses.', nature=True),
    a('fence_section', 2, 'hub_prop', '柵（1 区画 2m）', '里と野営地。つなげて使う', (2.0, 0.2, 1.1), 300,
      'One straight section of rustic timber fence: two thick posts and two horizontal split rails, seen from the front at a slight angle.'),
    a('barrel', 2, 'hub_prop', '樽', '里の各所', (0.7, 0.7, 0.95), 400,
      'An oak barrel with three dull bronze hoops and a wooden lid.'),
    a('sacks_pile', 2, 'hub_prop', '麻袋の山', '里の各所', (1.2, 0.9, 0.7), 500,
      'A pile of four full hemp sacks tied with rope, one leaning on the others.'),
    a('weapon_rack', 2, 'hub_prop', '武器立て', '里・稽古場と工房', (1.8, 0.6, 1.8), 700,
      'An empty wooden weapon rack with two notched crossbars and bronze brackets, standing on two wide feet.'),
    a('training_dummy', 2, 'hub_prop', '稽古の的', '里・稽古場', (0.9, 0.5, 1.9), 800,
      'A training dummy: a thick wooden post with a straw-wrapped body, a crossbar for arms bound with rope and a dented round wooden shield.'),
    a('bench', 2, 'hub_prop', '長椅子', '里の各所', (1.6, 0.4, 0.5), 200,
      'A simple heavy plank bench on two solid log legs.'),
    a('water_trough', 2, 'hub_prop', '水桶（飼葉桶）', '里・畜産場', (1.6, 0.5, 0.5), 300,
      'A livestock water trough carved from half a log, set on two short log supports, with a dark still water surface.'),
    a('hay_bale', 2, 'hub_prop', '干し草の束', '里・畜産場', (1.0, 0.6, 0.6), 300,
      'A rectangular bale of pale hay bound with two hemp ropes.'),
    a('chicken_coop', 2, 'hub_prop', '鶏小屋', '里・畜産場', (1.6, 1.2, 1.5), 900,
      'A small raised chicken coop on four legs with plank walls, a shingled roof, a round door hole and a short ramp.'),
    a('fish_drying_rack', 2, 'hub_prop', '魚の干し棚', '里・養魚池', (2.0, 0.6, 1.8), 800,
      'A fish drying rack: a timber frame with three poles carrying rows of split dried fish, shown as thick flat shapes.'),
    a('pier', 2, 'hub_prop', '木桟橋', '里・養魚池', (6.0, 1.6, 1.2), 1200,
      'A short wooden fishing pier: plank deck on six round posts with one mooring post wrapped in rope.'),
    a('fish_cage', 2, 'hub_prop', '養魚いけす', '里・養魚池', (2.0, 2.0, 1.0), 800,
      'A square floating fish pen: a timber frame with thick woven wicker sides and a hinged plank lid.'),
    a('mine_cart', 2, 'hub_prop', '鉱山の手押し車', '里・坑道', (1.5, 0.9, 1.0), 1200,
      'A small wooden mine cart with iron bands and four iron wheels, half filled with grey ore rocks.'),
    a('mine_support', 2, 'hub_prop', '坑道の支え木', '里・坑道（並べて使う）', (2.6, 0.4, 2.4), 300,
      'One mine tunnel support frame: two thick upright timbers and a heavy crossbeam with wooden wedges, seen from the front at a slight angle.'),
    a('hanging_lantern', 2, 'hub_prop', '吊り灯籠', '里の軒先・坑道', (0.3, 0.3, 0.5), 300,
      'A bronze-framed hanging lantern with four horn panes, a ring handle and a short chain of three thick links.'),
    a('room_bed', 2, 'hub_prop', '自室の寝台', '里・自室', (2.1, 1.1, 0.9), 600,
      'A sturdy timber bed with a carved headboard, a thick straw mattress, a folded wool blanket in dull green and a fur throw.'),
    a('room_desk', 2, 'hub_prop', '自室の机', '里・自室', (1.5, 0.7, 0.8), 500,
      'A heavy plank writing desk with one drawer and a three-legged stool, a blank book and an unlit candle holder on top.'),
    a('room_chest', 2, 'hub_prop', '自室の箱', '里・自室', (1.3, 0.65, 0.7), 500,
      'A wide storage chest of dark timber with bronze bands, a curved lid and a big bronze latch.'),
    a('room_rack', 2, 'hub_prop', '自室の装備掛け', '里・自室', (1.0, 0.6, 1.8), 600,
      'An empty wooden armor stand: a cross-shaped post on a round base with a rounded head block and shoulder bar.'),
    a('room_lamp', 2, 'hub_prop', '自室の灯', '里・自室', (0.4, 0.4, 1.5), 300,
      'A floor lamp: a turned wooden pole on a round base carrying a bronze lantern with horn panes.'),

    a('calm_orb', 2, 'tool', '鎮静玉', '狩りの道具。投げる玉', (0.14, 0.14, 0.14), 200,
      'A fist-sized throwing orb of dull blue-green fired clay wrapped in a cross of hemp cord with a short fuse cord.'),
    a('marker_orb', 2, 'tool', '標識玉', '狩りの道具。投げる玉', (0.14, 0.14, 0.14), 200,
      'A fist-sized throwing orb of dull pink fired clay wrapped in a cross of hemp cord with a wax seal.'),
    a('heal_tonic', 2, 'tool', '回復液の瓶', '狩りの道具', (0.1, 0.1, 0.2), 200,
      'A small squat flask of dark green glazed clay with a cork stopper tied down with cord and a leather neck loop.'),
    a('whetstone', 2, 'tool', '研磨石', '狩りの道具', (0.2, 0.08, 0.05), 150,
      'A rectangular grey whetstone, worn hollow in the middle, with a leather wrist loop through one end.'),
    a('coating_bottle', 2, 'tool', '弓のビン', '狩りの道具。環弓に付ける', (0.07, 0.07, 0.16), 200,
      'A narrow horn vial with a bronze cap and a bronze clip on its side.'),
    a('pickaxe', 2, 'tool', 'つるはし', '採掘の道具', (0.6, 0.08, 0.9), 300,
      'A hunter pickaxe: a short ash handle with leather grip wrap and a double-pointed dark iron head.'),
    a('bug_net', 2, 'tool', '虫網', '虫取りの道具', (0.4, 0.4, 1.3), 300,
      'An insect net: a wooden handle with a round bentwood hoop and a deep bag of coarse cream netting shown as a solid soft shape.'),
    a('fishing_rod', 2, 'tool', '釣り竿', '釣りの道具', (0.1, 0.1, 2.2), 250,
      'A sturdy fishing rod of jointed dark cane with bronze ferrules, a cork grip and a small wooden reel, shown straight and upright.'),
    a('carving_knife', 2, 'tool', '剥ぎ取りの小刀', '剥ぎ取りの道具', (0.06, 0.03, 0.32), 200,
      'A short broad carving knife with a dark iron blade, a bronze guard and an antler handle wrapped in cord.'),

    # ================= 第 3 便 =================
    *[rock(n, 3) for n in (2, 3, 4, 6, 7, 8, 10, 11, 12, 14, 15, 16, 18, 19)],
    a('dead_tree', 3, 'nature', '枯れ木', '岩の多い狩場', (3.5, 3.0, 6.0), 2500,
      'A dead standing tree with a pale grey trunk, a split top and five thick bare branches, no leaves.', nature=True),
    a('twisted_tree', 3, 'nature', 'ねじれた低木', '風礫盆地の高い所', (4.0, 3.0, 3.5), 3000,
      'A low wind-bent mountain tree with a twisted trunk leaning to one side and a flat crown of dull green foliage shown as solid clumps.', nature=True),
    a('fallen_log', 3, 'nature', '倒木', '森と湿原', (4.0, 0.9, 0.9), 900,
      'A large fallen tree trunk lying on its side with broken root stubs at one end, moss on top and peeling bark.', nature=True),
    a('stump', 3, 'nature', '切り株', '森と里のまわり', (1.0, 1.0, 0.6), 500,
      'A wide old tree stump with spreading roots, a jagged broken top and moss on one side.', nature=True),
    a('fern_clump', 3, 'nature', 'シダの株', '森と湿原', (1.0, 1.0, 0.7), 900,
      'A clump of broad fern fronds arching outward from the center, dull green, shown as thick leaf shapes.', nature=True),
    a('monster_nest', 3, 'nature', '大型の巣', '巣のエリア', (6.0, 6.0, 1.0), 2500,
      'A large ground nest of a big beast: a wide shallow ring of piled broken branches, dry grass and a few big bones, with a trampled hollow in the middle.', nature=True),
    a('skull_remains', 3, 'nature', '大きな頭骨', '巣と荒れ地', (1.8, 1.2, 1.0), 1200,
      'A weathered skull of a large horned beast lying on its side, one horn broken, cracks and dry moss on the bone.', nature=True),
    a('bone_pile_large', 3, 'node', '骨の採取点（大）', '巣と荒れ地', (2.6, 1.6, 1.3), 1500,
      'A weathered ribcage of a large beast: a curved row of thick ribs rising from a spine half buried in dry earth.', nature=True),

    a('ore_iron', 3, 'node', '採掘点・鉄', '岩の多い狩場', (1.8, 1.3, 0.9), 900,
      'A dark grey rock outcrop with rusty brown streaks and blocks of dull blue-grey iron ore showing in its cracks.', nature=True),
    a('ore_copper', 3, 'node', '採掘点・銅', '銅苔段丘', (1.8, 1.3, 0.9), 900,
      'A mossy rock outcrop with thick bands of copper-colored ore and patches of green verdigris.', nature=True),
    a('crystal_amber', 3, 'node', '採掘点・琥珀色の晶', '晶脈のある狩場', (1.4, 1.2, 1.3), 1000,
      'A cluster of thick opaque amber-colored crystal columns growing from a brown rock base.', nature=True),
    a('ice_crystal', 3, 'node', '採掘点・氷晶', '白霧氷谷', (1.4, 1.2, 1.4), 1000,
      'A cluster of thick opaque pale blue ice crystal spikes growing from a snow-covered rock base.', nature=True),
    a('glass_shard_node', 3, 'node', '採掘点・硝子層', '硝砂海岸', (1.6, 1.2, 0.9), 900,
      'A low outcrop of dull dark green volcanic glass in layered slabs with sharp broken edges, pale sand in the gaps, opaque and not shiny.', nature=True),
    a('mushroom_cluster', 3, 'node', '採集点・きのこ', '森と湿原', (0.8, 0.7, 0.5), 700,
      'A cluster of seven thick-stemmed mushrooms with dull ochre caps growing from a patch of moss.', nature=True),
    a('berry_bush', 3, 'node', '採集点・実のなる茂み', 'どの狩場にも', (1.2, 1.0, 0.9), 1200,
      'A round bush with dense dull green leaves shown as solid clumps and clusters of dark red berries.', nature=True),
    a('marsh_reed', 3, 'node', '採集点・湿原の葦', '根絡み湿原', (0.9, 0.9, 1.6), 800,
      'A tall clump of thick marsh reeds with brown seed heads rising from a small muddy mound.', nature=True),
    a('frost_flower', 3, 'node', '採集点・霜の花', '白霧氷谷', (0.7, 0.7, 0.5), 700,
      'A low alpine plant with thick silver-grey leaves in a rosette and three pale blue star-shaped flowers, dusted with frost.', nature=True),
    a('flower_shrub', 3, 'node', '虫の採取点・花の茂み', 'どの狩場にも', (1.2, 1.0, 1.0), 1200,
      'A flowering shrub with dense dull green foliage shown as solid clumps and many small pale yellow blossoms.', nature=True),

    a('wind_pillar', 3, 'region', '風礫盆地・風で削れた岩の柱', '風礫盆地', (3.0, 2.6, 7.0), 2500,
      'A tall wind-carved rock pillar of layered grey-brown stone, narrower at the base than at the top, with thin bronze-colored veins.', res=1536, nature=True),
    a('ice_pillar', 3, 'region', '白霧氷谷・氷の柱', '白霧氷谷', (2.2, 2.0, 5.0), 2000,
      'A thick column of opaque pale blue ice with a snow cap and a wide frozen base, ridged surface.', res=1536, nature=True),
    a('snow_boulder', 3, 'region', '白霧氷谷・雪をかぶった岩', '白霧氷谷', (2.4, 2.0, 1.6), 900,
      'A dark grey boulder with a thick cap of snow and short blunt icicles under its overhang.', nature=True),
    a('frozen_tree', 3, 'region', '白霧氷谷・凍った枯れ木', '白霧氷谷', (3.0, 2.6, 5.5), 2500,
      'A dead tree coated in frost and rime: pale trunk, five thick bare branches with snow lying on them.', nature=True),
    a('ice_slab', 3, 'region', '白霧氷谷・割れた氷板', '白霧氷谷', (2.6, 1.8, 0.9), 700,
      'A tilted slab of thick opaque blue-white ice, broken at the edges, resting on smaller ice blocks.', nature=True),
    a('swamp_tree', 3, 'region', '根絡み湿原・板根の木', '根絡み湿原', (6.0, 6.0, 9.0), 5000,
      'A swamp tree with huge buttress roots spreading from a thick trunk, a low wide crown of dark foliage shown as solid clumps, thick hanging moss.', res=1536, nature=True),
    a('root_arch', 3, 'region', '根絡み湿原・根のアーチ', '根絡み湿原', (5.0, 2.0, 3.0), 2500,
      'An arch formed by two giant intertwined tree roots rising from mud and joining at the top, moss on the upper side, wide enough to walk under.', nature=True),
    a('mossy_stump', 3, 'region', '根絡み湿原・苔むした大株', '根絡み湿原', (2.2, 2.0, 1.4), 1200,
      'A huge rotten tree stump covered in thick moss with hollow sides and thick roots gripping the ground.', nature=True),
    a('giant_trunk', 3, 'region', '霧灯樹海・大樹の幹（根元）', '霧灯樹海', (6.0, 6.0, 9.0), 4000,
      'The lower part of a giant ancient tree: a massive ridged trunk nine meters tall with flaring roots, cut off flat at the top, dark bark with moss and pale lichen.', res=1536, nature=True),
    a('lantern_plant', 3, 'region', '霧灯樹海・灯の実の草', '霧灯樹海', (0.8, 0.8, 1.4), 900,
      'A forest plant with one thick curved stem, broad dark leaves and three hanging pale yellow lantern-shaped seed pods, opaque.', nature=True),
    a('giant_root', 3, 'region', '霧灯樹海・地を這う大根', '霧灯樹海', (7.0, 1.6, 1.4), 1500,
      'A long thick tree root snaking across the ground, half buried at both ends, dark bark with moss on top.', nature=True),
    a('shelf_fungus_log', 3, 'region', '霧灯樹海・棚きのこの倒木', '霧灯樹海', (3.5, 1.0, 1.3), 1200,
      'A fallen forest log covered with rows of large pale shelf fungi and thick moss.', nature=True),
    a('glass_slab', 3, 'region', '硝砂海岸・硝子の板岩', '硝砂海岸', (3.0, 2.0, 1.6), 900,
      'A tilted slab of dull dark green volcanic glass with conchoidal broken edges, wind-polished on top, opaque and not shiny, standing in pale sand.', nature=True),
    a('sea_stack', 3, 'region', '硝砂海岸・海食の岩柱', '硝砂海岸', (4.0, 3.5, 8.0), 2500,
      'A sea stack: a tall pale grey rock tower undercut at the base, with horizontal erosion ledges and dried seaweed marks.', res=1536, nature=True),
    a('driftwood', 3, 'region', '硝砂海岸・流木', '硝砂海岸', (3.0, 1.0, 0.8), 600,
      'A bleached silver-grey driftwood trunk with smooth worn branch stubs.', nature=True),
    a('shell_cluster', 3, 'region', '硝砂海岸・貝のかたまり', '硝砂海岸', (0.9, 0.7, 0.4), 600,
      'A cluster of large thick spiral and fan shells in pale cream and dull pink, half set in sand.', nature=True),
    a('copper_rock', 3, 'region', '銅苔段丘・銅脈の苔岩', '銅苔段丘', (2.6, 2.0, 1.5), 1000,
      'A stepped terrace rock covered in thick moss on top, with bands of copper-colored ore and green verdigris on its broken faces.', nature=True),
    a('moss_mound', 3, 'region', '銅苔段丘・苔の丘', '銅苔段丘', (1.8, 1.5, 0.6), 500,
      'A low rounded mound of thick deep green moss over stones, with a few small ferns.', nature=True),
    a('spring_basin', 3, 'region', '銅苔段丘・湧水の石', '銅苔段丘', (1.8, 1.5, 0.7), 700,
      'A natural spring stone: a mossy rock with a shallow bowl holding dark still water and copper-green stains where the water runs over the rim.', nature=True),
]


def prompt_of(e):
    return f"{e['desc']} {NATURE if e['nature'] else STYLE} {SHOT}"


# ---------- 絵の切り出し ----------
def mask_of(im: Image.Image):
    """物の所（True）と、背景の色"""
    if im.mode == 'RGBA' and np.asarray(im)[..., 3].min() < 200:
        return np.asarray(im)[..., 3] > 24, (255, 255, 255)
    rgb = np.asarray(im.convert('RGB')).astype(np.int16)
    edge = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]])
    bg = np.median(edge, axis=0)
    return np.abs(rgb - bg).max(axis=2) > 16, tuple(int(v) for v in bg)


def runs(on, gap):
    """True の続く区間（gap より短い切れ目は、つなぐ）"""
    out, start, last = [], None, None
    for i, v in enumerate(on):
        if v:
            if start is None:
                start = i
            elif i - last > gap:
                out.append((start, last + 1))
                start = i
            last = i
    if start is not None:
        out.append((start, last + 1))
    return out


def square(im: Image.Image, mask, box, bg):
    """box（x0, y0, x1, y1）の物を、余白を付けて正方形へ。長い辺が 1024 以上になるように広げる"""
    x0, y0, x1, y1 = box
    rgb = Image.new('RGB', im.size, bg)
    if im.mode == 'RGBA':
        rgb.paste(im, mask=im.split()[3])
    else:
        rgb.paste(im.convert('RGB'))
    piece = rgb.crop(box)
    side = int(max(x1 - x0, y1 - y0) / 0.78)
    canvas = Image.new('RGB', (side, side), bg)
    canvas.paste(piece, ((side - (x1 - x0)) // 2, (side - (y1 - y0)) // 2))
    if side < 1024:
        canvas = canvas.resize((1024, 1024), Image.LANCZOS)
    elif side > 2048:
        canvas = canvas.resize((2048, 2048), Image.LANCZOS)
    return canvas


def bbox(mask, x0=0, x1=None):
    sub = mask[:, x0:x1]
    ys = np.where(sub.sum(axis=1) > 2)[0]
    xs = np.where(sub.sum(axis=0) > 2)[0]
    return (x0 + int(xs[0]), int(ys[0]), x0 + int(xs[-1]) + 1, int(ys[-1]) + 1)


def cut(src: Path, kind: str):
    """[(枠の名前, 絵)]"""
    im = Image.open(src)
    mask, bg = mask_of(im)
    if kind == 'single':
        return [('1_front', square(im, mask, bbox(mask), bg))]
    if kind == 'pair':  # 1 枚に、正面（左）と右側面（右）
        cols = [r for r in runs(mask.sum(axis=0) > 2, 24) if r[1] - r[0] > 12]
        assert len(cols) == 2, (src.name, cols)
        return [(n, square(im, mask, bbox(mask, c0, c1), bg)) for n, (c0, c1) in zip(('1_front', '4_right'), cols)]
    if kind.startswith('grid'):  # 2 × 2 に 4 つ
        k = int(kind[4:])
        w, h = im.size
        gx, gy = (k % 2) * w // 2, (k // 2) * h // 2
        part = np.zeros_like(mask)
        part[gy:gy + h // 2, gx:gx + w // 2] = mask[gy:gy + h // 2, gx:gx + w // 2]
        return [('1_front', square(im, part, bbox(part), bg))]
    if kind == 'rock':  # 3 つのマス: 正面・右側面・平面（平面は、Hi3D の枠が無いので、入れない）
        cell = im.size[0] // 3
        return [(n, square(im, mask, bbox(mask, i * cell, (i + 1) * cell), bg)) for i, n in ((0, '1_front'), (1, '4_right'))]
    raise ValueError(kind)


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    (PAGE / 'img').mkdir(parents=True)
    ids = [e['id'] for e in CATALOG]
    assert len(ids) == len(set(ids)), [i for i in ids if ids.count(i) > 1]
    measure = {r['file'].split('/')[-1]: r for r in json.loads((ART / 'env/request10_v1.measure.json').read_text())['rocks']}
    rows = []
    for e in CATALOG:
        if e['id'].startswith('rock_r'):
            w, d, h = measure[f"{e['id']}_v1.png"]['normalized']
            e['size'] = (round(w, 2), round(d, 2), round(h, 2))
        folder = PACK / f"{e['batch']}_{e['group']}" / e['id']
        folder.mkdir(parents=True)
        prompt = prompt_of(e)
        (folder / 'prompt.txt').write_text(prompt + '\n')
        images = []
        for src, kind in e['art']:
            for slot, im in cut(src, kind):
                im.save(folder / f'{slot}.jpg', quality=94, subsampling=0)
                thumb = im.copy()
                thumb.thumbnail((360, 360))
                name = f"{e['id']}_{slot}.jpg"
                thumb.save(PAGE / 'img' / name, quality=80)
                images.append(dict(slot=slot, src=f'img/{name}'))
        rows.append(dict(id=e['id'], batch=e['batch'], group=e['group'], jp=e['jp'], use=e['use'], size=list(e['size']), tris=e['tris'], res=e['res'],
                         prompt=prompt, images=images, note=e['note']))
    # ---- ページ用のデータ（1 行 1 件）----
    (PAGE / 'assets.json').write_text('[\n' + ',\n'.join(json.dumps(r, ensure_ascii=False) for r in rows) + '\n]\n')
    shutil.copy(ROOT / 'tools/hi3d-env-page.html', PAGE / 'index.html')
    # ---- 一覧（リポジトリの文書）----
    md = ['# Hi3D で作る素材の一覧（里・野営地・狩場の物）', '',
          '`tools/hi3d-env.py` の出力（手で編集しない。直す時は、その道具の表 `CATALOG`）。v0.95.0。docs/spec.md の 38.3。', '',
          '- **作り方**: 絵のある物は、その絵を Hi3D の「Image to 3D」へ（`1_front` と `4_right` がある物は「Multi-view」の Front と Right へ）。',
          '  絵の無い物は、下のプロンプトを Hi3D の「文から絵」へ貼って、出た絵から 3D にする。',
          '- **Hi3D の設定**: 解像度 1024（表の「解像度」が 1536 の物だけ 1536）・テクスチャあり・面数は最小（100,000）・形式 GLB。',
          '- **届け方**: ファイル名を、表の ID にする（例 `hub_workshop.glb`）。このチャットへ添付するか、リポジトリの `hi3d-inbox/` へ置く。',
          '- 大きさ（幅 × 奥行 × 高さ m）と三角形の数は、ゲームへ入れる時に Claude が合わせる目安（Hi3D の側では気にしなくてよい）。', '']
    for b, bt in BATCHES.items():
        md += [f'## {bt}', '']
        for g, gt in GROUPS.items():
            part = [r for r in rows if r['batch'] == b and r['group'] == g]
            if not part:
                continue
            md += [f'### {gt}（{len(part)}）', '', '| ID | 名前 | 使う所 | 大きさ m | 三角形 | 解像度 | 元の絵 |', '| --- | --- | --- | --- | --- | --- | --- |']
            for r in part:
                md.append(f"| `{r['id']}` | {r['jp']} | {r['use']} | {' × '.join(str(v) for v in r['size'])} | {r['tris']:,} | {r['res']} | {'あり（' + '・'.join(i['slot'] for i in r['images']) + '）' if r['images'] else '—'} |")
            md.append('')
    md += ['## プロンプト（全部）', '', '共通の文（様式・撮り方）は、どのプロンプトにも入っている。物を足す時は、道具の表に 1 行足す。', '']
    for r in rows:
        md += [f"**`{r['id']}`** {r['jp']}", '', '```', r['prompt'], '```', '']
    (ROOT / 'docs/hi3d-assets.md').write_text('\n'.join(md))
    # ---- ZIP（絵と、プロンプト）----
    (PACK / 'README.txt').write_text(README.format(n=len(rows), art=sum(1 for r in rows if r['images'])), encoding='utf-8')
    (PACK / 'prompts.txt').write_text('\n\n'.join(f"[{r['id']}] {r['jp']}\n{r['prompt']}" for r in rows) + '\n', encoding='utf-8')
    z = OUT / 'hi3d_env_images.zip'
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_STORED) as zf:
        zf.write(PACK / 'README.txt', 'hi3d_env/README.txt')
        zf.write(PACK / 'prompts.txt', 'hi3d_env/prompts.txt')
        for f in sorted(PACK.rglob('*.jpg')):
            zf.write(f, f'hi3d_env/{f.relative_to(PACK)}')
    count = {b: sum(1 for r in rows if r['batch'] == b) for b in BATCHES}
    print('件数', len(rows), count, '絵あり', sum(1 for r in rows if r['images']), '絵', sum(len(r['images']) for r in rows))
    print(z.name, round(z.stat().st_size / 1e6, 1), 'MB', 'page', round(sum(f.stat().st_size for f in PAGE.rglob('*') if f.is_file()) / 1e6, 2), 'MB')


README = """Hi3D で作る素材（里・野営地・狩場の物）— 霧境の狩人 VEILBOUND HUNTERS（tools/hi3d-env.py が作る）

全部で {n} 件。このうち {art} 件は、元の絵があります（このフォルダの 1_front.jpg など）。

■ 作り方
  絵がある物: その絵を Hi3D の「Image to 3D」へ。1_front と 4_right の 2 枚がある物は「Multi-view to 3D」の Front と Right へ。
  絵が無い物: prompts.txt（または、物ごとの prompt.txt）の文を、Hi3D の「文から絵」へ貼り、出た絵から 3D にします。
  絵がある物にも、プロンプトを付けてあります（絵を作り直したい時用）。

■ Hi3D の設定
  解像度 1024（建物と大きな木は 1536）・テクスチャあり・面数は最小（100,000）・形式 GLB。

■ 届け方
  ファイル名を、フォルダの名前（ID）にしてください（例 hub_workshop.glb）。チャットへ添付するか、リポジトリの hi3d-inbox/ へ。

■ フォルダ
  1_… = 第 1 便（いま里と野営地に建っている物と、どの狩場でも使う物）
  2_… = 第 2 便（里の施設と暮らしの小物・道具）
  3_… = 第 3 便（狩場ごとの岩・木・採取点）
"""

if __name__ == '__main__':
    main()
