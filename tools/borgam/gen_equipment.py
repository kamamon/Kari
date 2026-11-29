"""雷腕獣ボルガムの系列の装備（武器 33・防具 15・レシピ 48）を作る（npm run borgam:equipment）。

  → public/data/equipment_borgam.json（手で編集しない。値と名前は、ここの表）

形は、フロストアルド・ヴェノルカの系列（ChatGPT の equipment_frostald.json・equipment_venolka.json）と同じ:
初級は工房で作り、中級・上級は 1 つ下からの強化。武器の形は、系統の最初の武器の形を使う（専用の形は無い）。
値は Kari の仮の値（Claude。v0.87.0）: 攻撃はスパインゲイルの系列より 1 高く、会心の代わりに雷属性。防具は、雷に強く、氷と水に弱い。
"""
import json
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
FAMILIES = ['heavy_blade', 'guard_blade', 'twin_blades', 'long_blade', 'war_maul', 'long_lance', 'ring_bow', 'hunting_horn', 'gunlance', 'light_bowgun', 'heavy_bowgun']
# 攻撃（級ごと。系統の並びは FAMILIES）
ATTACK = {
    1: [83, 80, 78, 82, 84, 83, 80, 83, 83, 79, 85],
    2: [97, 94, 92, 96, 98, 97, 94, 97, 97, 93, 99],
    3: [113, 109, 107, 111, 114, 113, 109, 113, 113, 108, 115],
}
THUNDER = {1: 18, 2: 26, 3: 38}
AFFINITY = {1: 0, 2: 0, 3: 3}
WEAPON_NAMES = {
    1: ['雷腕断剣', '雷腕護刃', '双雷爪', '雷牙流刀', '雷腕砕槌', '雷牙尖槍', '雷晶環弓', '雷鳴響笛', '雷腕銃槍', '雷晶軽弩', '雷腕重弩'],
    2: ['轟腕断剣', '轟雷護刃', '双轟爪', '轟牙流刀', '轟腕重槌', '轟牙穿槍', '轟晶環弓', '轟鳴奏笛', '轟腕砲槍', '轟晶速弩', '轟腕重砲'],
    3: ['雷核絶断', '雷核護刃', '雷核双牙', '雷核閃刀', '雷核轟槌', '雷核天槍', '雷核天弓', '雷核響奏', '雷核轟槍', '雷核閃弩', '雷核轟弩'],
}
# 武器の素材: 毛皮 3 + 系統ごとの素材 2 + 帯電晶 1。中級は背晶 1、上級は雷核 1 を足す
SECOND = dict(heavy_blade='arm_plate', guard_blade='claw', twin_blades='claw', long_blade='tusk', war_maul='arm_plate', long_lance='tusk',
              ring_bow='mane', hunting_horn='mane', gunlance='arm_plate', light_bowgun='mane', heavy_bowgun='arm_plate')
WEAPON_MONEY = {1: 900, 2: 1900, 3: 3800}

SLOTS = ['head', 'chest', 'arms', 'waist', 'legs']
DEFENSE = {1: [10, 10, 9, 9, 10], 2: [20] * 5, 3: [37] * 5}
ARMOR_NAMES = {
    1: ['雷腕頭冠', '雷腕胴鎧', '雷腕腕甲', '雷腕腰帯', '雷腕脚装'],
    2: ['轟腕頭冠', '轟腕胴鎧', '轟腕腕甲', '轟腕腰帯', '轟腕脚装'],
    3: ['雷核天冠', '雷核晶鎧', '雷核剛腕', '雷核腰甲', '雷核踏脚'],
}
RESIST = {'thunder': 3, 'ice': -2, 'water': -1}
# 防具の技能: 頭・胴・腰 = 個別属性耐性（雷）、腕・脚 = 属性調律（雷）
SKILL = dict(head='element_resistance', chest='element_resistance', arms='element_tuning', waist='element_resistance', legs='element_tuning')
ARMOR_MAT = dict(head='mane', chest='arm_plate', arms='claw', waist='crystal', legs='tusk')
ARMOR_MONEY = {1: 480, 2: 1150, 3: 2300}


def mat(key, r, n):
    return {'itemId': f'mat.borgam.{key}.r{r}', 'count': n}


weapons, armor, recipes = [], [], []
for r in (1, 2, 3):
    for i, fam in enumerate(FAMILIES):
        wid = f'weapon.{fam}.borgam.r{r}'
        weapons.append(dict(id=wid, name=WEAPON_NAMES[r][i], family=fam, attack=ATTACK[r][i], element={'type': 'thunder', 'value': THUNDER[r]}, affinity=AFFINITY[r],
                            sharpnessModifier=1, assetId=f'model.weapon.{fam}.001', series='series.borgam', rankId=f'rank.{r}'))
        items = [mat('fur', r, 3), mat(SECOND[fam], r, 2), mat('crystal', r, 1)]
        if r == 2: items.append(mat('back_crystal', r, 1))
        if r == 3: items.append(mat('core', r, 1))
        rec = dict(id=f'recipe.{"craft" if r == 1 else "upgrade"}.weapon.borgam.{fam}.r{r}', kind='craft' if r == 1 else 'upgrade', resultWeaponId=wid, cost={'money': WEAPON_MONEY[r], 'items': items})
        if r > 1: rec['fromWeaponId'] = f'weapon.{fam}.borgam.r{r - 1}'
        recipes.append(rec)
    for i, slot in enumerate(SLOTS):
        aid = f'armor.{slot}.borgam.r{r}'
        armor.append(dict(id=aid, slot=slot, name=ARMOR_NAMES[r][i], defense=DEFENSE[r][i], resist=dict(RESIST), skill={'id': SKILL[slot], 'element': 'thunder', 'points': 1}, series='series.borgam', rankId=f'rank.{r}'))
        items = [mat('fur', r, 2), mat(ARMOR_MAT[slot], r, 1)]
        if r >= 2 and slot == 'head': items.append(mat('back_crystal', r, 1))  # 頭の防具は、中級・上級とも背晶
        if r == 3 and slot == 'chest': items.append(mat('core', r, 1))
        rec = dict(id=f'recipe.{"craft" if r == 1 else "upgrade"}.armor.borgam.{slot}.r{r}', kind='armor_craft' if r == 1 else 'armor_upgrade', resultArmorId=aid, cost={'money': ARMOR_MONEY[r], 'items': items})
        if r > 1: rec['fromArmorId'] = f'armor.{slot}.borgam.r{r - 1}'
        recipes.append(rec)

out = ROOT / 'public/data/equipment_borgam.json'
out.write_text(json.dumps(dict(schemaVersion=1, weapons=weapons, armor=armor, recipes=recipes), ensure_ascii=False, indent=2) + '\n')
print('borgam equipment', len(weapons), 'weapons', len(armor), 'armor', len(recipes), 'recipes')
