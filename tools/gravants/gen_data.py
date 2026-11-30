"""石鎧獣グラバンツの素材・剥ぎ取り・依頼・掲示・買い取り・系列の装備を作る（npm run gravants:equipment。v0.106.0。D-215）。

  → public/data/items_gravants.json・loot_gravants.json・quests_gravants.json・equipment_gravants.json（手で編集しない。値と名前は、ここの表）
  → public/data/quest_board.json・shop.json の、グラバンツの行だけを入れ替える

ChatGPT の Pull Request #62（下書き。マージしていない）の断角獣グラバンツは、初級の依頼 1 つ・素材 5・武器 11・防具 5 だけだった。
ほかの種（ボルガム・デルヴァス・アルヴォーダ）と同じ形（級 3 つ・素材 18 ではなく 15・武器 33・防具 15・レシピ 48）へ広げた（Claude）。
#62 から写したもの: 弱点（氷・水）、無属性で攻撃が高く会心が低い武器（会心 -5%）、防具は防御が高く、氷・水に弱く、息継ぎ。
値は Kari の仮の値。
"""
import json
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
DATA = ROOT / 'public/data'
SP = 'gravants'
TITLE = '石鎧獣'

# ---------------------------------------------------------------- 素材（級ごと。鍵 → 名前・希少度）
MATS = {
    1: {'hide': ('厚皮', 2), 'plate': ('石鎧甲', 2), 'hoof': ('蹄', 2), 'bone': ('硬骨', 2), 'horn': ('石角', 3)},
    2: {'hide': ('上厚皮', 3), 'plate': ('上石鎧甲', 3), 'hoof': ('重蹄', 3), 'bone': ('上硬骨', 3), 'horn': ('大石角', 4)},
    3: {'hide': ('剛厚皮', 4), 'plate': ('剛石鎧甲', 4), 'hoof': ('剛蹄', 4), 'bone': ('剛骨', 4), 'horn': ('巌角', 5)},
}
PRICE = {'hide': 40, 'plate': 48, 'hoof': 50, 'bone': 46, 'horn': 120}
CARVE = {'hide': 34, 'plate': 24, 'hoof': 18, 'bone': 18, 'horn': 6}
CAPTURE = {'hide': 28, 'plate': 22, 'hoof': 18, 'bone': 20, 'horn': 12}
# 壊した部位 → 素材（id: (主, 重み, 副, 重み)）
BREAKS = {'head': ('bone', 65, 'hide', 35), 'horn': ('horn', 78, 'plate', 22), 'back': ('plate', 75, 'hide', 25),
          'fore_l': ('hoof', 72, 'hide', 28), 'fore_r': ('hoof', 72, 'hide', 28)}


def mid(key, r):
    return f'mat.{SP}.{key}.r{r}'


items = {'schemaVersion': 1, 'items': [], 'materials': [{'id': mid(k, r), 'name': f'{TITLE}の{n}', 'rarity': rar} for r in (1, 2, 3) for k, (n, rar) in MATS[r].items()]}


def table(w, r):
    return [{'itemId': mid(k, r), 'weight': v} for k, v in w.items()]


loot = {'schemaVersion': 1, 'tables': []}
for r in (1, 2, 3):
    loot['tables'].append({'id': f'loot.{SP}' + ('' if r == 1 else f'.r{r}'), 'carve': {'count': 3, 'table': table(CARVE, r)}, 'capture': {'count': 4, 'table': table(CAPTURE, r)},
                           'breaks': {p: {'count': 1, 'table': [{'itemId': mid(a, r), 'weight': wa}, {'itemId': mid(b, r), 'weight': wb}]} for p, (a, wa, b, wb) in BREAKS.items()}})

# ---------------------------------------------------------------- 依頼（狩場は風礫盆地 = ガルドロス・スパインゲイルと同じ。出る所も同じ）
SUPPLIES = [{'itemId': 'item.heal_tonic', 'count': 5}, {'itemId': 'item.bind_trap', 'count': 1}, {'itemId': 'item.calm_orb', 'count': 3}, {'itemId': 'item.whetstone', 'count': 3}]
QUESTS = [
    (1, '石鎧の足音', ['quest.alvoda.r1'], 90000, 1500, 1.0),
    (2, '岩原を砕く石角', ['quest.basin.003', f'quest.{SP}.r1'], 126000, 3000, 1.18),
    (3, '巌を背負う獣', ['quest.basin.r2.001', f'quest.{SP}.r2'], 162000, 4600, 1.36),
]
SUMMARY = '風礫盆地の石鎧獣を狩猟せよ。重突進は横へ避け、石角と前脚を狙え。背甲は硬い。'
quests = {'schemaVersion': 1, 'quests': [
    {'id': f'quest.{SP}.r{r}', 'name': name, 'kind': 'hunt', 'summary': SUMMARY, 'mapId': 'map.basin.training', 'fieldId': 'field.basin',
     'targetMonsterId': f'monster.{SP}', 'rankId': f'rank.{r}', 'requires': req, 'monsterSpawn': {'x': 4, 'z': 15, 'yaw': 2.6},
     'timeLimitTicks': t, 'fieldTimeLimitTicks': t, 'maxFaints': 3, 'returnTicks': 3600, 'supplies': SUPPLIES,
     'rewards': {'money': money, 'items': [{'itemId': mid('hide', r), 'count': 1}]}, 'monsterAttackScale': atk}
    for r, name, req, t, money, atk in QUESTS]}
BOARD = [
    {'questId': f'quest.{SP}.r1', 'stars': 2, 'lane': 'free', 'client': '盆地の見張り', 'clearMinutes': [14, 20],
     'text': '岩原に、甲羅を背負った大きな獣が下りてきました。重い突進で見張り台の柵を二度も倒しています。正面に立たず、突進の後の止まった所で、石角と前脚を狙ってください。'},
    {'questId': f'quest.{SP}.r2', 'stars': 4, 'lane': 'free', 'client': '採掘場の親方', 'clearMinutes': [19, 27],
     'text': '石角で岩を削って道をふさぐ個体がいます。角を折れば、突き上げも薙ぎ払いもできなくなるはずです。採掘場の道を開けてください。'},
    {'questId': f'quest.{SP}.r3', 'stars': 6, 'lane': 'free', 'client': '受付ミナギ', 'clearMinutes': [25, 35],
     'text': '背の甲が巌のように厚い強個体が、風礫盆地の巣を占めました。背甲は刃を通しにくいので、脚を崩して転ばせ、頭と角を狙ってください。'},
]

# ---------------------------------------------------------------- 系列の装備（形は、ボルガム・アルヴォーダの系列と同じ）
FAMILIES = ['heavy_blade', 'guard_blade', 'twin_blades', 'long_blade', 'war_maul', 'long_lance', 'ring_bow', 'hunting_horn', 'gunlance', 'light_bowgun', 'heavy_bowgun']
# 無属性の代わりに、攻撃が高い（アルヴォーダの系列 +6）・会心は低い（#62 の -5%）
ATTACK = {r: [v + 6 for v in row] for r, row in {
    1: [84, 81, 79, 83, 85, 84, 81, 84, 84, 80, 86],
    2: [98, 95, 93, 97, 99, 98, 95, 98, 98, 94, 100],
    3: [114, 110, 108, 112, 115, 114, 110, 114, 114, 109, 116]}.items()}
AFFINITY = {1: -5, 2: -5, 3: 0}
WEAPON_NAMES = {
    1: ['石鎧断剣', '石鎧護刃', '双石爪', '石角刀', '石鎧砕槌', '石角尖槍', '石鎧環弓', '石鎧響笛', '石鎧銃槍', '石鎧軽弩', '石鎧重弩'],
    2: ['岩鎧断剣', '岩鎧護刃', '双岩爪', '岩角刀', '岩鎧重槌', '岩角穿槍', '岩鎧環弓', '岩鳴奏笛', '岩鎧砲槍', '岩鎧速弩', '岩鎧重砲'],
    3: ['巌鎧絶断', '巌鎧護刃', '巌鎧双牙', '巌角閃刀', '巌鎧轟槌', '巌角天槍', '巌鎧天弓', '巌鎧響奏', '巌鎧轟槍', '巌鎧閃弩', '巌鎧轟弩'],
}
SECOND = dict(heavy_blade='horn', guard_blade='hoof', twin_blades='hoof', long_blade='horn', war_maul='plate', long_lance='horn',
              ring_bow='bone', hunting_horn='plate', gunlance='plate', light_bowgun='bone', heavy_bowgun='bone')
WEAPON_MONEY = {1: 1100, 2: 2200, 3: 4400}
SLOTS = ['head', 'chest', 'arms', 'waist', 'legs']
DEFENSE = {1: [14, 15, 14, 13, 14], 2: [25] * 5, 3: [43] * 5}
ARMOR_NAMES = {
    1: ['石鎧頭冠', '石鎧胴鎧', '石鎧腕甲', '石鎧腰甲', '石鎧脚甲'],
    2: ['岩鎧頭冠', '岩鎧胴鎧', '岩鎧腕甲', '岩鎧腰甲', '岩鎧脚甲'],
    3: ['巌鎧天冠', '巌鎧重鎧', '巌鎧剛腕', '巌鎧腰甲', '巌鎧踏脚'],
}
RESIST = {'ice': -2, 'water': -2, 'fire': 1, 'thunder': 1}
# 技能: 頭・腰 = 息継ぎ（#62）、胴・脚 = 受け支え（guard_economy）、腕 = 刃持ち（edge_keep）
SKILL = dict(head={'id': 'stamina_recovery', 'points': 1}, chest={'id': 'guard_economy', 'points': 1}, arms={'id': 'edge_keep', 'points': 1},
             waist={'id': 'stamina_recovery', 'points': 1}, legs={'id': 'guard_economy', 'points': 1})
ARMOR_MAT = dict(head='horn', chest='plate', arms='hoof', waist='bone', legs='hoof')
ARMOR_MONEY = {1: 560, 2: 1300, 3: 2600}


def cost(key, r, n):
    return {'itemId': mid(key, r), 'count': n}


weapons, armor, recipes = [], [], []
for r in (1, 2, 3):
    for i, fam in enumerate(FAMILIES):
        wid = f'weapon.{fam}.{SP}.r{r}'
        weapons.append(dict(id=wid, name=WEAPON_NAMES[r][i], family=fam, attack=ATTACK[r][i], element={'type': 'none', 'value': 0}, affinity=AFFINITY[r],
                            sharpnessModifier=1, assetId=f'model.weapon.{fam}.001', series=f'series.{SP}', rankId=f'rank.{r}'))
        second = SECOND[fam]
        items_ = [cost('hide', r, 3), cost(second, r, 2), cost('plate' if second != 'plate' else 'bone', r, 1)]
        if r > 1:
            items_.append(cost('horn' if second != 'horn' else 'hoof', r, 1))
        if r == 1:
            recipes.append({'id': f'recipe.craft.weapon.{SP}.{fam}.r1', 'kind': 'craft', 'resultWeaponId': wid, 'cost': {'money': WEAPON_MONEY[1], 'items': items_}})
        else:
            recipes.append({'id': f'recipe.upgrade.weapon.{SP}.{fam}.r{r}', 'kind': 'upgrade', 'resultWeaponId': wid,
                            'cost': {'money': WEAPON_MONEY[r], 'items': items_}, 'fromWeaponId': f'weapon.{fam}.{SP}.r{r - 1}'})
    for i, slot in enumerate(SLOTS):
        aid = f'armor.{slot}.{SP}.r{r}'
        armor.append(dict(id=aid, slot=slot, name=ARMOR_NAMES[r][i], defense=DEFENSE[r][i], resist=RESIST, skill=SKILL[slot], series=f'series.{SP}', rankId=f'rank.{r}'))
        items_ = [cost('hide', r, 2), cost(ARMOR_MAT[slot], r, 2)]
        if r > 1:
            items_.append(cost('bone' if ARMOR_MAT[slot] != 'bone' else 'plate', r, 1))
        if r == 1:
            recipes.append({'id': f'recipe.craft.armor.{SP}.{slot}.r1', 'kind': 'armor_craft', 'resultArmorId': aid, 'cost': {'money': ARMOR_MONEY[1], 'items': items_}})
        else:
            recipes.append({'id': f'recipe.upgrade.armor.{SP}.{slot}.r{r}', 'kind': 'armor_upgrade', 'resultArmorId': aid,
                            'cost': {'money': ARMOR_MONEY[r], 'items': items_}, 'fromArmorId': f'armor.{slot}.{SP}.r{r - 1}'})
equipment = {'schemaVersion': 1, 'weapons': weapons, 'armor': armor, 'recipes': recipes}


def dump(name, v):
    (DATA / name).write_text(json.dumps(v, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('wrote', name)


dump(f'items_{SP}.json', items)
dump(f'loot_{SP}.json', loot)
dump(f'quests_{SP}.json', quests)
dump(f'equipment_{SP}.json', equipment)
# 掲示と買い取り: グラバンツの行だけを入れ替える（ほかの行と並びは変えない）
qb = json.loads((DATA / 'quest_board.json').read_text(encoding='utf8'))
key = next(k for k, v in qb.items() if isinstance(v, list))
qb[key] = [x for x in qb[key] if not x['questId'].startswith(f'quest.{SP}.')] + BOARD
(DATA / 'quest_board.json').write_text(json.dumps(qb, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
shop = json.loads((DATA / 'shop.json').read_text(encoding='utf8'))
shop['sell'] = [x for x in shop['sell'] if not x['itemId'].startswith(f'mat.{SP}.')] + [
    {'itemId': mid(k, r), 'price': round(PRICE[k] * (1, 2.2, 4.4)[r - 1])} for r in (1, 2, 3) for k in MATS[r]]
(DATA / 'shop.json').write_text(json.dumps(shop, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
print('quest_board / shop updated')
