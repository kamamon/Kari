// 属性の技と、狩人の属性やられ（v0.116.0。利用者の指示 2026-12-01「属性攻撃もするようにして」。D-224。docs/spec.md の 50 章）。
// - 属性の技: public/data/element_attacks.json に書いた技の当たりだけが、種の属性を持つ（噛みつき・尾などは物理だけ）。地面の判定は、属性を持つ種のもの全部
// - 属性やられ: 火 = 体力が減る（転がると減る）・水 = スタミナの戻りが遅い・雷 = 被弾で気絶がたまる・氷 = スタミナの減りが多い・風 = 足が重い・霧 = 会心が下がる
import { beforeAll, describe, expect, it } from 'vitest';
import type { Content, ElementId } from '../src/data/schemas';
import type { SimEvent } from '../src/game/events';
import { BLIGHT, applyBlight, resolveIncomingHit } from '../src/game/player';
import { Simulation } from '../src/game/sim';
import { Btn, baseOptions, frame, loadContent, press, run } from './helpers';

let c: Content;
beforeAll(async () => { c = await loadContent(); });
const hitWith = (sim: Simulation, element?: ElementId): SimEvent[] => {
  const p = sim.player;
  resolveIncomingHit(p, { attackerPos: { x: p.pos.x, y: 0, z: p.pos.z + 3 }, baseDamage: 10, guardable: false, guardCost: 0, reaction: 'flinch', ...(element ? { element } : {}) }, sim);
  return sim.drainEvents();
};

describe('属性の技（element_attacks.json）', () => {
  it('書いた技の当たりだけが、種の属性を持つ。属性の無い種の技は、どれも物理', () => {
    const el = (id: string): (string | undefined)[] => c.actions.get(id)!.hitWindows.map((h) => h.element);
    expect(el('monster.veilarn.breath')).toEqual(['mist']);
    expect(el('monster.veilarn.bite')).toEqual([undefined]);
    expect(el('monster.ignavorg.breath_triple')).toEqual(['fire', 'fire', 'fire']);
    expect(el('monster.borgam.thunder_slam').every((x) => x === 'thunder')).toBe(true);
    expect(el('monster.borgam.bite').every((x) => x === undefined)).toBe(true);
    expect(el('monster.alvoda.water_jet').every((x) => x === 'water')).toBe(true);
    expect(el('monster.rimegale.double_bite').every((x) => x === 'ice')).toBe(true);
    expect(el('monster.spinegale.double_bite').every((x) => x === undefined)).toBe(true);
    expect(el('monster.aragnel.gust')).toEqual(['wind']);
    for (const id of ['monster.galdros', 'monster.spinegale', 'monster.venolka', 'monster.delvas', 'monster.gravants']) {
      const acts = [...c.actions.values()].filter((a) => a.actionId.startsWith(`${id}.`));
      expect(acts.flatMap((a) => a.hitWindows).every((h) => !h.element), id).toBe(true);
    }
    // 属性を持つ種は、どれも属性の技を 1 つ以上持つ
    for (const m of c.monsters.values()) {
      if (!m.element) continue;
      const elemental = [...c.actions.values()].filter((a) => a.actionId.startsWith(`${m.id}.`) && (a.hitWindows.some((h) => h.element === m.element) || (a.hazards?.length ?? 0) > 0));
      expect(elemental.length, m.id).toBeGreaterThan(0);
    }
  });
});

describe('属性やられ', () => {
  it('属性の技に当たると付き、物理では付かない。新しい属性が前のものと入れ替わる。耐性が高いと付かない', () => {
    const sim = new Simulation(c, baseOptions());
    expect(hitWith(sim).some((e) => e.type === 'blight')).toBe(false);
    expect(sim.player.blight).toBeNull();
    sim.player.mode = 'free';
    expect(hitWith(sim, 'fire').find((e) => e.type === 'blight')).toEqual({ type: 'blight', kind: 'fire', on: true });
    expect(sim.player.blight).toEqual({ kind: 'fire', ticks: BLIGHT.fire.ticks });
    sim.player.mode = 'free';
    hitWith(sim, 'ice');
    expect(sim.player.blight?.kind).toBe('ice');
    // 耐性 15 以上は付かない（防具の値の代わりに、効き目の表を直に変える）
    const s2 = new Simulation(c, baseOptions());
    s2.gear.resist.water = 20;
    applyBlight(s2.player, 'water', s2);
    expect(s2.player.blight).toBeNull();
    s2.gear.resist.water = -15;
    applyBlight(s2.player, 'water', s2);
    expect(s2.player.blight?.ticks).toBe(Math.round(BLIGHT.water.ticks * 1.5));
  });

  it('火: 40 tick ごとに体力が 1 減り（1 は残す）、転がると残りが減る。時間が来ると消えて知らせる', () => {
    const sim = new Simulation(c, baseOptions());
    applyBlight(sim.player, 'fire', sim);
    const hp0 = sim.player.hp;
    run(sim, 60);
    expect(sim.player.hp).toBe(hp0 - 1);
    const left = sim.player.blight!.ticks;
    run(sim, 1, () => press(Btn.Dodge));
    expect(sim.player.blight!.ticks).toBeLessThanOrEqual(left - BLIGHT.fire.rollCut);
    const ev = run(sim, 600);
    expect(sim.player.blight).toBeNull();
    expect(ev).toContainEqual({ type: 'blight', kind: 'fire', on: false });
  });

  it('水: スタミナの戻りが遅い。氷: スタミナの減りが多い。風: 歩く速さが落ちる', () => {
    const regen = (el: ElementId | null): number => {
      const sim = new Simulation(c, baseOptions());
      sim.player.stamina = 20;
      if (el) applyBlight(sim.player, el, sim);
      run(sim, 120);
      return sim.player.stamina - 20;
    };
    expect(regen('water')).toBeCloseTo(regen(null) * BLIGHT.water.regenScale, 5);
    const roll = (el: ElementId | null): number => {
      const sim = new Simulation(c, baseOptions());
      if (el) applyBlight(sim.player, el, sim);
      run(sim, 1, () => press(Btn.Dodge));
      return 100 - sim.player.stamina;
    };
    expect(roll('ice')).toBeCloseTo(roll(null) * BLIGHT.ice.staminaScale, 5);
    const walk = (el: ElementId | null): number => {
      const sim = new Simulation(c, baseOptions());
      if (el) applyBlight(sim.player, el, sim);
      const z0 = sim.player.pos.z;
      run(sim, 60, () => frame({ moveX: 0, moveZ: 1 }));
      return sim.player.pos.z - z0;
    };
    expect(walk('wind') / walk(null)).toBeCloseTo(BLIGHT.wind.moveScale, 1);
  });

  it('雷: 雷やられの間に被弾すると、気絶がたまる（ためた値が増える）', () => {
    const sim = new Simulation(c, baseOptions());
    hitWith(sim);
    expect(sim.player.ailment.build.stun).toBe(0);
    sim.player.mode = 'free';
    applyBlight(sim.player, 'thunder', sim);
    hitWith(sim);
    expect(sim.player.ailment.build.stun).toBe(BLIGHT.thunder.stunPower);
  });
});
