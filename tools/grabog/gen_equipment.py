"""沼呑蛙グラボッグの系列の装備（武器 33・防具 15・レシピ 48）を作る（npm run grabog:equipment。Kari（Claude）。v0.109.0）。

  → public/data/equipment_grabog.json（手で編集しない。値と名前は、ここの表）

形は、ボルガム・デルヴァス・アルヴォーダの系列と同じ: 初級は工房で作り、中級・上級は 1 つ下からの強化。
武器の形は、系統の最初の武器の形を使う（専用の形は無い）。
値は Kari の仮の値: 麻痺の武器（舌の付け根の痺れ腺から。ヴェノルカの系列の毒と同じ書き方 `status`）。
水の武器はアルヴォーダの系列にあるので、ここは属性なし・麻痺。攻撃はデルヴァスの系列より 2 低く、会心は 0。
防具は、水に強く、火と雷に弱い（種の弱点と同じ）。技能は、個別状態耐性（麻痺）= 頭・腰、状態調律 = 胴・腕、息継ぎ = 脚。
"""
import json
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
FAMILIES = ['heavy_blade', 'guard_blade', 'twin_blades', 'long_blade', 'war_maul', 'long_lance', 'ring_bow', 'hunting_horn', 'gunlance', 'light_bowgun', 'heavy_bowgun']
ATTACK = {
    1: [84, 81, 79, 83, 85, 84, 81, 84, 84, 80, 86],
    2: [98, 95, 93, 97, 99, 98, 95, 98, 98, 94, 100],
    3: [114, 110, 108, 112, 115, 114, 110, 114, 114, 109, 116],
}
PARA = {1: 18, 2: 25, 3: 34}
WEAPON_NAMES = {
    1: ['沼呑断剣', '沼呑護刃', '双沼爪', '沼舌流刀', '沼呑砕槌', '沼角尖槍', '沼皮環弓', '沼鳴響笛', '沼呑銃槍', '沼皮軽弩', '沼呑重弩'],
    2: ['濁沢断剣', '濁沢護刃', '双濁爪', '濁舌流刀', '濁沢重槌', '濁角穿槍', '濁皮環弓', '濁鳴奏笛', '濁沢砲槍', '濁皮速弩', '濁沢重砲'],
    3: ['沈根絶断', '沈根護刃', '沈根双牙', '沈根閃刀', '沈根轟槌', '沈根天槍', '沈根天弓', '沈根響奏', '沈根轟槍', '沈根閃弩', '沈根轟弩'],
}
# 武器の素材: 皮 3 + 系統ごとの素材 2 + 水かき 1。中級・上級は痺れ腺 1 を足す
SECOND = dict(heavy_blade='horn', guard_blade='horn', twin_blades='tongue', long_blade='tongue', war_maul='horn', long_lance='horn',
              ring_bow='tongue', hunting_horn='sac', gunlance='sac', light_bowgun='tongue', heavy_bowgun='sac')
WEAPON_MONEY = {1: 1000, 2: 2100, 3: 4200}

SLOTS = ['head', 'chest', 'arms', 'waist', 'legs']
DEFENSE = {1: [12, 12, 11, 11, 11], 2: [22] * 5, 3: [39] * 5}
ARMOR_NAMES = {
    1: ['沼呑頭甲', '沼呑胴衣', '沼呑腕甲', '沼呑腰帯', '沼呑脚装'],
    2: ['濁沢頭甲', '濁沢胴衣', '濁沢腕甲', '濁沢腰帯', '濁沢脚装'],
    3: ['沈根天冠', '沈根袋鎧', '沈根剛腕', '沈根腰甲', '沈根踏脚'],
}
RESIST = {'water': 3, 'fire': -2, 'thunder': -1}
SKILL = dict(head={'id': 'status_resistance', 'status': 'para', 'points': 1}, chest={'id': 'status_tuning', 'points': 1},
             arms={'id': 'status_tuning', 'points': 1}, waist={'id': 'status_resistance', 'status': 'para', 'points': 1},
             legs={'id': 'stamina_recovery', 'points': 1})
ARMOR_MAT = dict(head='horn', chest='sac', arms='web', waist='tongue', legs='web')
ARMOR_MONEY = {1: 520, 2: 1250, 3: 2500}


def mat(key, r, n):
    return {'itemId': f'mat.grabog.{key}.r{r}', 'count': n}


weapons, armor, recipes = [], [], []
for r in (1, 2, 3):
    for i, fam in enumerate(FAMILIES):
        wid = f'weapon.{fam}.grabog.r{r}'
        weapons.append(dict(id=wid, name=WEAPON_NAMES[r][i], family=fam, attack=ATTACK[r][i], element={'type': 'none', 'value': 0}, affinity=0,
                            sharpnessModifier=1, assetId=f'model.weapon.{fam}.001', series='series.grabog', rankId=f'rank.{r}', status={'kind': 'para', 'potency': PARA[r]}))
        items = [mat('hide', r, 3), mat(SECOND[fam], r, 2), mat('web', r, 1)]
        if r >= 2: items.append(mat('gland', r, 1))
        rec = dict(id=f'recipe.{"craft" if r == 1 else "upgrade"}.weapon.grabog.{fam}.r{r}', kind='craft' if r == 1 else 'upgrade', resultWeaponId=wid, cost={'money': WEAPON_MONEY[r], 'items': items})
        if r > 1: rec['fromWeaponId'] = f'weapon.{fam}.grabog.r{r - 1}'
        recipes.append(rec)
    for i, slot in enumerate(SLOTS):
        aid = f'armor.{slot}.grabog.r{r}'
        armor.append(dict(id=aid, slot=slot, name=ARMOR_NAMES[r][i], defense=DEFENSE[r][i], resist=dict(RESIST), skill=dict(SKILL[slot]), series='series.grabog', rankId=f'rank.{r}'))
        items = [mat('hide', r, 2), mat(ARMOR_MAT[slot], r, 1)]
        if slot in ('head', 'chest'): items.append(mat('gland', r, 1))
        rec = dict(id=f'recipe.{"craft" if r == 1 else "upgrade"}.armor.grabog.{slot}.r{r}', kind='armor_craft' if r == 1 else 'armor_upgrade', resultArmorId=aid, cost={'money': ARMOR_MONEY[r], 'items': items})
        if r > 1: rec['fromArmorId'] = f'armor.{slot}.grabog.r{r - 1}'
        recipes.append(rec)

out = ROOT / 'public/data/equipment_grabog.json'
out.write_text(json.dumps(dict(schemaVersion=1, weapons=weapons, armor=armor, recipes=recipes), ensure_ascii=False, indent=2) + '\n')
print('grabog equipment', len(weapons), 'weapons', len(armor), 'armor', len(recipes), 'recipes')
