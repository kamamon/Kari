// 大型を同時に何体も狩る依頼（v0.108.0。依頼の targetCount。docs/spec.md の 44 章）。
// ★3「疾棘、二つの影」= スパインゲイル 2 頭: 2 体が別のエリアに出る・1 体を倒しても続く・倒した体はその場で剥ぎ取れる・2 体目の尾は別の鍵・
// 全部を倒すか捕獲して達成・捕獲と討伐が混ざっても達成・データの検査。
import { beforeAll, describe, expect, it } from 'vitest';
import type { Content, QuestDef } from '../src/data/schemas';
import { crossCheck } from '../src/data/validators';
import { applyDamageToMonster } from '../src/game/monster';
import { Simulation } from '../src/game/sim';
import { questGoal } from '../src/ui/targets';
import { baseOptions, frame, loadContent } from './helpers';

const Q = 'quest.spinegale.r1.twin';
let content: Content;
beforeAll(async () => {
  content = await loadContent();
});

describe('大型を 2 体狩る依頼', () => {
  it('★3・初級・2 頭。★3 へ上がる緊急（ボルガム）の後に受けられる（v0.118.0）。目標の文に頭数', () => {
    const q = content.quests.get(Q)!;
    expect(q.board?.stars).toBe(3);
    expect(q.rankId).toBe('rank.1');
    expect(q.targetCount).toBe(2);
    expect(q.requires).toEqual(['quest.borgam.r1']);
    expect(questGoal(content, q, true)).toBe('疾棘竜 スパインゲイル 2 頭の狩猟');
  });

  it('2 体が、別々のエリアに出る（どちらも巡り、どちらも標的）。1 つの狩場では、横に離れて出る', () => {
    const arena = new Simulation(content, baseOptions({ questId: Q }));
    expect(arena.bigs).toHaveLength(2);
    expect(Math.hypot(arena.bigs[0]!.pos.x - arena.bigs[1]!.pos.x, arena.bigs[0]!.pos.z - arena.bigs[1]!.pos.z)).toBeGreaterThan(4);
    const sim = new Simulation(content, baseOptions({ questId: Q, field: true }));
    expect(sim.bigs).toHaveLength(2);
    expect(sim.multi).toBe(true);
    const [a, b] = sim.bigs;
    expect(a!.def.id).toBe('monster.spinegale');
    expect(b!.def.id).toBe('monster.spinegale');
    expect(a!.id).not.toBe(b!.id);
    expect(a!.roam?.areaId).toBeTruthy();
    expect(b!.roam?.areaId).toBeTruthy();
    expect(a!.roam!.areaId).not.toBe(b!.roam!.areaId);
    expect(sim.livingTargets()).toEqual([a, b]);
    expect(b!.hp).toBe(1450);
  });

  it('1 体を倒しても続き、その体はその場で剥ぎ取れる。2 体目で達成。2 体目の切った尾は別の鍵で剥ぎ取れる', () => {
    const sim = new Simulation(content, baseOptions({ questId: Q }));
    const a = sim.bigs[0]!, b = sim.bigs[1]!;
    applyDamageToMonster(a, 0, a.hp + 1, 'cut', sim);
    sim.step(frame());
    expect(sim.hunt?.phase).toBe('active');
    expect(sim.bigsDone()).toBe(1);
    expect(sim.livingTargets()).toEqual([b]);
    // 倒した 1 体目のそばで、納刀していれば剥ぎ取れる
    sim.player.drawn = false;
    sim.player.pos = { x: a.pos.x + a.def.bodyRadius + 0.5, y: a.pos.y, z: a.pos.z };
    expect(sim.carveTarget()).toBe(`body:${a.id}`);
    sim.carve(`body:${a.id}`);
    expect(sim.hunt!.loot.at(-1)?.source).toBe('carve');
    expect(sim.hunt!.loot.at(-1)?.itemId).toMatch(/^mat\.spinegale\./);
    // 2 体目: 尾を切ってから倒す
    const tail = b.def.parts.findIndex((p) => p.id === 'tail');
    applyDamageToMonster(b, tail, b.def.parts[tail]!.sever!.threshold + 1, 'cut', sim);
    expect(sim.severedAt[`tail@${b.id}`]).toBeDefined();
    expect(sim.severedAt.tail).toBeUndefined();
    applyDamageToMonster(b, 0, b.hp + 1, 'cut', sim);
    sim.step(frame());
    expect(sim.hunt?.phase).toBe('success');
    expect(sim.hunt?.reason).toBe('slay');
    expect(sim.hunt!.carves[`tail@${b.id}`]).toBeGreaterThan(0);
    expect(sim.hunt!.carves[`body:${b.id}`]).toBeGreaterThan(0);
    expect(sim.hunt!.carves.body).toBeUndefined();
    sim.carve(`tail@${b.id}`);
    expect(sim.hunt!.loot.at(-1)?.source).toBe('severed:tail');
  });

  it('捕獲と討伐が混ざっても達成（全部を捕獲した時だけ、捕獲の終わり方）', () => {
    const sim = new Simulation(content, baseOptions({ questId: Q }));
    const [a, b] = sim.bigs;
    a!.captured = true;
    sim.step(frame());
    expect(sim.hunt?.phase).toBe('active');
    applyDamageToMonster(b!, 0, b!.hp + 1, 'cut', sim);
    sim.step(frame());
    expect(sim.hunt?.phase).toBe('success');
    expect(sim.hunt?.reason).toBe('slay');
    const all = new Simulation(content, baseOptions({ questId: Q }));
    for (const m of all.bigs) m.captured = true;
    all.step(frame());
    expect(all.hunt?.reason).toBe('capture');
  });

  it('1 体の依頼は、これまでどおり（bigs は 1 つ・multi ではない）', () => {
    const sim = new Simulation(content, baseOptions({ questId: 'quest.spinegale.r1' }));
    expect(sim.bigs).toHaveLength(1);
    expect(sim.multi).toBe(false);
  });

  it('データの検査: targetCount は 2〜3、群れの依頼と一緒に使わない', () => {
    const q = content.quests.get(Q)!;
    const check = (patch: Partial<QuestDef>): string[] => {
      const quests = new Map(content.quests);
      quests.set(Q, { ...q, ...patch });
      const errors: string[] = [];
      crossCheck({ ...content, quests }, errors);
      return errors.filter((e) => e.includes(Q));
    };
    expect(check({})).toEqual([]);
    expect(check({ targetCount: 4 }).join()).toMatch(/targetCount は 2〜3/);
    expect(check({ targets: [{ monsterId: 'monster.spinegale', count: 2 }] }).join()).toMatch(/一緒に使わない/);
  });
});
