// 初級の星の進め方（v0.118.0。docs/spec.md の 52 章。D-227）。
// 利用者の指示（2026-12-01）: ★1 = 採集・採掘・納品と幼体の群れ / ★2 へ上がる緊急 = ガルドロス / ★2 = 幼体の群れ・スパインゲイル・フロストアルド・ヴェノルカ /
// ★3 へ上がる緊急 = ボルガム / ★3 = デルヴァス・アルヴォーダ・グラバンツ・グラボッグ・スパインゲイル 2 頭 / ★4 へ上がる緊急 = 飛竜 2 体（両方） /
// ★5 へ上がる緊急 = ムルガント（準備中）/ ★6 へ上がる緊急 = 看板モンスターの撃退（準備中）。緊急は上がった先の星に属する。中級から上は、いったん隠す。
import { beforeAll, describe, expect, it } from 'vitest';
import { applyProgression, hunterStars, nextPromotion } from '../src/data/progression';
import type { Content, QuestBoardDef } from '../src/data/schemas';
import { applyDamageToMonster } from '../src/game/monster';
import { Simulation } from '../src/game/sim';
import { newSave, questUnlocked } from '../src/save/profile';
import { receptionGroups } from '../src/ui/questReception';
import { baseOptions, frame, loadContent } from './helpers';

let c: Content;
beforeAll(async () => { c = await loadContent(); });
const stamp = { now: '2026-12-01T00:00:00Z', appVersion: 'test', contentVersion: 'test' };
const clone = <T>(v: T): T => JSON.parse(JSON.stringify(v)) as T;

const STEPS: [number, string[], string[]][] = [
  [1, [], ['quest.galdros_juv.r1']],
  [2, ['quest.basin.003'], ['quest.spinegale_juv.r1', 'quest.spinegale.r1', 'quest.frostald.r1', 'quest.venolka.r1']],
  [3, ['quest.borgam.r1'], ['quest.delvas.r1', 'quest.alvoda.r1', 'quest.gravants.r1', 'quest.grabog.r1', 'quest.spinegale.r1.twin']],
  [4, ['quest.veilarn.r1', 'quest.ignavorg.r1'], ['quest.rimegale.r1', 'quest.aragnel.r1', 'quest.narvarg.r1', 'quest.durgand.r1', 'quest.nazrok.r1', 'quest.skorva.r1', 'quest.balkadon.r1']], // v0.119.0: ★4 の 4 種（D-228）
  [5, ['quest.murgant.r1'], []], // v0.123.0: ★5 へ上がる緊急 = 菌甲獣ムルガント（D-232）。★5 のほかの依頼は、これから
  [6, ['plan.flagship.repel'], ['quest.lamelzard.r1', 'quest.organos.r1']], // v0.124.0（D-233）: ★6 の 2 種。緊急ができるまで開かない
];

describe('初級の星の進め方', () => {
  it('表は利用者の指示のとおり。緊急は、上がった先の星の一覧に出る', () => {
    const p = c.board.progression!;
    expect(p.rankId).toBe('rank.1');
    expect(p.hiddenRanks).toEqual(['rank.2', 'rank.3', 'rank.4']);
    expect(p.steps.map((s) => [s.stars, s.urgent, s.quests])).toEqual(STEPS);
    for (const [stars, urgent, quests] of STEPS) {
      for (const id of urgent) if (c.quests.has(id)) expect([c.quests.get(id)!.board!.stars, c.quests.get(id)!.board!.lane], id).toEqual([stars, 'urgent']);
      for (const id of quests) expect(c.quests.get(id)!.board!.stars, id).toBe(stars);
    }
    expect(p.plans.map((x) => x.target)).toEqual(['鳴天竜 オルゼリオン（看板モンスター）']); // v0.123.0: ムルガントは準備中から外れた
  });

  it('新しい保存から順に達成すると、狩人の星が上がり、その星の依頼がまとめて開く。緊急は両方そろって初めて星が上がる', () => {
    const doc = newSave(c, stamp);
    const open = (id: string): boolean => questUnlocked(doc, c.quests.get(id)!);
    const clear = (id: string): void => { doc.progress.questClears[id] = 1; };
    expect(hunterStars(c, doc.progress.questClears)).toBe(1);
    // ★1: 採集・採掘・納品と、幼体の群れは最初から。★2 の緊急は、まだ
    expect(['quest.galdros_juv.r1', 'quest.gather.001', 'quest.mine.001', 'quest.delivery.001'].every(open)).toBe(true);
    expect(open('quest.basin.003')).toBe(false);
    expect(nextPromotion(c, doc.progress.questClears)).toEqual({ stars: 2, urgent: [{ id: 'quest.basin.003', name: '岩場の足音', done: false, plan: false }] });
    clear('quest.galdros_juv.r1');
    expect(open('quest.basin.003')).toBe(true);
    expect(open('quest.spinegale.r1')).toBe(false);
    clear('quest.basin.003');
    expect(hunterStars(c, doc.progress.questClears)).toBe(2);
    expect(STEPS[1]![2].every(open)).toBe(true);
    // ★3 の緊急は、★2 の狩りを全部終えてから（1 つでも残っていれば出ない）
    for (const id of STEPS[1]![2].slice(0, -1)) clear(id);
    expect(open('quest.borgam.r1')).toBe(false);
    clear('quest.venolka.r1');
    expect(open('quest.borgam.r1')).toBe(true);
    expect(STEPS[2]![2].some(open)).toBe(false);
    clear('quest.borgam.r1');
    expect(hunterStars(c, doc.progress.questClears)).toBe(3);
    expect(STEPS[2]![2].every(open)).toBe(true);
    for (const id of STEPS[2]![2]) clear(id);
    // ★4 へ上がる緊急 2 件。片方では上がらない
    expect(['quest.veilarn.r1', 'quest.ignavorg.r1'].every(open)).toBe(true);
    clear('quest.veilarn.r1');
    expect(hunterStars(c, doc.progress.questClears)).toBe(3);
    expect(open('quest.rimegale.r1')).toBe(false);
    expect(nextPromotion(c, doc.progress.questClears)!.urgent.map((u) => [u.name, u.done])).toEqual([['重霧の白き翼', true], ['燠脈を焦がす焔殻', false]]);
    clear('quest.ignavorg.r1');
    expect(hunterStars(c, doc.progress.questClears)).toBe(4);
    expect(STEPS[3]![2].every(open)).toBe(true);
    // ★5 へ上がる緊急（v0.123.0 = ムルガント）は、★4 の依頼を全部終えると開く
    expect(open('quest.murgant.r1')).toBe(false);
    for (const id of STEPS[3]![2]) clear(id);
    expect(hunterStars(c, doc.progress.questClears)).toBe(4);
    expect(open('quest.murgant.r1')).toBe(true);
    expect(nextPromotion(c, doc.progress.questClears)).toEqual({ stars: 5, urgent: [{ id: 'quest.murgant.r1', name: '胞子に煙る洞庭', done: false, plan: false }] });
    clear('quest.murgant.r1');
    expect(hunterStars(c, doc.progress.questClears)).toBe(5);
    // ★6 へ上がる緊急（看板の撃退）は準備中: 星は 5 のまま
    expect(nextPromotion(c, doc.progress.questClears)).toEqual({ stars: 6, urgent: [{ id: 'plan.flagship.repel', name: '看板モンスターの撃退', done: false, plan: true }] });
  });

  it('受付: 初級に星 1〜6、準備中の 1 件（v0.123.0 でムルガントが入った）は「準備中」の行。中級・上級・極級の受付は空（データは残してある）', () => {
    const g = receptionGroups(c, 'rank.1');
    expect(g.map((x) => x.stars)).toEqual([1, 2, 3, 4, 5, 6]);
    expect(g.at(-1)!.entries.map((e) => [e.kind, e.id])).toEqual([['plan', 'plan.flagship.repel'], ['quest', 'quest.lamelzard.r1'], ['quest', 'quest.organos.r1']]);
    for (const r of ['rank.2', 'rank.3', 'rank.4']) expect(receptionGroups(c, r)).toEqual([]);
    expect(c.quests.get('quest.basin.r2.001')!.hidden).toBe(true);
  });

  it('表の誤りは、読み込みで断る（狩りの依頼の置き忘れ・2 か所・違う級の依頼・抜けた星）。緊急が準備中の星の依頼は、準備中の id を条件にする（v0.124.0）', () => {
    const run = (fn: (b: QuestBoardDef) => void): string[] => {
      const board = clone(c.board);
      fn(board);
      const quests = new Map([...c.quests].map(([id, q]) => [id, clone(q)]));
      return applyProgression({ quests, ranks: c.ranks, board });
    };
    expect(run(() => {})).toEqual([]);
    expect(run((b) => { b.progression!.steps[3]!.quests.pop(); }).join('\n')).toContain('quest.balkadon.r1 が、どの星にも無い');
    expect(run((b) => { b.progression!.steps[2]!.quests.push('quest.spinegale.r1'); }).join('\n')).toContain('quest.spinegale.r1 が 2 か所にある');
    expect(run((b) => { b.progression!.steps[5]!.quests.push('quest.basin.r2.001'); }).join('\n')).toContain('級 rank.2 が、進め方の級と違う');
    expect(c.quests.get('quest.organos.r1')!.requires).toEqual(['plan.flagship.repel']);
    expect(run((b) => { b.progression!.steps.splice(2, 1); }).join('\n')).toContain('星は 1 から順に');
    expect(run((b) => { b.progression!.steps[1]!.urgent = ['quest.gather.001']; }).join('\n')).toContain('緊急 quest.gather.001 は狩りの依頼にする');
  });
});

describe('幼体の群れ（★1 ガルドロス・★2 スパインゲイル）', () => {
  for (const [questId, monsterId, parent, count] of [
    ['quest.galdros_juv.r1', 'monster.galdros_juv', 'monster.galdros', 3],
    ['quest.spinegale_juv.r1', 'monster.spinegale_juv', 'monster.spinegale', 4],
  ] as const) {
    it(`${monsterId}: 群れで出て、親より小さい。標的の数を討伐すると達成し、1 頭ずつ剥ぎ取れる。捕獲はできない`, () => {
      const def = c.monsters.get(monsterId)!;
      expect([def.parentId, !!def.herd, def.captureAllowed]).toEqual([parent, true, false]);
      expect(def.scale! / (c.monsters.get(parent)!.scale ?? 1)).toBeLessThan(0.7);
      expect(def.ai.choices.every((ch) => ch.actionId.startsWith(`${monsterId}.`))).toBe(true);
      const q = c.quests.get(questId)!;
      expect([q.kind, q.targets]).toEqual(['slay', [{ monsterId, count }]]);
      const sim = new Simulation(c, baseOptions({ questId, field: true }));
      const herd = sim.monsters.filter((m) => m.def.id === monsterId);
      expect(herd.length).toBeGreaterThanOrEqual(count);
      expect(sim.monsters.filter((m) => !m.herd)).toEqual([]);
      for (const m of herd.slice(0, count)) {
        applyDamageToMonster(m, m.def.parts.findIndex((p) => p.id === 'body'), m.hp + 1, 'cut', sim);
        sim.step(frame());
      }
      expect([sim.hunt?.phase, sim.hunt?.reason]).toEqual(['success', 'slay']);
    });
  }
});
