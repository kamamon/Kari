"""渦鰭竜アルドイド（海戦の 1 体目。v0.114.0。D-223。Kari（Claude））の素材と系列の装備を作る（npm run aldoid:data）。

  → public/data/items_aldoid.json（素材 6）
  → public/data/equipment_aldoid.json（武器 11・防具 5・レシピ 16）
  → public/data/shop.json の買い取りの、渦鰭竜の素材の行
  どちらも手で編集しない。値と名前は、ここの表。

海戦の報酬は剥ぎ取りではなく、終わった時の報酬（public/data/naval.json）。
装備の強さは「中級の中盤」（利用者の指示）: いまの中級の系列（グラボッグ 98・グラバンツ 104 など。断岳剣で 86〜104）の
真ん中より少し上 = 断岳剣 100・防御 22。属性は水 27。会心 5。中級の 1 段だけ（工房で作る。強化の先はまだ無い）。
防具は、水に強く、雷に弱い（アルドイドの弱点 = 雷）。技能は、属性調律 = 頭・腕、個別属性耐性（水）= 胴・腰、息継ぎ = 脚。
武器の形は、系統の最初の武器の形を使う（専用の形は無い）。
"""
import json
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
FAMILIES = ['heavy_blade', 'guard_blade', 'twin_blades', 'long_blade', 'war_maul', 'long_lance', 'ring_bow', 'hunting_horn', 'gunlance', 'light_bowgun', 'heavy_bowgun']
ATTACK = [100, 97, 95, 99, 101, 100, 97, 100, 100, 96, 102]
WATER = 27
WEAPON_NAMES = ['渦鰭断剣', '渦鰭護刃', '双渦牙', '渦潮流刀', '渦甲砕槌', '渦牙尖槍', '渦鰭環弓', '潮鳴響笛', '渦甲銃槍', '渦鰭軽弩', '渦甲重弩']
SECOND = dict(heavy_blade='fang', guard_blade='shell', twin_blades='fang', long_blade='fin', war_maul='shell', long_lance='fang',
              ring_bow='fin', hunting_horn='tail', gunlance='shell', light_bowgun='fin', heavy_bowgun='tail')
SLOTS = ['head', 'chest', 'arms', 'waist', 'legs']
ARMOR_NAMES = ['渦鰭兜', '渦甲胴', '渦甲篭手', '渦鰭腰巻', '渦鰭脚甲']
RESIST = {'water': 3, 'thunder': -3, 'fire': 1}
SKILL = dict(head={'id': 'element_tuning', 'points': 1}, chest={'id': 'element_resistance', 'element': 'water', 'points': 1},
             arms={'id': 'element_tuning', 'points': 1}, waist={'id': 'element_resistance', 'element': 'water', 'points': 1},
             legs={'id': 'stamina_recovery', 'points': 1})
ARMOR_MAT = dict(head='fang', chest='shell', arms='shell', waist='fin', legs='tail')
MATERIALS = [
    ('scale', '渦鰭竜の鱗', 3), ('shell', '渦鰭竜の甲殻', 3), ('fin', '渦鰭竜の背鰭', 3),
    ('fang', '渦鰭竜の牙', 3), ('tail', '渦鰭竜の尾鰭', 4), ('pearl', '渦海の宝玉', 5),
]
# 商店の買い取り（public/data/shop.json の sell。ここの行だけを書き換える）
SELL = dict(scale=84, shell=104, fin=110, fang=116, tail=130, pearl=420)


def mat(key, n):
    return {'itemId': f'mat.aldoid.{key}.r2', 'count': n}


items = dict(schemaVersion=1, items=[], materials=[dict(id=f'mat.aldoid.{k}.r2', name=n, rarity=r) for k, n, r in MATERIALS])
weapons, armor, recipes = [], [], []
for i, fam in enumerate(FAMILIES):
    wid = f'weapon.{fam}.aldoid.r2'
    weapons.append(dict(id=wid, name=WEAPON_NAMES[i], family=fam, attack=ATTACK[i], element={'type': 'water', 'value': WATER}, affinity=5,
                        sharpnessModifier=1, assetId=f'model.weapon.{fam}.001', series='series.aldoid', rankId='rank.2'))
    cost = [mat('scale', 4), mat(SECOND[fam], 2), mat('shell', 1) if SECOND[fam] != 'shell' else mat('fin', 1)]
    if fam in ('heavy_blade', 'gunlance', 'heavy_bowgun'): cost.append(mat('pearl', 1))
    recipes.append(dict(id=f'recipe.craft.weapon.aldoid.{fam}.r2', kind='craft', resultWeaponId=wid, cost={'money': 2600, 'items': cost}))
for i, slot in enumerate(SLOTS):
    aid = f'armor.{slot}.aldoid.r2'
    armor.append(dict(id=aid, slot=slot, name=ARMOR_NAMES[i], defense=22, resist=dict(RESIST), skill=dict(SKILL[slot]), series='series.aldoid', rankId='rank.2'))
    recipes.append(dict(id=f'recipe.craft.armor.aldoid.{slot}.r2', kind='armor_craft', resultArmorId=aid,
                        cost={'money': 1500, 'items': [mat('scale', 3), mat(ARMOR_MAT[slot], 2)]}))

(ROOT / 'public/data/items_aldoid.json').write_text(json.dumps(items, ensure_ascii=False, indent=2) + '\n')
(ROOT / 'public/data/equipment_aldoid.json').write_text(json.dumps(dict(schemaVersion=1, weapons=weapons, armor=armor, recipes=recipes), ensure_ascii=False, indent=2) + '\n')
shop_path = ROOT / 'public/data/shop.json'
shop = json.loads(shop_path.read_text())
shop['sell'] = [g for g in shop['sell'] if not g['itemId'].startswith('mat.aldoid.')] + [{'itemId': f'mat.aldoid.{k}.r2', 'price': SELL[k]} for k, _, _ in MATERIALS]
shop_path.write_text(json.dumps(shop, ensure_ascii=False, indent=2) + '\n')
print('aldoid', len(items['materials']), 'materials', len(weapons), 'weapons', len(armor), 'armor', len(recipes), 'recipes')
