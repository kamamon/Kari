"""砂潜蛇デルヴァスの系列の装備（武器 33・防具 15・レシピ 48）を作る（npm run delvas:equipment）。

  → public/data/equipment_delvas.json（手で編集しない。値と名前は、ここの表）

ChatGPT の届け物（Pull Request #59）には、装備が無かった（装備の案は「高物理・会心寄りの無属性武器」の 1 行）。
形は、ボルガムの系列（tools/borgam/gen_equipment.py）と同じ: 初級は工房で作り、中級・上級は 1 つ下からの強化。
武器の形は、系統の最初の武器の形を使う（専用の形は無い）。
値は Kari の仮の値（Claude。v0.88.0）: 属性を持たず、攻撃はボルガムの系列より 3 高く、会心が少し付く（スパインゲイルの系列より低い）。
防具は、雷に少し強く、水と氷に弱い（種の弱点と同じ）。技能は、急所観察（頭・胴・腰）と砕き（腕・脚）。
"""
import json
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
FAMILIES = ['heavy_blade', 'guard_blade', 'twin_blades', 'long_blade', 'war_maul', 'long_lance', 'ring_bow', 'hunting_horn', 'gunlance', 'light_bowgun', 'heavy_bowgun']
# 攻撃（級ごと。系統の並びは FAMILIES）
ATTACK = {
    1: [86, 83, 81, 85, 87, 86, 83, 86, 86, 82, 88],
    2: [100, 97, 95, 99, 101, 100, 97, 100, 100, 96, 102],
    3: [116, 112, 110, 114, 117, 116, 112, 116, 116, 111, 118],
}
AFFINITY = {1: 5, 2: 8, 3: 10}
WEAPON_NAMES = {
    1: ['砂潜断剣', '砂潜護刃', '双掘爪', '砂牙流刀', '砂潜砕槌', '砂牙尖槍', '砂鱗環弓', '砂鳴響笛', '砂潜銃槍', '砂鱗軽弩', '砂潜重弩'],
    2: ['穿砂断剣', '穿砂護刃', '双穿爪', '穿牙流刀', '穿砂重槌', '穿牙穿槍', '穿鱗環弓', '穿鳴奏笛', '穿砂砲槍', '穿鱗速弩', '穿砂重砲'],
    3: ['砂淵絶断', '砂淵護刃', '砂淵双牙', '砂淵閃刀', '砂淵轟槌', '砂淵天槍', '砂淵天弓', '砂淵響奏', '砂淵轟槍', '砂淵閃弩', '砂淵轟弩'],
}
# 武器の素材: 鱗 3 + 系統ごとの素材 2 + 腹皮 1。中級・上級は砂嚢 1 を足す
SECOND = dict(heavy_blade='claw', guard_blade='crest', twin_blades='claw', long_blade='fang', war_maul='crest', long_lance='fang',
              ring_bow='fang', hunting_horn='crest', gunlance='crest', light_bowgun='fang', heavy_bowgun='claw')
WEAPON_MONEY = {1: 950, 2: 2000, 3: 4000}

SLOTS = ['head', 'chest', 'arms', 'waist', 'legs']
DEFENSE = {1: [11, 11, 10, 10, 11], 2: [21] * 5, 3: [38] * 5}
ARMOR_NAMES = {
    1: ['砂潜頭甲', '砂潜胴鎧', '砂潜腕甲', '砂潜腰帯', '砂潜脚装'],
    2: ['穿砂頭甲', '穿砂胴鎧', '穿砂腕甲', '穿砂腰帯', '穿砂脚装'],
    3: ['砂淵天冠', '砂淵鱗鎧', '砂淵剛爪', '砂淵腰甲', '砂淵踏脚'],
}
RESIST = {'thunder': 2, 'water': -2, 'ice': -1}
# 防具の技能: 頭・胴・腰 = 急所観察、腕・脚 = 砕き
SKILL = dict(head='weak_crit', chest='weak_crit', arms='part_damage', waist='weak_crit', legs='part_damage')
ARMOR_MAT = dict(head='crest', chest='belly', arms='claw', waist='belly', legs='fang')
ARMOR_MONEY = {1: 500, 2: 1200, 3: 2400}


def mat(key, r, n):
    return {'itemId': f'mat.delvas.{key}.r{r}', 'count': n}


weapons, armor, recipes = [], [], []
for r in (1, 2, 3):
    for i, fam in enumerate(FAMILIES):
        wid = f'weapon.{fam}.delvas.r{r}'
        weapons.append(dict(id=wid, name=WEAPON_NAMES[r][i], family=fam, attack=ATTACK[r][i], element={'type': 'none', 'value': 0}, affinity=AFFINITY[r],
                            sharpnessModifier=1, assetId=f'model.weapon.{fam}.001', series='series.delvas', rankId=f'rank.{r}'))
        items = [mat('scale', r, 3), mat(SECOND[fam], r, 2), mat('belly', r, 1)]
        if r >= 2: items.append(mat('sand_gland', r, 1))
        rec = dict(id=f'recipe.{"craft" if r == 1 else "upgrade"}.weapon.delvas.{fam}.r{r}', kind='craft' if r == 1 else 'upgrade', resultWeaponId=wid, cost={'money': WEAPON_MONEY[r], 'items': items})
        if r > 1: rec['fromWeaponId'] = f'weapon.{fam}.delvas.r{r - 1}'
        recipes.append(rec)
    for i, slot in enumerate(SLOTS):
        aid = f'armor.{slot}.delvas.r{r}'
        armor.append(dict(id=aid, slot=slot, name=ARMOR_NAMES[r][i], defense=DEFENSE[r][i], resist=dict(RESIST), skill={'id': SKILL[slot], 'points': 1}, series='series.delvas', rankId=f'rank.{r}'))
        items = [mat('scale', r, 2), mat(ARMOR_MAT[slot], r, 1)]
        if slot in ('head', 'chest'): items.append(mat('sand_gland', r, 1))  # 頭・胴の防具は、どの級も砂嚢
        rec = dict(id=f'recipe.{"craft" if r == 1 else "upgrade"}.armor.delvas.{slot}.r{r}', kind='armor_craft' if r == 1 else 'armor_upgrade', resultArmorId=aid, cost={'money': ARMOR_MONEY[r], 'items': items})
        if r > 1: rec['fromArmorId'] = f'armor.{slot}.delvas.r{r - 1}'
        recipes.append(rec)

out = ROOT / 'public/data/equipment_delvas.json'
out.write_text(json.dumps(dict(schemaVersion=1, weapons=weapons, armor=armor, recipes=recipes), ensure_ascii=False, indent=2) + '\n')
print('delvas equipment', len(weapons), 'weapons', len(armor), 'armor', len(recipes), 'recipes')
