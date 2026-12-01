"""紡嵐蛛アラグネルの系列の装備（武器 22・防具 10・レシピ 32）を作る（npm run aragnel:equipment。Kari（Claude）。v0.112.0）。

  python3 tools/aragnel/gen_equipment.py   → public/data/equipment_aragnel.json（手で編集しない）

★4（中級）から出る種なので、中級で工房で作り、上級は 1 つ下からの強化（初級の装備は無い。D-221）。武器の形は系統の最初の形。
値は Kari の仮の値: 攻撃は ★3 の緊急の 2 種の中級と同じ所、風属性。防具は風に強く、火と雷に弱い。
技能は 頭 = 個別状態耐性（毒）・胴と腕 = 属性調律（風）・腰 = 個別属性耐性（風）・脚 = 息継ぎ。
"""
import json
import sys
from pathlib import Path

P = Path(__file__).parent
ROOT = P.parent.parent
sys.path.insert(0, str(P))
from species import SP  # noqa: E402

KEY = SP['key']
EL = SP['element']
FAMILIES = ['heavy_blade', 'guard_blade', 'twin_blades', 'long_blade', 'war_maul', 'long_lance', 'ring_bow', 'hunting_horn', 'gunlance', 'light_bowgun', 'heavy_bowgun']
ATTACK = {2: [102, 99, 97, 101, 103, 102, 99, 102, 102, 98, 104], 3: [118, 114, 112, 116, 119, 118, 114, 118, 118, 113, 120]}
ELEMENT = {2: 32, 3: 45}
AFFINITY = {2: 5, 3: 8}
WEAPON_NAMES = {
    2: ['紡嵐断剣', '紡嵐護刃', '双嵐牙', '紡嵐流刀', '紡嵐砕槌', '紡嵐尖槍', '風糸環弓', '風嚢響笛', '紡嵐銃槍', '風糸軽弩', '紡嵐重弩'],
    3: ['灰繭絶断', '灰繭護刃', '灰繭双牙', '灰繭閃刀', '灰繭轟槌', '灰繭天槍', '灰繭天弓', '灰繭響奏', '灰繭轟槍', '灰繭閃弩', '灰繭轟弩'],
}
ARMOR_NAMES = {2: ['紡嵐頭甲', '紡嵐胴殻', '紡嵐腕甲', '紡嵐腰帯', '紡嵐脚装'], 3: ['灰繭天冠', '灰繭殻衣', '灰繭剛腕', '灰繭腰甲', '灰繭踏脚']}
SECOND = dict(heavy_blade='leg', guard_blade='fang', twin_blades='fang', long_blade='leg', war_maul='cap', long_lance='fang',
              ring_bow='silk', hunting_horn='cap', gunlance='fang', light_bowgun='silk', heavy_bowgun='cap')
ARMOR_MAT = dict(head='fang', chest='silk', arms='leg', waist='silk', legs='leg')
RESIST = {'wind': 3, 'fire': -2, 'thunder': -1}
SKILL = dict(head={'id': 'status_resistance', 'status': 'poison', 'points': 1}, chest={'id': 'element_tuning', 'element': EL, 'points': 1},
             arms={'id': 'element_tuning', 'element': EL, 'points': 1}, waist={'id': 'element_resistance', 'element': EL, 'points': 1},
             legs={'id': 'stamina_recovery', 'points': 1})
SLOTS = ['head', 'chest', 'arms', 'waist', 'legs']
DEFENSE = {2: [24] * 5, 3: [41] * 5}
WEAPON_MONEY = {2: 2600, 3: 4500}
ARMOR_MONEY = {2: 1500, 3: 2700}


def mat(k, r, n):
    return {'itemId': f'mat.{KEY}.{k}.r{r}', 'count': n}


weapons, armor, recipes = [], [], []
for r in (2, 3):
    for i, fam in enumerate(FAMILIES):
        wid = f'weapon.{fam}.{KEY}.r{r}'
        weapons.append(dict(id=wid, name=WEAPON_NAMES[r][i], family=fam, attack=ATTACK[r][i], element={'type': EL, 'value': ELEMENT[r]}, affinity=AFFINITY[r],
                            sharpnessModifier=1, assetId=f'model.weapon.{fam}.001', series=f'series.{KEY}', rankId=f'rank.{r}'))
        items = [mat('shell', r, 3), mat(SECOND[fam], r, 2), mat('silk' if SECOND[fam] != 'silk' else 'leg', r, 1), mat('gland', r, 1)]
        first = r == 2
        rec = dict(id=f'recipe.{"craft" if first else "upgrade"}.weapon.{KEY}.{fam}.r{r}', kind='craft' if first else 'upgrade', resultWeaponId=wid, cost={'money': WEAPON_MONEY[r], 'items': items})
        if not first: rec['fromWeaponId'] = f'weapon.{fam}.{KEY}.r{r - 1}'
        recipes.append(rec)
    for i, slot in enumerate(SLOTS):
        aid = f'armor.{slot}.{KEY}.r{r}'
        armor.append(dict(id=aid, slot=slot, name=ARMOR_NAMES[r][i], defense=DEFENSE[r][i], resist=dict(RESIST), skill=dict(SKILL[slot]), series=f'series.{KEY}', rankId=f'rank.{r}'))
        items = [mat('shell', r, 2), mat(ARMOR_MAT[slot], r, 1)]
        if slot in ('head', 'chest'): items.append(mat('gland' if slot == 'head' else 'cap', r, 1))
        first = r == 2
        rec = dict(id=f'recipe.{"craft" if first else "upgrade"}.armor.{KEY}.{slot}.r{r}', kind='armor_craft' if first else 'armor_upgrade', resultArmorId=aid, cost={'money': ARMOR_MONEY[r], 'items': items})
        if not first: rec['fromArmorId'] = f'armor.{slot}.{KEY}.r{r - 1}'
        recipes.append(rec)

out = ROOT / f'public/data/equipment_{KEY}.json'
out.write_text(json.dumps(dict(schemaVersion=1, weapons=weapons, armor=armor, recipes=recipes), ensure_ascii=False, indent=2) + '\n')
print(KEY, 'equipment', len(weapons), 'weapons', len(armor), 'armor', len(recipes), 'recipes')
