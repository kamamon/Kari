// 段階（初級・中級・上級・極級）と防具（v0.9.0、docs/spec.md 17 章）。
// 段階が上の依頼ほど、同じガルドロスが強い個体になる。防具の防御力で、受けるダメージが減る。
import { beforeAll, describe, expect, it } from 'vitest';
import type { Content } from '../src/data/schemas';
import { ANIMALS } from '../src/data/hubEstate';
import { lootForQuest, materialRanks, questMaterials } from '../src/data/validators';
import type { SimEvent } from '../src/game/events';
import { defenseScale, scaleMonsterDef, totalDefense } from '../src/game/rank';
import { Simulation } from '../src/game/sim';
import { baseOptions, frame, loadContent } from './helpers';

let content: Content;
beforeAll(async () => {
  content = await loadContent();
});

const QUESTS = ['quest.basin.003', 'quest.basin.r2.001', 'quest.basin.r3.001', 'quest.basin.r4.001'] as const;
const G = 'monster.galdros.';
const set = (tier: number): string[] => ['head', 'chest', 'arms', 'waist', 'legs'].map((s) => `armor.${s}.00${tier}`);

/** 依頼を始め、ガルドロスを原点の前に置いて、噛みつき（威力 24）だけを使わせる。相手は正面 3.4m。 */
function biteArena(questId: string, armorIds: string[] = []): Simulation {
  const sim = new Simulation(content, baseOptions({ questId, armorIds }));
  const m = sim.monsters[0]!;
  m.pos = { x: 0, y: 0, z: 10 };
  m.prevPos = { ...m.pos };
  m.yaw = Math.PI;
  m.prevYaw = Math.PI;
  m.aware = true;
  m.cooldown = 0;
  for (const c of m.def.ai.choices) if (c.actionId !== `${G}bite`) m.moveCooldowns[c.actionId] = 1e9;
  sim.player.pos = { x: 0, y: 0, z: 10 - 3.4 };
  sim.player.prevPos = { ...sim.player.pos };
  return sim;
}
/** 最初の 1 発で受けたダメージ */
function firstBite(sim: Simulation): number {
  for (let i = 0; i < 400; i++) {
    sim.step(frame());
    const hurt = sim.drainEvents().find((e): e is Extract<SimEvent, { type: 'player_hurt' }> => e.type === 'player_hurt');
    if (hurt) return hurt.damage;
  }
  throw new Error('噛みつきが当たらなかった');
}

/** ★3 の緊急（v0.110.0。D-219）。★4 の依頼は、この 2 件の後 */
const URGENT = ['quest.veilarn.r1', 'quest.ignavorg.r1'];

describe('段階のデータ', () => {
  it('段階は 4 つ（初級・中級・上級・極級）。初級の倍率はすべて 1', () => {
    const ranks = [...content.ranks.values()].sort((a, b) => a.order - b.order);
    expect(ranks.map((r) => r.name)).toEqual(['初級', '中級', '上級', '極級']);
    expect(ranks[0]!.monster).toEqual({ hpScale: 1, partScale: 1, attackScale: 1, cooldownScale: 1 });
  });

  it('ガルドロスの依頼は段階ごとに 1 件。上の段階は、1 つ下の依頼の達成が条件。初級の狩りは、星の進め方（v0.118.0。D-227）の表で開く', () => {
    expect(QUESTS.map((id) => content.quests.get(id)!.rankId)).toEqual(['rank.1', 'rank.2', 'rank.3', 'rank.4']);
    // 初級の「岩場の足音」は ★2 へ上がる緊急（★1 の幼体の群れの後）。上の級は、1 つ下の段（v0.118.0 で星の関所 starGates を外した）
    expect(QUESTS.map((id) => content.quests.get(id)!.requires ?? [])).toEqual([['quest.galdros_juv.r1'], ['quest.basin.003'], ['quest.basin.r2.001'], ['quest.basin.r3.001']]);
    // 初級の狩り: 星 N の緊急は、星 N-1 の狩りと緊急の全部の後。星 N のほかの依頼は、星 N の緊急の後
    const R1: Record<string, string[]> = {
      'quest.galdros_juv.r1': [],
      'quest.basin.003': ['quest.galdros_juv.r1'],
      'quest.spinegale_juv.r1': ['quest.basin.003'], 'quest.spinegale.r1': ['quest.basin.003'], 'quest.frostald.r1': ['quest.basin.003'], 'quest.venolka.r1': ['quest.basin.003'],
      'quest.borgam.r1': ['quest.basin.003', 'quest.spinegale_juv.r1', 'quest.spinegale.r1', 'quest.frostald.r1', 'quest.venolka.r1'],
      'quest.delvas.r1': ['quest.borgam.r1'], 'quest.alvoda.r1': ['quest.borgam.r1'], 'quest.gravants.r1': ['quest.borgam.r1'], 'quest.grabog.r1': ['quest.borgam.r1'], 'quest.spinegale.r1.twin': ['quest.borgam.r1'],
      'quest.veilarn.r1': ['quest.borgam.r1', 'quest.delvas.r1', 'quest.alvoda.r1', 'quest.gravants.r1', 'quest.grabog.r1', 'quest.spinegale.r1.twin'],
      'quest.ignavorg.r1': ['quest.borgam.r1', 'quest.delvas.r1', 'quest.alvoda.r1', 'quest.gravants.r1', 'quest.grabog.r1', 'quest.spinegale.r1.twin'],
      'quest.rimegale.r1': URGENT, 'quest.aragnel.r1': URGENT, 'quest.narvarg.r1': URGENT,
      'quest.durgand.r1': URGENT, 'quest.nazrok.r1': URGENT, 'quest.skorva.r1': URGENT, 'quest.balkadon.r1': URGENT,
      // v0.123.0: ★5 へ上がる緊急のムルガントは、★4 の狩り 7 件と ★4 の緊急 2 件の後
      'quest.murgant.r1': [...URGENT, 'quest.rimegale.r1', 'quest.aragnel.r1', 'quest.narvarg.r1', 'quest.durgand.r1', 'quest.nazrok.r1', 'quest.skorva.r1', 'quest.balkadon.r1'],
      // ★6 の 2 種（v0.124.0。D-233）: ★6 へ上がる緊急（看板モンスターの撃退。準備中）の後
      'quest.lamelzard.r1': ['plan.flagship.repel'], 'quest.organos.r1': ['plan.flagship.repel'],
    };
    const hunts1 = [...content.quests.values()].filter((q) => q.kind !== 'gather' && q.rankId === 'rank.1');
    expect(hunts1.map((q) => q.id).sort()).toEqual(Object.keys(R1).sort());
    for (const q of hunts1) expect(q.requires ?? [], q.id).toEqual(R1[q.id]);
    // 群れの依頼（targets）は、幼体 2 種（v0.118.0）
    expect(hunts1.filter((q) => q.targets).map((q) => [q.id, q.targets])).toEqual([
      ['quest.galdros_juv.r1', [{ monsterId: 'monster.galdros_juv', count: 3 }]],
      ['quest.spinegale_juv.r1', [{ monsterId: 'monster.spinegale_juv', count: 4 }]],
    ]);
    // 上の級（いまは受付から隠している）: 級を開く依頼は、ガルドロスの 1 つ下の段の依頼と、自分の 1 つ下の依頼
    const others = [...content.quests.values()].filter((q) => q.kind !== 'gather' && q.targetMonsterId !== 'monster.galdros');
    expect(content.quests.get('quest.rimegale.r2')!.requires).toEqual(['quest.spinegale.r2']);
    const upper = others.filter((q) => q.rankId !== 'rank.1' && q.targetMonsterId !== 'monster.rimegale');
    expect(upper.every((q) => q.hidden)).toBe(true);
    expect(upper.map((q) => q.id).sort()).toEqual(['quest.alvoda.r2', 'quest.alvoda.r3', 'quest.aragnel.r2', 'quest.aragnel.r3', 'quest.balkadon.r2', 'quest.balkadon.r3', 'quest.borgam.r2', 'quest.borgam.r3', 'quest.delvas.r2', 'quest.delvas.r3', 'quest.durgand.r2', 'quest.durgand.r3', 'quest.frostald.r2', 'quest.frostald.r3', 'quest.grabog.r2', 'quest.grabog.r3', 'quest.gravants.r2', 'quest.gravants.r3', 'quest.ignavorg.r2', 'quest.ignavorg.r3', 'quest.lamelzard.r2', 'quest.lamelzard.r3', 'quest.murgant.r2', 'quest.murgant.r3', 'quest.narvarg.r2', 'quest.narvarg.r3', 'quest.nazrok.r2', 'quest.nazrok.r3', 'quest.organos.r2', 'quest.organos.r3', 'quest.skorva.r2', 'quest.skorva.r3', 'quest.spinegale.r2', 'quest.spinegale.r3', 'quest.veilarn.r2', 'quest.veilarn.r3', 'quest.venolka.r2', 'quest.venolka.r3']);
    const gate: Record<string, string> = { 'rank.2': 'quest.basin.003', 'rank.3': 'quest.basin.r2.001', 'rank.4': 'quest.basin.r3.001' };
    const wyvern = (q: { id: string; rankId: string }): string[] => ((q.id.startsWith('quest.veilarn.') || q.id.startsWith('quest.ignavorg.')) && q.rankId === 'rank.2' ? URGENT : []);
    for (const q of upper) expect([...new Set(q.requires)].sort(), q.id).toEqual([gate[q.rankId], ...(q.id.startsWith('quest.veilarn.') || q.id.startsWith('quest.ignavorg.') || q.id.startsWith('quest.aragnel.') || q.id.startsWith('quest.narvarg.') || /^quest\.(durgand|nazrok|skorva|balkadon|murgant)\./.test(q.id)) && q.rankId === 'rank.2' ? [] : [`${q.id.slice(0, q.id.lastIndexOf('.r'))}.r${Number(q.rankId.split('.')[1]) - 1}`], ...wyvern(q)].filter((x, i, a) => a.indexOf(x) === i).sort());
    // 狩らない依頼（盆地の 5 件は、初級・最初から受けられる。v0.27.0。ほかは地域の採取）
    const errands = [...content.quests.values()].filter((q) => q.kind === 'gather' && !q.gather?.fieldGathering);
    for (const q of errands) expect([q.rankId, q.requires ?? []]).toEqual(['rank.1', []]);
    expect([content.quests.size, errands.length]).toEqual([155, 5]); // v0.124.0: ★6 の 2 種 × 3 級。v0.123.0: ムルガントの 3 件。v0.119.0: ★4 の 4 種の 3 件ずつ。v0.112.0: ★4 のアラグネルの 2 件。v0.118.0: ナルヴァーグの 2 件。v0.118.0: 幼体 2・リムゲイルとアラグネルとナルヴァーグの初級
  });

  it('段階ごとに、その段階からしか出ない素材が 2 つずつある。初級の 4 種は初級から出る', () => {
    const rankOf = materialRanks(content);
    // ガルドロスの素材
    const from = (order: number): string[] => [...rankOf].filter(([id, o]) => o === order && id.startsWith('mat.galdros.')).map(([id]) => content.materials.get(id)!.name).sort();
    // ガルドロスのほかで、初級から出る素材: 127（採集と採掘・地域の採取・スパインゲイルとフロストアルドの初級の素材。
    // v0.75.0 で、白紙にした 19 種の素材 67（大型 11 種 44・幼体 23）を外した）
    expect([...rankOf].filter(([id, o]) => !id.startsWith('mat.galdros.') && o === 1)).toHaveLength(15 + 19 * 5 + 6 + 11 + 6 + 6 + 6 + 6 + 5 + 6 + 6 + 6 + 6 + 6 + 6 + 6 * 4 + 6 + 6 + 6); // v0.124.0: 最後の 6 + 6 は ★6 の雷套竜・轟管獣。その前の 6 は ★5 の緊急のムルガントの初級（v0.123.0）。その前の 6 * 4 は ★4 の 4 種の初級（v0.119.0）。その前の 6 + 6 + 6 は、初級の ★4 のリムゲイル・アラグネル・ナルヴァーグ（v0.118.0） // 最後の 6 + 6 は、★3 の緊急の 2 種（v0.110.0） // 最後の 6 は、ボルガム（v0.86.0）・デルヴァス（v0.88.0）・アルヴォーダ（v0.89.0）の初級の素材。5 はグラバンツ（v0.106.0）
    expect([...content.materials.keys()].filter((id) => /^mat\.(selvark|numeradon|bornakel|ashreia|lumisca|orglass|tengaro|verito|razmer|kirisave|velgait|kordopil|palseit|numaporon|chilumicana|kohalgis|mitogaron|yurtepica|hinasalv)\./.test(id))).toEqual([]);
    expect(from(1)).toEqual(['前脚甲', '岩殻片', '硬骨', '青銅晶脈'].sort());
    expect(from(2)).toEqual(['尾端晶', '脈岩殻'].sort());
    expect(from(3)).toEqual(['晶岩殻', '青銅晶塊'].sort());
    expect(from(4)).toEqual(['脈動晶芯', '輝岩殻'].sort());
    // 畜産物だけは狩猟報酬ではなく、里の飼育・給餌・回収で入手する。
    // その他の全素材は引き続き依頼経由で入手可能でなければならない。
    const livestockProducts = Object.values(ANIMALS).map(a => a.product).sort();
    expect([...content.materials.keys()].filter(id => !rankOf.has(id)).sort()).toEqual(livestockProducts);
    expect(rankOf.size + livestockProducts.length).toBe(content.materials.size);
  });

  it('その段階の素材は、切らなくても壊さなくても手に入る（本体の剥ぎ取りか報酬に入っている）', () => {
    const rankOf = materialRanks(content);
    for (const id of QUESTS) {
      const q = content.quests.get(id)!;
      const order = content.ranks.get(q.rankId)!.order;
      const loot = lootForQuest(content, q)!;
      const plain = new Set([...loot.carve.table.map((e) => e.itemId), ...(q.rewards?.items ?? []).map((s) => s.itemId)]);
      for (const [mat, o] of rankOf) if (o === order && mat.startsWith('mat.galdros.')) expect(plain.has(mat), `${id}: ${mat}`).toBe(true);
      // 上の段階の素材が、下の段階の依頼に混ざっていない
      for (const mat of questMaterials(content, q)) expect(rankOf.get(mat)!, `${id}: ${mat}`).toBeLessThanOrEqual(order);
    }
  });
});

describe('段階が上の個体', () => {
  it('初級の個体は、元の定義そのまま（同じオブジェクト）', () => {
    const def = content.monsters.get('monster.galdros')!;
    expect(scaleMonsterDef(def, content.ranks.get('rank.1')!)).toBe(def);
    expect(new Simulation(content, baseOptions({ questId: QUESTS[0] })).monsters[0]!.def).toBe(def);
  });

  it('中級: 体力 2430、怒りの必要量 608、頭の耐久 297、尾の切断 351。元の定義は変えない', () => {
    const def = content.monsters.get('monster.galdros')!;
    const before = JSON.stringify(def);
    const d = scaleMonsterDef(def, content.ranks.get('rank.2')!);
    expect(d.hp).toBe(2430);
    expect(d.rage!.threshold).toBe(608);
    const part = (id: string) => d.parts.find((p) => p.id === id)!;
    expect(part('head').breakDurability).toBe(297);
    expect(part('head').flinch).toMatchObject({ threshold: 243, growth: 81 });
    expect(part('tail').sever!.threshold).toBe(351);
    expect(part('tail').breakDurability).toBeNull();
    expect(d.ai.cooldownTicks).toEqual(def.ai.cooldownTicks.map((v) => Math.round(v * 0.9)));
    // 肉質・形・技・捕獲の割合は変わらない
    expect(part('head').hitzone).toEqual(def.parts.find((p) => p.id === 'head')!.hitzone);
    expect(d.ai.choices).toBe(def.ai.choices);
    expect(d.capture).toBe(def.capture);
    expect(JSON.stringify(def)).toBe(before);
  });

  it('依頼ごとの体力は 1800 / 2430 / 3240 / 4320、与えるダメージの倍率は 1 / 1.3 / 1.65 / 2.05', () => {
    const sims = QUESTS.map((id) => new Simulation(content, baseOptions({ questId: id })));
    expect(sims.map((s) => s.monsters[0]!.hp)).toEqual([1800, 2430, 3240, 4320]);
    expect(sims.map((s) => s.monsterAttackScale)).toEqual([1, 1.3, 1.65, 2.05]);
    expect(sims.map((s) => s.rank!.name)).toEqual(['初級', '中級', '上級', '極級']);
    // 訓練場には段階が無い
    expect(new Simulation(content, baseOptions()).rank).toBeNull();
  });

  it('同じ噛みつきが、段階で重くなる: 24 → 31 → 39 → 49（里の装束）', () => {
    expect(QUESTS.map((id) => firstBite(biteArena(id)))).toEqual([24, 31, 39, 49]);
  });

  it('弱った合図（捕獲できる体力）は、その個体の体力の 25%', () => {
    const sim = new Simulation(content, baseOptions({ questId: QUESTS[3] }));
    const m = sim.monsters[0]!;
    expect(m.def.hp * m.def.capture!.hpRatio).toBe(1080);
  });

  it('上の段階でも、同じ入力なら同じ結果になる（決定論）', () => {
    const play = (): string => {
      const sim = biteArena(QUESTS[3]);
      for (let i = 0; i < 600; i++) sim.step(frame());
      return sim.hash();
    };
    expect(play()).toBe(play());
  });
});

describe('防具による軽減', () => {
  it('防御力の合計: 部位ごとに 1 つだけ数える。知らない ID は数えない', () => {
    expect(totalDefense(content, [])).toBe(0);
    expect(totalDefense(content, set(2))).toBe(30);
    expect(totalDefense(content, [...set(2), 'armor.head.005', 'armor.head.099'])).toBe(24 + 30);
    expect(defenseScale(content, 0)).toBe(1);
    expect(defenseScale(content, 100)).toBe(0.5);
  });

  it('里の装束（防御力 0）なら、防具を渡さない時と 1 tick も変わらない', () => {
    const a = biteArena(QUESTS[0]), b = biteArena(QUESTS[0], set(1));
    for (let i = 0; i < 400; i++) {
      a.step(frame());
      b.step(frame());
    }
    expect(b.hash()).toBe(a.hash());
    expect(b.player.hp).toBeLessThan(100);
  });

  it('初級の噛みつき 24 は、岩殻 18 / 脈殻 14 / 晶殻 11 / 輝殻 9 に減る', () => {
    expect([2, 3, 4, 5].map((t) => firstBite(biteArena(QUESTS[0], set(t))))).toEqual([18, 14, 11, 9]);
  });

  it('1 つ下の段の防具で上の段階へ行くと、初級を里の装束で受けるのとほぼ同じ（24 ± 1）', () => {
    const d = [1, 2, 3].map((i) => firstBite(biteArena(QUESTS[i]!, set(i + 1))));
    for (const v of d) expect(Math.abs(v - 24)).toBeLessThanOrEqual(1);
  });

  it('訓練場の標的の攻撃にも効く', () => {
    const sim = new Simulation(content, baseOptions({ armorIds: set(5) }));
    expect(sim.defense).toBe(150);
    expect(sim.defenseScale).toBe(0.4);
  });
});

describe('段階ごとの素材の抽選', () => {
  it('中級の個体を倒して剥ぎ取ると、中級の表から出る（初級の表ではない）', () => {
    const table = (questId: string): string[] => {
      const sim = new Simulation(content, baseOptions({ questId }));
      const m = sim.monsters[0]!;
      m.aware = true;
      m.hp = 1;
      sim.player.drawn = true;
      // 討伐の確定は simulation に任せる（体力を 0 にして 1 tick 進める）
      m.hp = 0;
      m.dead = true;
      const out: string[] = [];
      for (let i = 0; i < 30 && sim.hunt!.phase === 'active'; i++) sim.step(frame());
      for (let i = 0; i < 3; i++) sim.carve('body');
      for (const l of sim.hunt!.loot) out.push(l.itemId);
      return out;
    };
    const r1 = new Set(lootForQuest(content, content.quests.get(QUESTS[0])!)!.carve.table.map((e) => e.itemId));
    const r2 = new Set(lootForQuest(content, content.quests.get(QUESTS[1])!)!.carve.table.map((e) => e.itemId));
    expect(lootForQuest(content, content.quests.get(QUESTS[1])!)!.id).toBe('loot.galdros.r2');
    const got1 = table(QUESTS[0]), got2 = table(QUESTS[1]);
    expect(got1.length).toBe(3);
    expect(got2.length).toBe(3);
    for (const id of got1) expect(r1.has(id), id).toBe(true);
    for (const id of got2) expect(r2.has(id), id).toBe(true);
  });
});
