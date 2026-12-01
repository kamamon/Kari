"""★4 の大型 = 氷鬚獣ナルヴァーグの系列の装備（武器 22・防具 10・レシピ 32）を作る（npm run narvarg:equipment。Kari（Claude）。v0.113.0）。

  python3 tools/narvarg/gen_equipment.py   → public/data/equipment_narvarg.json（手で編集しない）

形は、霧翼竜・焔殻竜の系列（tools/wyvern/gen_equipment.py）と同じ。ただし、この種は中級（★4）から居るので、級は中級と上級の 2 つ:
中級は工房で作り、上級は中級からの強化。武器の形は系統の最初の形。値は Kari の仮の値（中級・上級の攻撃は、霧翼竜の系列と同じ）。
氷属性。防具は氷と水に強く、火と雷に弱い。技能は 頭 = 個別属性耐性（氷）、胴・腕 = 属性調律（氷）、腰 = 個別属性耐性（氷）、脚 = 息継ぎ。
"""
import json
import sys
from pathlib import Path

P = Path(__file__).parent
ROOT = P.parent.parent
sys.path.insert(0, str(P))
from spec import SP as sp  # noqa: E402

KEY = 'narvarg'
EL = sp['element']
RANKS = (2, 3)
FAMILIES = ['heavy_blade', 'guard_blade', 'twin_blades', 'long_blade', 'war_maul', 'long_lance', 'ring_bow', 'hunting_horn', 'gunlance', 'light_bowgun', 'heavy_bowgun']
ATTACK = {2: [102, 99, 97, 101, 103, 102, 99, 102, 102, 98, 104], 3: [118, 114, 112, 116, 119, 118, 114, 118, 118, 113, 120]}
ELEMENT = {2: 32, 3: 45}
AFFINITY = {2: 0, 3: 4}
WEAPON_NAMES = {
    2: ['氷鬚断剣', '氷鬚護刃', '双氷爪', '氷鬚流刀', '氷鰭砕槌', '氷鬚尖槍', '氷鰭環弓', '氷鳴響笛', '氷鰭銃槍', '氷鬚軽弩', '氷鰭重弩'],
    3: ['鉛雲絶断', '鉛雲護刃', '鉛雲双牙', '鉛雲閃刀', '鉛雲轟槌', '鉛雲天槍', '鉛雲天弓', '鉛雲響奏', '鉛雲轟槍', '鉛雲閃弩', '鉛雲轟弩'],
}
ARMOR_NAMES = {2: ['氷鬚頭巾', '氷鬚胴衣', '氷鬚腕甲', '氷鰭腰帯', '氷鬚脚装'], 3: ['鉛雲鬣冠', '鉛雲毛衣', '鉛雲剛腕', '鉛雲鰭甲', '鉛雲踏脚']}
SECOND = dict(heavy_blade='fluke', guard_blade='claw', twin_blades='claw', long_blade='whisker', war_maul='fluke', long_lance='whisker',
              ring_bow='whisker', hunting_horn='fluke', gunlance='tail', light_bowgun='claw', heavy_bowgun='tail')
ARMOR_MAT = dict(head='whisker', chest='tail', arms='claw', waist='fluke', legs='tail')
RESIST = {'ice': 3, 'water': 1, 'fire': -2, 'thunder': -1}
SKILL = dict(head={'id': 'element_resistance', 'element': EL, 'points': 1}, chest={'id': 'element_tuning', 'element': EL, 'points': 1},
             arms={'id': 'element_tuning', 'element': EL, 'points': 1}, waist={'id': 'element_resistance', 'element': EL, 'points': 1},
             legs={'id': 'stamina_recovery', 'points': 1})
SLOTS = ['head', 'chest', 'arms', 'waist', 'legs']
DEFENSE = {2: [24, 25, 24, 23, 24], 3: [41] * 5}
WEAPON_MONEY = {2: 2600, 3: 4600}
ARMOR_MONEY = {2: 1500, 3: 2800}


def mat(k, r, n):
    return {'itemId': f'mat.{KEY}.{k}.r{r}', 'count': n}


weapons, armor, recipes = [], [], []
for r in RANKS:
    first = r == RANKS[0]
    for i, fam in enumerate(FAMILIES):
        wid = f'weapon.{fam}.{KEY}.r{r}'
        weapons.append(dict(id=wid, name=WEAPON_NAMES[r][i], family=fam, attack=ATTACK[r][i], element={'type': EL, 'value': ELEMENT[r]}, affinity=AFFINITY[r],
                            sharpnessModifier=1, assetId=f'model.weapon.{fam}.001', series=f'series.{KEY}', rankId=f'rank.{r}'))
        items = [mat('fur', r, 3), mat(SECOND[fam], r, 2), mat('claw' if SECOND[fam] != 'claw' else 'fluke', r, 1), mat('gland', r, 1)]
        rec = dict(id=f'recipe.{"craft" if first else "upgrade"}.weapon.{KEY}.{fam}.r{r}', kind='craft' if first else 'upgrade', resultWeaponId=wid, cost={'money': WEAPON_MONEY[r], 'items': items})
        if not first: rec['fromWeaponId'] = f'weapon.{fam}.{KEY}.r{r - 1}'
        recipes.append(rec)
    for i, slot in enumerate(SLOTS):
        aid = f'armor.{slot}.{KEY}.r{r}'
        armor.append(dict(id=aid, slot=slot, name=ARMOR_NAMES[r][i], defense=DEFENSE[r][i], resist=dict(RESIST), skill=dict(SKILL[slot]), series=f'series.{KEY}', rankId=f'rank.{r}'))
        items = [mat('fur', r, 2), mat(ARMOR_MAT[slot], r, 1)]
        if slot in ('head', 'chest'): items.append(mat('gland', r, 1))
        rec = dict(id=f'recipe.{"craft" if first else "upgrade"}.armor.{KEY}.{slot}.r{r}', kind='armor_craft' if first else 'armor_upgrade', resultArmorId=aid, cost={'money': ARMOR_MONEY[r], 'items': items})
        if not first: rec['fromArmorId'] = f'armor.{slot}.{KEY}.r{r - 1}'
        recipes.append(rec)

out = ROOT / f'public/data/equipment_{KEY}.json'
out.write_text(json.dumps(dict(schemaVersion=1, weapons=weapons, armor=armor, recipes=recipes), ensure_ascii=False, indent=2) + '\n')
print(KEY, 'equipment', len(weapons), 'weapons', len(armor), 'armor', len(recipes), 'recipes')
