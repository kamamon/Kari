// 物の説明と絵文字（v0.82.0。D-182。docs/spec.md の 34 章）: 倉庫で選んだ物が「何か」と、工房・装備箱の、種類の絵
import { beforeAll, describe, expect, it } from 'vitest';
import { loadContent } from './helpers';
import { ARMOR_SLOTS, type Content } from '../src/data/schemas';
import { INFO_MAX_LINES, ITEM_PICTOS, gearPicto, gearRarity, itemInfo, itemOwner, itemPicto, itemRarity } from '../src/data/itemInfo';
import { applyGearRarity, ruledGearRarity } from '../src/data/validators';
import type { GearRarityRules } from '../src/data/schemas';
import { ARMOR_PICTOS, ITEM_PICTO_SHAPES, OWNER_COLORS, RARITY_COLORS, WEAPON_PICTOS, itemColor, pictoOf, pictoSvg, rarityColor } from '../src/ui/pictogram';

let c: Content;
beforeAll(async () => {
  c = await loadContent();
});

describe('絵の種類（itemPicto）', () => {
  it('道具と素材のどれにも、種類の絵が決まる（「？」の箱にならない）', () => {
    const unknown = [...c.items.keys(), ...c.materials.keys()].filter((id) => itemPicto(c, id) === 'unknown');
    expect(unknown).toEqual([]);
  });

  it('道具は kind から: 薬・罠・玉・ビン・砥石', () => {
    expect(itemPicto(c, 'item.heal_tonic')).toBe('potion');
    expect(itemPicto(c, 'item.antidote')).toBe('potion');
    expect(itemPicto(c, 'item.bind_trap')).toBe('trap');
    expect(itemPicto(c, 'item.calm_orb')).toBe('orb');
    expect(itemPicto(c, 'item.marker_orb')).toBe('orb');
    expect(itemPicto(c, 'item.power_coating')).toBe('vial');
    expect(itemPicto(c, 'item.whetstone')).toBe('whetstone');
  });

  it('モンスターの素材は、id の最後のことばから（種の名前のつづりを拾わない）', () => {
    // spinegale の「spine」を、棘や骨として拾わない
    expect(itemPicto(c, 'mat.spinegale.dewlap.r1')).toBe('hide');
    expect(itemPicto(c, 'mat.spinegale.tendon.r1')).toBe('hide');
    expect(itemPicto(c, 'mat.spinegale.scale.r1')).toBe('scale');
    expect(itemPicto(c, 'mat.spinegale.spine.r1')).toBe('claw');
    expect(itemPicto(c, 'mat.spinegale.crest_bone.r2')).toBe('bone');
    expect(itemPicto(c, 'mat.spinegale.sprint_core.r3')).toBe('gem');
    // 2 つのことばが重なる id: 甲殻が先（veined_shell・crystal_shell）、晶が尾より先（tail_crystal）、羽が尾より先（tail_plume）
    expect(itemPicto(c, 'mat.galdros.veined_shell')).toBe('shell');
    expect(itemPicto(c, 'mat.galdros.crystal_shell')).toBe('shell');
    expect(itemPicto(c, 'mat.galdros.tail_crystal')).toBe('gem');
    expect(itemPicto(c, 'mat.galdros.hard_bone')).toBe('bone');
    expect(itemPicto(c, 'mat.venolka.tail_plume.r1')).toBe('feather');
    expect(itemPicto(c, 'mat.venolka.sac.r1')).toBe('sac');
    expect(itemPicto(c, 'mat.frostald.brine.r1')).toBe('sac');
    expect(itemPicto(c, 'mat.frostald.crown.r2')).toBe('gem');
  });

  it('採った素材は、採り方から（鉱石・骨・虫・魚・草と実）', () => {
    expect(itemPicto(c, 'mat.ore.basin_iron')).toBe('ore');
    expect(itemPicto(c, 'mat.bone.weathered_fragment')).toBe('bone');
    expect(itemPicto(c, 'mat.equip.insect.gap_beetle_shell')).toBe('bug'); // 名前に shell があっても、虫
    expect(itemPicto(c, 'mat.fish.streamfin')).toBe('fish');
    expect(itemPicto(c, 'mat.gather.flatnagi_leaf')).toBe('leaf');
    expect(itemPicto(c, 'mat.gather.dewbreak_fruit')).toBe('fruit');
    expect(itemPicto(c, 'mat.field.basin.plant.r2.2')).toBe('fruit'); // 濃蜜ツユワリ実
    expect(itemPicto(c, 'mat.field.basin.plant.r2.1')).toBe('leaf');
  });

  it('収録の無い id は「？」の箱で、名前に未収録と出る（データは消さない前提の表示）', () => {
    const i = itemInfo(c, 'mat.unknown.something');
    expect(i.kind).toBe('unknown');
    expect(i.picto).toBe('unknown');
    expect(i.name).toContain('未収録');
    expect(i.sources).toEqual([]);
    expect(i.sell).toBeNull();
  });
});

describe('絵文字の形（pictoSvg）', () => {
  it('武器 11 系統・防具 5 部位・物の種類のどれにも形がある', () => {
    for (const fam of c.families.keys()) expect(WEAPON_PICTOS[fam], fam).toBeDefined();
    expect(Object.keys(WEAPON_PICTOS).sort()).toEqual([...c.families.keys()].sort());
    for (const slot of ARMOR_SLOTS) expect(ARMOR_PICTOS[slot], slot).toBeDefined();
    for (const p of ITEM_PICTOS) expect(ITEM_PICTO_SHAPES[p], p).toBeDefined();
  });

  it('SVG は、黒い縁 → 色 → 細部の順に重ね、文字を持たない（行の textContent を変えない）', () => {
    for (const key of [...Object.keys(WEAPON_PICTOS).map((k) => `weapon:${k}`), ...ARMOR_SLOTS.map((k) => `armor:${k}`), ...ITEM_PICTOS.map((k) => `item:${k}`)]) {
      const svg = pictoSvg(key, '#abcdef');
      expect(svg.startsWith('<svg '), key).toBe(true);
      expect(svg, key).toContain('fill="#abcdef"');
      expect(svg, key).not.toMatch(/<text|<title|<desc/);
      // 縁（最初の path）は、色の path より前
      expect(svg.indexOf('#15120c'), key).toBeLessThan(svg.indexOf('#abcdef'));
      // 形の数値に NaN・undefined が混ざらない
      expect(svg, key).not.toMatch(/NaN|undefined/);
    }
  });

  it('知らない鍵は「？」の箱', () => {
    expect(pictoSvg('weapon:no_such_family', '#fff')).toBe(pictoSvg('item:unknown', '#fff'));
  });
});

describe('色（装備は希少度、素材は持ち主か希少度）', () => {
  it('装備の希少度（v0.84.0。D-184）: 段の道は 1・2・4・6・8、採集の系列は級 × 2、モンスターの系列は級 × 2 + 1', () => {
    expect([1, 2, 3, 4, 5].map((n) => gearRarity(c, `weapon.heavy_blade.00${n}`))).toEqual([1, 2, 4, 6, 8]);
    expect([1, 2, 3, 4, 5].map((n) => gearRarity(c, `armor.head.00${n}`))).toEqual([1, 2, 4, 6, 8]);
    expect([1, 2, 3].map((n) => gearRarity(c, `weapon.gunlance.spinegale.r${n}`))).toEqual([3, 5, 7]);
    expect([1, 2, 3].map((n) => gearRarity(c, `armor.legs.frostald.r${n}`))).toEqual([3, 5, 7]);
    expect([1, 2, 3, 4].map((n) => gearRarity(c, `armor.head.ore_only.r${n}`))).toEqual([2, 4, 6, 8]);
    // 読み込んだ装備は、どれも 1〜10 の整数の rarity を持つ（データに無ければ、決まりの値が入っている）
    for (const def of [...c.weapons.values(), ...c.armor.values()]) {
      expect(Number.isInteger(def.rarity) && def.rarity! >= 1 && def.rarity! <= RARITY_COLORS.length, def.id).toBe(true);
      expect(gearRarity(c, def.id)).toBe(def.rarity);
    }
    expect(gearRarity(c, 'weapon.no_such.001')).toBe(1);
  });

  it('希少度の決まり: データの値が先、次に id ごとの値、級と系列の足し、段の番号。決まらない・範囲の外は誤り', () => {
    const rules: GearRarityRules = { schemaVersion: 1, ladder: [1, 2, 4, 6, 8], byRank: { 'rank.1': 2, 'rank.2': 4 }, seriesBonus: [{ prefix: 'series.', add: 1 }], overrides: { 'weapon.x.special': 9 } };
    expect(ruledGearRarity({ id: 'weapon.x.003' }, rules)).toBe(4);
    expect(ruledGearRarity({ id: 'weapon.x.a.r1', series: 'series.a', rankId: 'rank.1' }, rules)).toBe(3);
    expect(ruledGearRarity({ id: 'weapon.x.b.r2', series: 'gathering.b', rankId: 'rank.2' }, rules)).toBe(4);
    expect(ruledGearRarity({ id: 'weapon.x.special', rankId: 'rank.1' }, rules)).toBe(9);
    expect(ruledGearRarity({ id: 'weapon.x.c.r9', rankId: 'rank.9' }, rules)).toBeNull();
    expect(ruledGearRarity({ id: 'weapon.x.006' }, rules)).toBeNull();
    const fake = { weapons: new Map([['weapon.x.002', { id: 'weapon.x.002' }], ['weapon.x.own', { id: 'weapon.x.own', rarity: 7 }], ['weapon.x.006', { id: 'weapon.x.006' }]]), armor: new Map([['armor.h.r1', { id: 'armor.h.r1', series: 'series.a', rankId: 'rank.2' }]]) };
    const errors = applyGearRarity(fake as never, rules);
    expect(fake.weapons.get('weapon.x.002')).toMatchObject({ rarity: 2 });
    expect(fake.weapons.get('weapon.x.own')).toMatchObject({ rarity: 7 });
    expect(fake.armor.get('armor.h.r1')).toMatchObject({ rarity: 5 });
    expect(errors).toEqual(['gear rarity: weapon.x.006 の希少度が決まらない（null）']);
    expect(applyGearRarity({ weapons: new Map(), armor: new Map() } as never, { ...rules, ladder: [0, 11] })).toEqual(['gear rarity: ladder は 1〜10 の整数']);
  });

  it('強化の前と後は、色が違う（段が上がったことが、絵の色で分かる）', () => {
    let seen = 0;
    for (const r of c.recipes.values()) {
      if (r.kind !== 'upgrade' && r.kind !== 'armor_upgrade') continue;
      const from = r.kind === 'upgrade' ? r.fromWeaponId : r.fromArmorId;
      const to = r.kind === 'upgrade' ? r.resultWeaponId : r.resultArmorId;
      expect(pictoOf(c, to).color, r.id).not.toBe(pictoOf(c, from).color);
      expect(pictoOf(c, to).key, r.id).toBe(pictoOf(c, from).key);
      seen++;
    }
    expect(seen).toBeGreaterThan(100);
  });

  it('絵の鍵: 武器は系統、防具は部位', () => {
    expect(pictoOf(c, 'weapon.heavy_blade.001')).toEqual({ key: 'weapon:heavy_blade', color: rarityColor(1) });
    expect(pictoOf(c, 'weapon.heavy_blade.spinegale.r1').color).toBe(rarityColor(3));
    expect(pictoOf(c, 'armor.legs.frostald.r2').key).toBe('armor:legs');
    expect(gearPicto(c, 'mat.galdros.shell_shard')).toBeNull();
    expect(pictoOf(c, 'mat.galdros.shell_shard').key).toBe('item:shell');
  });

  it('モンスターの素材は、持ち主の色（同じ持ち主は同じ色）。採った素材は、希少度の色', () => {
    expect(itemOwner(c, 'mat.galdros.shell_shard')).toBe('monster.galdros');
    expect(itemOwner(c, 'mat.venolka.core.r3')).toBe('monster.venolka');
    expect(itemOwner(c, 'mat.ore.basin_iron')).toBeUndefined();
    expect(itemColor(c, 'mat.galdros.shell_shard')).toBe(OWNER_COLORS['monster.galdros']);
    expect(itemColor(c, 'mat.galdros.pulse_core')).toBe(OWNER_COLORS['monster.galdros']);
    expect(itemColor(c, 'mat.bone.astral_spine')).toBe(rarityColor(itemRarity(c, 'mat.bone.astral_spine')));
    // いま居る大型 4 種には、色がある（表に無い種は、希少度の色で塗るので、足した時に止まりはしない）
    for (const id of ['monster.galdros', 'monster.spinegale', 'monster.frostald', 'monster.venolka']) expect(OWNER_COLORS[id], id).toBeDefined();
    expect(new Set(Object.values(OWNER_COLORS)).size).toBe(Object.keys(OWNER_COLORS).length);
  });

  it('希少度は 1〜10（素材のデータの rarity。ガルドロスの素材にも入れた）', () => {
    for (const id of c.materials.keys()) {
      const r = itemRarity(c, id);
      expect(Number.isInteger(r) && r >= 1 && r <= 10, id).toBe(true);
    }
    expect(itemRarity(c, 'mat.galdros.shell_shard')).toBe(1);
    expect(itemRarity(c, 'mat.galdros.pulse_core')).toBe(6);
    expect([...c.materials.entries()].filter(([id]) => id.startsWith('mat.galdros.')).every(([, m]) => typeof m.rarity === 'number')).toBe(true);
  });
});

describe('説明（itemInfo）: 何か・入手・使い道', () => {
  it('岩殻片: ガルドロスの素材。剥ぎ取り・部位破壊・捕獲と、依頼の報酬・支給。装備と納品に使う', () => {
    const i = itemInfo(c, 'mat.galdros.shell_shard');
    expect(i.name).toBe('岩殻片');
    expect(i.kindLabel).toBe('素材（甲殻）');
    expect(i.summary).toContain('ガルドロス');
    expect(i.sources[0]).toMatch(/^岩殻獣 ガルドロス（初級.*）: .*剥ぎ取り/);
    expect(i.sources[0]).toMatch(/頭の破壊/);
    expect(i.sources[0]).toMatch(/捕獲の報酬/);
    expect(i.sources.join('／')).toMatch(/依頼「岩場の足音」の報酬/);
    expect(i.uses[0]).toMatch(/^装備 \d+ 件（岩殻の/);
    expect(i.uses.join('／')).toMatch(/里の納品「余った岩殻片を修繕に」/);
    expect(i.sell).toBe(20);
    expect(i.carry).toBe(99);
  });

  it('切った尾からだけ出る取り方も書く', () => {
    expect(itemInfo(c, 'mat.galdros.tail_crystal').sources[0]).toMatch(/切った尾の剥ぎ取り/);
  });

  it('説明に出る級は、ゲームが引く表と同じ（lootByRank に無い級は lootId の表）', () => {
    for (const mon of c.monsters.values()) {
      for (const rank of c.ranks.values()) {
        const loot = c.loot.get(mon.lootByRank?.[rank.id] ?? mon.lootId ?? '');
        if (!loot) continue;
        for (const e of loot.carve.table) {
          const line = itemInfo(c, e.itemId).sources.find((s) => s.startsWith(mon.name));
          // 多い時は「ほか」に入るので、行がある時だけ確かめる
          if (line) expect(line, `${mon.id} ${rank.id} ${e.itemId}`).toContain(rank.name);
        }
      }
    }
  });

  it('道具: 効き目の説明と、商店・調合', () => {
    const i = itemInfo(c, 'item.heal_tonic');
    expect(i.kindLabel).toBe('道具（薬）');
    expect(i.summary).toBe(c.items.get('item.heal_tonic')!.summary);
    expect(i.sources).toEqual(['里の商店（60 通貨）', '調合（ヒラナギの葉 2）']);
    expect(i.carry).toBe(c.items.get('item.heal_tonic')!.carryMax);
    // 買える道具の売値は、箱の売却と同じ（買値の 1/10。切り捨て、最低 1）
    expect(i.sell).toBe(6);
  });

  it('採った素材: 狩場と採り方・級。同じ採り方の狩場は 1 行にまとめる。里の採取・調合・里の仕事も', () => {
    const iron = itemInfo(c, 'mat.ore.basin_iron');
    expect(iron.kindLabel).toBe('素材（鉱石）');
    expect(iron.sources[0]).toMatch(/^風礫盆地など \d+ の狩場の採掘（初級/);
    expect(iron.sources.join('／')).toContain('里の採取（炉の段・鉱脈）');
    expect(iron.uses.join('／')).toMatch(/調合: 拘束罠/);
    const fish = itemInfo(c, 'mat.field.wetland.fish.r3');
    expect(fish.sources).toEqual(['根絡み湿原の釣り（上級）']);
    expect(fish.summary).toBe('根絡み湿原で採れる素材（魚）。');
    const leaf = itemInfo(c, 'mat.gather.flatnagi_leaf');
    expect(leaf.uses.join('／')).toContain('調合: 回復液');
    expect(leaf.uses.join('／')).toContain('里の食事の材料');
  });

  it('里の牧場の品（抜け毛・卵・角質）にも、入手が出る', () => {
    expect(itemInfo(c, 'mat.hub.yamatsuno_wool').sources).toEqual(['里の牧場（ヤマツノ山羊）']);
    expect(itemInfo(c, 'mat.hub.ashihane_egg').sources).toEqual(['里の牧場（アシハネ鶏）']);
  });

  it('どの道具・素材にも、入手が 1 行はある。行は多くても 4 行（多い分は「ほか n」）', () => {
    for (const id of [...c.items.keys(), ...c.materials.keys()]) {
      const i = itemInfo(c, id);
      expect(i.sources.length, id).toBeGreaterThan(0);
      expect(i.sources.length, id).toBeLessThanOrEqual(INFO_MAX_LINES);
      expect(i.uses.length, id).toBeLessThanOrEqual(INFO_MAX_LINES);
      expect(i.summary.length, id).toBeGreaterThan(0);
      for (const s of [...i.sources, ...i.uses]) expect(s, id).not.toMatch(/undefined|NaN|\bmat\.|\bitem\.|\bmonster\./);
    }
  });

  it('使い道の装備は、同じ名前を 2 度数えない（作る・強化の両方のレシピがあっても）', () => {
    const u = itemInfo(c, 'mat.bone.astral_spine').uses[0]!;
    const names = /（(.+) など）/.exec(u)?.[1]?.split('・') ?? [];
    expect(names.length).toBe(2);
    expect(names[0]).not.toBe(names[1]);
  });
});
