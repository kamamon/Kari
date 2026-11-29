"""瀑鰭獣アルヴォーダの系列の装備（武器 33・防具 15・レシピ 48）を作る（npm run alvoda:equipment）。

  → public/data/equipment_alvoda.json（手で編集しない。値と名前は、ここの表）

ChatGPT の届け物（Pull Request #60）には、装備が無かった（装備の案は「水属性武器。水耐性と属性攻撃・スタミナ補助の防具」の 1 行）。
形は、ボルガム・デルヴァスの系列と同じ: 初級は工房で作り、中級・上級は 1 つ下からの強化。
武器の形は、系統の最初の武器の形を使う（専用の形は無い）。
値は Kari の仮の値（Claude。v0.89.0）: 水属性（20・29・42）。攻撃は、ボルガムの系列（雷）より 1 高い。
水は、ボルガムとデルヴァスの弱点。防具は、水に強く、雷と氷に弱い（種の弱点と同じ）。
技能は、個別属性耐性（水）= 頭・腰、属性調律（水）= 胴・腕、息継ぎ = 脚。
"""
import json
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
FAMILIES = ['heavy_blade', 'guard_blade', 'twin_blades', 'long_blade', 'war_maul', 'long_lance', 'ring_bow', 'hunting_horn', 'gunlance', 'light_bowgun', 'heavy_bowgun']
# 攻撃（級ごと。系統の並びは FAMILIES）
ATTACK = {
    1: [84, 81, 79, 83, 85, 84, 81, 84, 84, 80, 86],
    2: [98, 95, 93, 97, 99, 98, 95, 98, 98, 94, 100],
    3: [114, 110, 108, 112, 115, 114, 110, 114, 114, 109, 116],
}
WATER = {1: 20, 2: 29, 3: 42}
AFFINITY = {1: 0, 2: 0, 3: 3}
WEAPON_NAMES = {
    1: ['瀑鰭断剣', '瀑鰭護刃', '双瀑爪', '瀑牙流刀', '瀑鰭砕槌', '瀑牙尖槍', '水鱗環弓', '瀑鳴響笛', '瀑鰭銃槍', '水鱗軽弩', '瀑鰭重弩'],
    2: ['奔瀑断剣', '奔瀑護刃', '双奔爪', '奔牙流刀', '奔瀑重槌', '奔牙穿槍', '奔鱗環弓', '奔鳴奏笛', '奔瀑砲槍', '奔鱗速弩', '奔瀑重砲'],
    3: ['蒼淵絶断', '蒼淵護刃', '蒼淵双牙', '蒼淵閃刀', '蒼淵轟槌', '蒼淵天槍', '蒼淵天弓', '蒼淵響奏', '蒼淵轟槍', '蒼淵閃弩', '蒼淵轟弩'],
}
# 武器の素材: 鱗 3 + 系統ごとの素材 2 + 鰭 1（系統の素材が尾鰭なら背鰭、ほかは尾鰭）。中級・上級は貯水嚢 1 を足す
SECOND = dict(heavy_blade='sail', guard_blade='claw', twin_blades='claw', long_blade='fang', war_maul='tail_fin', long_lance='fang',
              ring_bow='sail', hunting_horn='tail_fin', gunlance='tail_fin', light_bowgun='sail', heavy_bowgun='fang')
WEAPON_MONEY = {1: 1000, 2: 2100, 3: 4200}

SLOTS = ['head', 'chest', 'arms', 'waist', 'legs']
DEFENSE = {1: [11, 12, 11, 10, 11], 2: [22] * 5, 3: [39] * 5}
ARMOR_NAMES = {
    1: ['瀑鰭頭冠', '瀑鰭胴鎧', '瀑鰭腕甲', '瀑鰭腰帯', '瀑鰭脚装'],
    2: ['奔瀑頭冠', '奔瀑胴鎧', '奔瀑腕甲', '奔瀑腰帯', '奔瀑脚装'],
    3: ['蒼淵天冠', '蒼淵鱗鎧', '蒼淵剛腕', '蒼淵腰甲', '蒼淵踏脚'],
}
RESIST = {'water': 3, 'thunder': -2, 'ice': -1}
# 防具の技能: 頭・腰 = 個別属性耐性（水）、胴・腕 = 属性調律（水）、脚 = 息継ぎ
SKILL = dict(head={'id': 'element_resistance', 'element': 'water', 'points': 1}, chest={'id': 'element_tuning', 'element': 'water', 'points': 1},
             arms={'id': 'element_tuning', 'element': 'water', 'points': 1}, waist={'id': 'element_resistance', 'element': 'water', 'points': 1},
             legs={'id': 'stamina_recovery', 'points': 1})
ARMOR_MAT = dict(head='sail', chest='tail_fin', arms='claw', waist='sail', legs='fang')
ARMOR_MONEY = {1: 520, 2: 1250, 3: 2500}


def mat(key, r, n):
    return {'itemId': f'mat.alvoda.{key}.r{r}', 'count': n}


weapons, armor, recipes = [], [], []
for r in (1, 2, 3):
    for i, fam in enumerate(FAMILIES):
        wid = f'weapon.{fam}.alvoda.r{r}'
        weapons.append(dict(id=wid, name=WEAPON_NAMES[r][i], family=fam, attack=ATTACK[r][i], element={'type': 'water', 'value': WATER[r]}, affinity=AFFINITY[r],
                            sharpnessModifier=1, assetId=f'model.weapon.{fam}.001', series='series.alvoda', rankId=f'rank.{r}'))
        items = [mat('scale', r, 3), mat(SECOND[fam], r, 2), mat('sail' if SECOND[fam] == 'tail_fin' else 'tail_fin', r, 1)]
        if r >= 2: items.append(mat('sac', r, 1))
        rec = dict(id=f'recipe.{"craft" if r == 1 else "upgrade"}.weapon.alvoda.{fam}.r{r}', kind='craft' if r == 1 else 'upgrade', resultWeaponId=wid, cost={'money': WEAPON_MONEY[r], 'items': items})
        if r > 1: rec['fromWeaponId'] = f'weapon.{fam}.alvoda.r{r - 1}'
        recipes.append(rec)
    for i, slot in enumerate(SLOTS):
        aid = f'armor.{slot}.alvoda.r{r}'
        armor.append(dict(id=aid, slot=slot, name=ARMOR_NAMES[r][i], defense=DEFENSE[r][i], resist=dict(RESIST), skill=dict(SKILL[slot]), series='series.alvoda', rankId=f'rank.{r}'))
        items = [mat('scale', r, 2), mat(ARMOR_MAT[slot], r, 1)]
        if slot in ('head', 'chest'): items.append(mat('sac', r, 1))  # 頭・胴の防具は、どの級も貯水嚢
        rec = dict(id=f'recipe.{"craft" if r == 1 else "upgrade"}.armor.alvoda.{slot}.r{r}', kind='armor_craft' if r == 1 else 'armor_upgrade', resultArmorId=aid, cost={'money': ARMOR_MONEY[r], 'items': items})
        if r > 1: rec['fromArmorId'] = f'armor.{slot}.alvoda.r{r - 1}'
        recipes.append(rec)

out = ROOT / 'public/data/equipment_alvoda.json'
out.write_text(json.dumps(dict(schemaVersion=1, weapons=weapons, armor=armor, recipes=recipes), ensure_ascii=False, indent=2) + '\n')
print('alvoda equipment', len(weapons), 'weapons', len(armor), 'armor', len(recipes), 'recipes')
