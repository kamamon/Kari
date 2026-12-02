"""★4 の 4 種と ★5 の緊急のムルガントの系列の装備（武器 22・防具 10・レシピ 32）を作る（npm run <種>:equipment。Kari（Claude）。v0.118.0）。

  python3 tools/beast4/gen_equipment.py --species durgand   → public/data/equipment_durgand.json（手で編集しない）

形は、ヴェイラーン・イグナヴォルグの系列（tools/wyvern/gen_equipment.py）と同じ。ただし種は中級から出るので、中級（r2）を工房で作り、
上級（r3）は中級からの強化（初級の段は無い）。武器の形は系統の最初の形。値は Kari の仮の値（攻撃は緊急の 2 種の系列と同じ段）。
武器: 轟嚢熊 = 風、噴鼻獣 = 水、熾甲獣 = 火、毒尾蜥 = 毒（状態異常の武器。属性の代わりに status）。
防具は種の属性に強く、種の弱点に弱い。技能は 頭 = 個別状態耐性（轟嚢熊 = 気絶・毒尾蜥 = 毒）か個別属性耐性、胴・腕 = 属性調律、腰 = 個別属性耐性、脚 = 息継ぎ。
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
FAMILIES = ['heavy_blade', 'guard_blade', 'twin_blades', 'long_blade', 'war_maul', 'long_lance', 'ring_bow', 'hunting_horn', 'gunlance', 'light_bowgun', 'heavy_bowgun']
ATTACK = {2: [104, 101, 99, 103, 105, 104, 101, 104, 104, 100, 106], 3: [120, 116, 114, 118, 121, 120, 116, 120, 120, 115, 122]}
ELEMENT = {2: 32, 3: 45}
STATUS = {2: 24, 3: 34}
AFFINITY = {2: 5, 3: 8}
N = {
    'durgand': dict(w2=['轟嚢断剣', '轟嚢護刃', '双轟爪', '轟爪流刀', '轟嚢砕槌', '轟牙尖槍', '轟嚢環弓', '轟鳴響笛', '轟嚢銃槍', '轟嚢軽弩', '轟嚢重弩'],
                    w3=['鉛雲絶断', '鉛雲護刃', '鉛雲双牙', '鉛雲閃刀', '鉛雲轟槌', '鉛雲天槍', '鉛雲天弓', '鉛雲響奏', '鉛雲轟槍', '鉛雲閃弩', '鉛雲轟弩'],
                    a2=['轟嚢頭甲', '轟嚢胴衣', '轟嚢腕甲', '轟嚢腰帯', '轟嚢脚装'], a3=['鉛雲天冠', '鉛雲毛衣', '鉛雲剛腕', '鉛雲腰甲', '鉛雲踏脚'],
                    second=dict(heavy_blade='fang', guard_blade='claw', twin_blades='claw', long_blade='fang', war_maul='sac', long_lance='fang',
                                ring_bow='mane', hunting_horn='sac', gunlance='claw', light_bowgun='mane', heavy_bowgun='sac'),
                    armor=dict(head='fang', chest='mane', arms='claw', waist='sac', legs='claw'), base='hide', third='mane',
                    resist={'wind': 3, 'fire': -2, 'thunder': -1}, head={'id': 'status_resistance', 'status': 'stun', 'points': 1}),
    'nazrok': dict(w2=['噴鼻断剣', '噴鼻護刃', '双噴爪', '噴爪流刀', '噴鼻砕槌', '噴鼻尖槍', '噴鼻環弓', '噴鳴響笛', '噴鼻銃槍', '噴鼻軽弩', '噴鼻重弩'],
                   w3=['雨裂絶断', '雨裂護刃', '雨裂双牙', '雨裂閃刀', '雨裂轟槌', '雨裂天槍', '雨裂天弓', '雨裂響奏', '雨裂轟槍', '雨裂閃弩', '雨裂轟弩'],
                   a2=['噴鼻頭甲', '噴鼻胴鎧', '噴鼻腕甲', '噴鼻腰帯', '噴鼻脚装'], a3=['雨裂天冠', '雨裂皮鎧', '雨裂剛腕', '雨裂腰甲', '雨裂踏脚'],
                   second=dict(heavy_blade='bone', guard_blade='claw', twin_blades='claw', long_blade='tail', war_maul='snout', long_lance='bone',
                               ring_bow='tail', hunting_horn='snout', gunlance='bone', light_bowgun='tail', heavy_bowgun='snout'),
                   armor=dict(head='snout', chest='bone', arms='claw', waist='tail', legs='bone'), base='hide', third='bone',
                   resist={'water': 3, 'fire': 1, 'thunder': -2, 'ice': -1}, head={'id': 'element_resistance', 'element': 'water', 'points': 1}),
    'skorva': dict(w2=['毒尾断剣', '毒尾護刃', '双毒爪', '毒爪流刀', '毒尾砕槌', '毒針尖槍', '毒尾環弓', '毒鳴響笛', '毒尾銃槍', '毒尾軽弩', '毒尾重弩'],
                   w3=['灰繭絶断', '灰繭護刃', '灰繭双牙', '灰繭閃刀', '灰繭轟槌', '灰繭天槍', '灰繭天弓', '灰繭響奏', '灰繭轟槍', '灰繭閃弩', '灰繭轟弩'],
                   a2=['毒尾頭冠', '毒尾鱗衣', '毒尾腕甲', '毒尾腰帯', '毒尾脚装'], a3=['灰繭天冠', '灰繭鱗衣', '灰繭剛腕', '灰繭腰甲', '灰繭踏脚'],
                   second=dict(heavy_blade='fang', guard_blade='claw', twin_blades='claw', long_blade='stinger', war_maul='tail', long_lance='stinger',
                               ring_bow='tail', hunting_horn='fang', gunlance='tail', light_bowgun='stinger', heavy_bowgun='tail'),
                   armor=dict(head='fang', chest='tail', arms='claw', waist='stinger', legs='claw'), base='scale', third='tail',
                   resist={'ice': -2, 'thunder': -1, 'fire': 1}, head={'id': 'status_resistance', 'status': 'poison', 'points': 1}),
    'balkadon': dict(w2=['熾甲断剣', '熾甲護刃', '双熾爪', '熾爪流刀', '熾甲砕槌', '熾甲尖槍', '熾甲環弓', '熾鳴響笛', '熾甲銃槍', '熾甲軽弩', '熾甲重弩'],
                     w3=['伏熱絶断', '伏熱護刃', '伏熱双牙', '伏熱閃刀', '伏熱轟槌', '伏熱天槍', '伏熱天弓', '伏熱響奏', '伏熱轟槍', '伏熱閃弩', '伏熱轟弩'],
                     a2=['熾甲頭甲', '熾甲胴鎧', '熾甲腕甲', '熾甲腰帯', '熾甲脚装'], a3=['伏熱天冠', '伏熱甲鎧', '伏熱剛腕', '伏熱腰甲', '伏熱踏脚'],
                     second=dict(heavy_blade='plate', guard_blade='claw', twin_blades='claw', long_blade='tail', war_maul='plate', long_lance='bone',
                                 ring_bow='tail', hunting_horn='plate', gunlance='plate', light_bowgun='bone', heavy_bowgun='plate'),
                     armor=dict(head='bone', chest='plate', arms='plate', waist='tail', legs='claw'), base='hide', third='bone',
                     resist={'fire': 3, 'water': -2, 'ice': -1}, head={'id': 'element_resistance', 'element': 'fire', 'points': 1}),
    # 菌甲獣（★5 の緊急。v0.123.0）: 麻痺の武器（属性の代わりに status）
    'murgant': dict(w2=['菌甲断剣', '菌甲護刃', '双菌爪', '菌傘流刀', '菌甲砕槌', '菌甲尖槍', '菌傘環弓', '胞鳴響笛', '菌甲銃槍', '菌甲軽弩', '菌甲重弩'],
                    w3=['洞庭絶断', '洞庭護刃', '洞庭双牙', '洞庭閃刀', '洞庭轟槌', '洞庭天槍', '洞庭天弓', '洞庭響奏', '洞庭轟槍', '洞庭閃弩', '洞庭轟弩'],
                    a2=['菌傘頭巾', '菌甲胴鎧', '菌甲腕甲', '長毛腰巻', '長毛脚装'], a3=['洞庭天冠', '洞庭甲鎧', '洞庭剛腕', '洞庭腰甲', '洞庭踏脚'],
                    second=dict(heavy_blade='shell', guard_blade='shell', twin_blades='horn', long_blade='horn', war_maul='shell', long_lance='horn',
                                ring_bow='horn', hunting_horn='shell', gunlance='shell', light_bowgun='horn', heavy_bowgun='shell'),
                    armor=dict(head='horn', chest='shell', arms='shell', waist='bone', legs='bone'), base='fur', third='bone',
                    resist={'water': 2, 'fire': -2, 'thunder': -1}, head={'id': 'status_resistance', 'status': 'para', 'points': 1}),
}[KEY]
# 毒尾蜥の防具の調律は、属性の代わりに状態調律
SKILL = dict(head=N['head'],
             chest={'id': 'element_tuning', 'element': EL, 'points': 1} if EL else {'id': 'status_tuning', 'points': 1},
             arms={'id': 'element_tuning', 'element': EL, 'points': 1} if EL else {'id': 'status_tuning', 'points': 1},
             waist={'id': 'element_resistance', 'element': EL, 'points': 1} if EL else {'id': 'status_resistance', 'status': sp['status'], 'points': 1},
             legs={'id': 'stamina_recovery', 'points': 1})
SLOTS = ['head', 'chest', 'arms', 'waist', 'legs']
DEFENSE = {2: [26] * 5, 3: [42] * 5}
WEAPON_MONEY = {2: 2600, 3: 4700}
ARMOR_MONEY = {2: 1500, 3: 2800}


def mat(k, r, n):
    return {'itemId': f'mat.{KEY}.{k}.r{r}', 'count': n}


weapons, armor, recipes = [], [], []
for r in (2, 3):
    names = N['w2'] if r == 2 else N['w3']
    for i, fam in enumerate(FAMILIES):
        wid = f'weapon.{fam}.{KEY}.r{r}'
        w = dict(id=wid, name=names[i], family=fam, attack=ATTACK[r][i], affinity=AFFINITY[r], sharpnessModifier=1, assetId=f'model.weapon.{fam}.001',
                 series=f'series.{KEY}', rankId=f'rank.{r}')
        if EL: w['element'] = {'type': EL, 'value': ELEMENT[r]}
        else: w.update(element={'type': 'none', 'value': 0}, status={'kind': sp['status'], 'potency': STATUS[r]})
        weapons.append(w)
        sec = N['second'][fam]
        items = [mat(N['base'], r, 3), mat(sec, r, 2), mat(N['third'] if sec != N['third'] else 'claw', r, 1)]
        if r == 3: items.append(mat('gland', r, 1))
        rec = dict(id=f'recipe.{"craft" if r == 2 else "upgrade"}.weapon.{KEY}.{fam}.r{r}', kind='craft' if r == 2 else 'upgrade', resultWeaponId=wid, cost={'money': WEAPON_MONEY[r], 'items': items})
        if r > 2: rec['fromWeaponId'] = f'weapon.{fam}.{KEY}.r{r - 1}'
        recipes.append(rec)
    anames = N['a2'] if r == 2 else N['a3']
    for i, slot in enumerate(SLOTS):
        aid = f'armor.{slot}.{KEY}.r{r}'
        armor.append(dict(id=aid, slot=slot, name=anames[i], defense=DEFENSE[r][i], resist=dict(N['resist']), skill=dict(SKILL[slot]), series=f'series.{KEY}', rankId=f'rank.{r}'))
        items = [mat(N['base'], r, 2), mat(N['armor'][slot], r, 1)]
        if slot in ('head', 'chest'): items.append(mat('gland', r, 1))
        rec = dict(id=f'recipe.{"craft" if r == 2 else "upgrade"}.armor.{KEY}.{slot}.r{r}', kind='armor_craft' if r == 2 else 'armor_upgrade', resultArmorId=aid, cost={'money': ARMOR_MONEY[r], 'items': items})
        if r > 2: rec['fromArmorId'] = f'armor.{slot}.{KEY}.r{r - 1}'
        recipes.append(rec)

out = ROOT / f'public/data/equipment_{KEY}.json'
out.write_text(json.dumps(dict(schemaVersion=1, weapons=weapons, armor=armor, recipes=recipes), ensure_ascii=False, indent=2) + '\n')
print(KEY, 'equipment', len(weapons), 'weapons', len(armor), 'armor', len(recipes), 'recipes')
