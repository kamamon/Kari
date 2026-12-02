// 海戦（v0.114.0。D-223。docs/spec.md の 49 章）
import { describe, expect, it } from 'vitest';
import { loadContent } from './helpers';
import { NavalSim, navalBot, IDLE_INPUT, NAVAL_TPS } from '../src/game/naval';
import { navalOpen, rankFinalQuests, rollNavalRewards } from '../src/data/naval';
import { craftRankOpen, newSave } from '../src/save/profile';

const runBot = (c: Awaited<ReturnType<typeof loadContent>>, seed: number) => {
  const sim = new NavalSim({ def: c.naval!, huntId: 'naval.aldoid.r2', seed });
  const limit = c.naval!.hunts[0]!.timeLimitSec * NAVAL_TPS + 600;
  for (let i = 0; i < limit && !(sim.result && sim.tick >= sim.endTick); i++) sim.step(navalBot(sim));
  return sim;
};

describe('海戦', () => {
  it('データが読めて、初級の最後の緊急を終えると開く', async () => {
    const c = await loadContent();
    expect(c.naval?.hunts.map((h) => h.id)).toEqual(['naval.aldoid.r2']);
    const finals = rankFinalQuests(c, 'rank.1').map((q) => q.id).sort();
    // v0.123.0: 初級の最後の緊急は、★5 へ上がる緊急のムルガント（★6 の看板の撃退は、まだ準備中なので数えない）
    expect(finals).toEqual(['quest.murgant.r1']);
    const doc = { progress: { questClears: {} as Record<string, number> } };
    expect(navalOpen(doc, c)).toBe(false);
    doc.progress.questClears['quest.veilarn.r1'] = 1;
    doc.progress.questClears['quest.ignavorg.r1'] = 1;
    expect(navalOpen(doc, c)).toBe(false);
    doc.progress.questClears['quest.murgant.r1'] = 1;
    expect(navalOpen(doc, c)).toBe(true);
  });

  it('自動の操縦で狩れる（同じ seed は同じ結果）', async () => {
    const c = await loadContent();
    const results: string[] = [];
    for (const seed of [1, 2, 3, 4, 5, 6]) {
      const sim = runBot(c, seed);
      results.push(`${seed}:${sim.result}:${Math.round(sim.tick / 60)}s:hull${sim.ship.hull}:hp${sim.mon.hp}:broken=${sim.broken.join('/')}:${JSON.stringify(sim.stats)}`);
    }
    expect(results.filter((r) => r.includes(':success:')).length, results.join('\n')).toBeGreaterThanOrEqual(4);
    const a = runBot(c, 3), b = runBot(c, 3);
    expect(a.hash()).toBe(b.hash());
  });

  it('何もしなければ、時間切れか大破で終わる', async () => {
    const c = await loadContent();
    const sim = new NavalSim({ def: c.naval!, huntId: 'naval.aldoid.r2', seed: 9 });
    for (let i = 0; i < 21 * 60 * NAVAL_TPS && !sim.result; i++) sim.step(IDLE_INPUT);
    expect(['fail', 'timeout']).toContain(sim.result);
  });

  it('報酬は seed で決まり、部位を壊すと増える。装備は中級の中盤で、素材は海で手に入る', async () => {
    const c = await loadContent();
    const h = c.naval!.hunts[0]!;
    const a = rollNavalRewards(h, [], 7), b = rollNavalRewards(h, ['head', 'fin', 'tail'], 7);
    const count = (r: typeof a) => r.items.reduce((n, s) => n + s.count, 0);
    expect(count(b)).toBe(count(a) + 6);
    expect(rollNavalRewards(h, [], 7)).toEqual(a);
    const blade = c.weapons.get('weapon.heavy_blade.aldoid.r2')!;
    const mid = [...c.weapons.values()].filter((w) => w.rankId === 'rank.2' && w.family === 'heavy_blade').map((w) => w.attack).sort((x, y) => x - y);
    // 中盤 = 下から 3 割より上（v0.123.0: ★4・★5 の系列（攻撃 102〜104）が増えたので、4 割から 3 割へ）
    expect(blade.attack).toBeGreaterThanOrEqual(mid[Math.floor(mid.length * 0.3)]!);
    expect(blade.attack).toBeLessThanOrEqual(mid[mid.length - 1]!);
    const doc = newSave(c, { now: '2026-12-01T00:00:00Z', appVersion: 'test', contentVersion: 'test' });
    doc.progress.questClears['quest.basin.003'] = 1;
    doc.progress.questClears['quest.spinegale.r1'] = 1;
    expect(craftRankOpen(doc, c, c.recipes.get('recipe.craft.weapon.aldoid.heavy_blade.r2')!)).toBe(true);
  });
});
