"""★6 の大型の系列の装備（武器 33・防具 15・レシピ 48）を作る（npm run lamelzard:equipment・organos:equipment。Kari（Claude）。v0.124.0）。

  python3 tools/beast6/gen_equipment.py <種>   → public/data/equipment_<種>.json（手で編集しない。名前・素材・耐性・技能は species/<種>.py の TEXT）

形は、霧翼竜・焔殻竜・沼呑蛙の系列と同じ: 初級は工房で作り、中級・上級は 1 つ下からの強化。武器の形は、系統の最初の武器の形（専用の形は無い）。
値は Kari の仮の値: 初級の ★6 から居る種なので、初級の攻撃は霧翼竜の系列（★4 の緊急）より 4 高く、属性は 2 高い。中級・上級は霧翼竜の系列より 2 高い。
"""
import importlib
import json
import sys
from pathlib import Path

P = Path(__file__).parent
ROOT = P.parent.parent
sys.path.insert(0, str(P.parent))
KEY = sys.argv[1]
MOD = importlib.import_module(f'beast6.species.{KEY}')
sp, TX = MOD.SP, MOD.TEXT
EL = sp['element']
K = TX['keys']   # [皮, 爪, 部位 a, 部位 b, 部位 c, 袋]
FAMILIES = ['heavy_blade', 'guard_blade', 'twin_blades', 'long_blade', 'war_maul', 'long_lance', 'ring_bow', 'hunting_horn', 'gunlance', 'light_bowgun', 'heavy_bowgun']
ATTACK = {1: [92, 89, 87, 91, 93, 92, 89, 92, 92, 88, 94], 2: [104, 101, 99, 103, 105, 104, 101, 104, 104, 100, 106], 3: [120, 116, 114, 118, 121, 120, 116, 120, 120, 115, 122]}
ELEMENT = TX['weaponElement']
AFFINITY = {1: 0, 2: 0, 3: 4}
SLOTS = ['head', 'chest', 'arms', 'waist', 'legs']
DEFENSE = {1: [16, 17, 16, 15, 16], 2: [26] * 5, 3: [43] * 5}
WEAPON_MONEY = {1: 1700, 2: 2700, 3: 4800}
ARMOR_MONEY = {1: 820, 2: 1550, 3: 2900}


def mat(k, r, n):
    return {'itemId': f'mat.{KEY}.{k}.r{r}', 'count': n}


weapons, armor, recipes = [], [], []
for r in (1, 2, 3):
    for i, fam in enumerate(FAMILIES):
        wid = f'weapon.{fam}.{KEY}.r{r}'
        w = dict(id=wid, name=TX['weaponNames'][r][i], family=fam, attack=ATTACK[r][i], element={'type': EL, 'value': ELEMENT[r]}, affinity=AFFINITY[r],
                 sharpnessModifier=1, assetId=f'model.weapon.{fam}.001', series=f'series.{KEY}', rankId=f'rank.{r}')
        weapons.append(w)
        sec = TX['second'][fam]
        items = [mat(K[0], r, 3), mat(sec, r, 2), mat(K[1] if sec != K[1] else K[3], r, 1)]
        if r >= 2: items.append(mat(K[-1], r, 1))
        rec = dict(id=f'recipe.{"craft" if r == 1 else "upgrade"}.weapon.{KEY}.{fam}.r{r}', kind='craft' if r == 1 else 'upgrade', resultWeaponId=wid, cost={'money': WEAPON_MONEY[r], 'items': items})
        if r > 1: rec['fromWeaponId'] = f'weapon.{fam}.{KEY}.r{r - 1}'
        recipes.append(rec)
    for i, slot in enumerate(SLOTS):
        aid = f'armor.{slot}.{KEY}.r{r}'
        armor.append(dict(id=aid, slot=slot, name=TX['armorNames'][r][i], defense=DEFENSE[r][i], resist=dict(TX['resist']), skill=dict(TX['skill'][slot]),
                          series=f'series.{KEY}', rankId=f'rank.{r}'))
        items = [mat(K[0], r, 2), mat(TX['armorMat'][slot], r, 1)]
        if slot in ('head', 'chest'): items.append(mat(K[-1], r, 1))
        rec = dict(id=f'recipe.{"craft" if r == 1 else "upgrade"}.armor.{KEY}.{slot}.r{r}', kind='armor_craft' if r == 1 else 'armor_upgrade', resultArmorId=aid, cost={'money': ARMOR_MONEY[r], 'items': items})
        if r > 1: rec['fromArmorId'] = f'armor.{slot}.{KEY}.r{r - 1}'
        recipes.append(rec)

out = ROOT / f'public/data/equipment_{KEY}.json'
out.write_text(json.dumps(dict(schemaVersion=1, weapons=weapons, armor=armor, recipes=recipes), ensure_ascii=False, indent=2) + '\n')
print(KEY, 'equipment', len(weapons), 'weapons', len(armor), 'armor', len(recipes), 'recipes')
