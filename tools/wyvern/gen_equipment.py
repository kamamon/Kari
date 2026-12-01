"""★3 の緊急の 2 種の系列の装備（武器 33・防具 15・レシピ 48）を作る（npm run veilarn:equipment・ignavorg:equipment。Kari（Claude）。v0.110.0）。

  python3 tools/wyvern/gen_equipment.py --species veilarn   → public/data/equipment_veilarn.json（手で編集しない）
  python3 tools/wyvern/gen_equipment.py --species ignavorg  → public/data/equipment_ignavorg.json

形は、アルヴォーダ・グラボッグの系列と同じ（初級は工房で作り、中級・上級は 1 つ下からの強化。武器の形は系統の最初の形）。
値は Kari の仮の値: ★3 の緊急の素材なので、攻撃はアルヴォーダの系列より 4 高い。霧翼竜 = 霧属性、焔殻竜 = 火属性。
防具は種の属性に強く、種の弱点に弱い。技能は 頭・腰 = 個別属性耐性、胴・腕 = 属性調律、脚 = 息継ぎ（霧翼竜は、頭を個別状態耐性（睡眠）に）。
"""
import argparse
import json
import sys
from pathlib import Path

P = Path(__file__).parent
ROOT = P.parent.parent
sys.path.insert(0, str(P))
from species import SPECIES  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('--species', required=True, choices=sorted(SPECIES))
KEY = ap.parse_args().species
sp = SPECIES[KEY]
EL = sp['element']
FIRE = EL == 'fire'
FAMILIES = ['heavy_blade', 'guard_blade', 'twin_blades', 'long_blade', 'war_maul', 'long_lance', 'ring_bow', 'hunting_horn', 'gunlance', 'light_bowgun', 'heavy_bowgun']
BASE = {1: [88, 85, 83, 87, 89, 88, 85, 88, 88, 84, 90], 2: [102, 99, 97, 101, 103, 102, 99, 102, 102, 98, 104], 3: [118, 114, 112, 116, 119, 118, 114, 118, 118, 113, 120]}
ATTACK = {r: [a + (2 if FIRE else 0) for a in v] for r, v in BASE.items()}
ELEMENT = {1: 22, 2: 31, 3: 44} if FIRE else {1: 24, 2: 33, 3: 46}
AFFINITY = {1: 0, 2: 0, 3: 3} if FIRE else {1: 5, 2: 5, 3: 8}
if FIRE:
    WEAPON_NAMES = {
        1: ['焔殻断剣', '焔殻護刃', '双焔爪', '焔爪流刀', '焔殻砕槌', '焔爪尖槍', '焔膜環弓', '焔鳴響笛', '焔殻銃槍', '焔膜軽弩', '焔殻重弩'],
        2: ['灼殻断剣', '灼殻護刃', '双灼爪', '灼爪流刀', '灼殻重槌', '灼爪穿槍', '灼膜環弓', '灼鳴奏笛', '灼殻砲槍', '灼膜速弩', '灼殻重砲'],
        3: ['燠王絶断', '燠王護刃', '燠王双牙', '燠王閃刀', '燠王轟槌', '燠王天槍', '燠王天弓', '燠王響奏', '燠王轟槍', '燠王閃弩', '燠王轟弩'],
    }
    ARMOR_NAMES = {1: ['焔殻頭甲', '焔殻胴鎧', '焔殻腕甲', '焔殻腰帯', '焔殻脚装'], 2: ['灼殻頭甲', '灼殻胴鎧', '灼殻腕甲', '灼殻腰帯', '灼殻脚装'],
                   3: ['燠王天冠', '燠王殻鎧', '燠王剛腕', '燠王腰甲', '燠王踏脚']}
    SECOND = dict(heavy_blade='shell', guard_blade='claw', twin_blades='claw', long_blade='tail', war_maul='shell', long_lance='claw',
                  ring_bow='membrane', hunting_horn='shell', gunlance='shell', light_bowgun='membrane', heavy_bowgun='tail')
    ARMOR_MAT = dict(head='shell', chest='shell', arms='claw', waist='membrane', legs='tail')
    RESIST = {'fire': 3, 'water': -2, 'ice': -1}
    HEAD = {'id': 'element_resistance', 'element': 'fire', 'points': 1}
else:
    WEAPON_NAMES = {
        1: ['霧翼断剣', '霧翼護刃', '双霧爪', '霧爪流刀', '霧翼砕槌', '霧角尖槍', '霧膜環弓', '霧鳴響笛', '霧翼銃槍', '霧膜軽弩', '霧翼重弩'],
        2: ['白霧断剣', '白霧護刃', '双白爪', '白角流刀', '白霧重槌', '白角穿槍', '白膜環弓', '白鳴奏笛', '白霧砲槍', '白膜速弩', '白霧重砲'],
        3: ['環谷絶断', '環谷護刃', '環谷双牙', '環谷閃刀', '環谷轟槌', '環谷天槍', '環谷天弓', '環谷響奏', '環谷轟槍', '環谷閃弩', '環谷轟弩'],
    }
    ARMOR_NAMES = {1: ['霧翼頭冠', '霧翼胴衣', '霧翼腕甲', '霧翼腰帯', '霧翼脚装'], 2: ['白霧頭冠', '白霧胴衣', '白霧腕甲', '白霧腰帯', '白霧脚装'],
                   3: ['環谷天冠', '環谷翼衣', '環谷剛腕', '環谷腰甲', '環谷踏脚']}
    SECOND = dict(heavy_blade='horn', guard_blade='claw', twin_blades='claw', long_blade='horn', war_maul='tail', long_lance='horn',
                  ring_bow='membrane', hunting_horn='membrane', gunlance='tail', light_bowgun='membrane', heavy_bowgun='tail')
    ARMOR_MAT = dict(head='horn', chest='membrane', arms='claw', waist='membrane', legs='tail')
    RESIST = {'mist': 3, 'ice': 1, 'fire': -2, 'wind': -1}
    HEAD = {'id': 'status_resistance', 'status': 'sleep', 'points': 1}
SKILL = dict(head=HEAD, chest={'id': 'element_tuning', 'element': EL, 'points': 1}, arms={'id': 'element_tuning', 'element': EL, 'points': 1},
             waist={'id': 'element_resistance', 'element': EL, 'points': 1}, legs={'id': 'stamina_recovery', 'points': 1})
SLOTS = ['head', 'chest', 'arms', 'waist', 'legs']
DEFENSE = {1: [14, 15, 14, 13, 14], 2: [24] * 5, 3: [41] * 5}
WEAPON_MONEY = {1: 1400, 2: 2400, 3: 4500}
ARMOR_MONEY = {1: 700, 2: 1400, 3: 2700}


def mat(k, r, n):
    return {'itemId': f'mat.{KEY}.{k}.r{r}', 'count': n}


weapons, armor, recipes = [], [], []
for r in (1, 2, 3):
    for i, fam in enumerate(FAMILIES):
        wid = f'weapon.{fam}.{KEY}.r{r}'
        weapons.append(dict(id=wid, name=WEAPON_NAMES[r][i], family=fam, attack=ATTACK[r][i], element={'type': EL, 'value': ELEMENT[r]}, affinity=AFFINITY[r],
                            sharpnessModifier=1, assetId=f'model.weapon.{fam}.001', series=f'series.{KEY}', rankId=f'rank.{r}'))
        items = [mat('scale', r, 3), mat(SECOND[fam], r, 2), mat('membrane' if SECOND[fam] != 'membrane' else 'claw', r, 1)]
        if r >= 2: items.append(mat('gland', r, 1))
        rec = dict(id=f'recipe.{"craft" if r == 1 else "upgrade"}.weapon.{KEY}.{fam}.r{r}', kind='craft' if r == 1 else 'upgrade', resultWeaponId=wid, cost={'money': WEAPON_MONEY[r], 'items': items})
        if r > 1: rec['fromWeaponId'] = f'weapon.{fam}.{KEY}.r{r - 1}'
        recipes.append(rec)
    for i, slot in enumerate(SLOTS):
        aid = f'armor.{slot}.{KEY}.r{r}'
        armor.append(dict(id=aid, slot=slot, name=ARMOR_NAMES[r][i], defense=DEFENSE[r][i], resist=dict(RESIST), skill=dict(SKILL[slot]), series=f'series.{KEY}', rankId=f'rank.{r}'))
        items = [mat('scale', r, 2), mat(ARMOR_MAT[slot], r, 1)]
        if slot in ('head', 'chest'): items.append(mat('gland', r, 1))
        rec = dict(id=f'recipe.{"craft" if r == 1 else "upgrade"}.armor.{KEY}.{slot}.r{r}', kind='armor_craft' if r == 1 else 'armor_upgrade', resultArmorId=aid, cost={'money': ARMOR_MONEY[r], 'items': items})
        if r > 1: rec['fromArmorId'] = f'armor.{slot}.{KEY}.r{r - 1}'
        recipes.append(rec)

out = ROOT / f'public/data/equipment_{KEY}.json'
out.write_text(json.dumps(dict(schemaVersion=1, weapons=weapons, armor=armor, recipes=recipes), ensure_ascii=False, indent=2) + '\n')
print(KEY, 'equipment', len(weapons), 'weapons', len(armor), 'armor', len(recipes), 'recipes')
