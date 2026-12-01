// 砂潜蛇デルヴァス（v0.88.0。D-190〜D-192。docs/spec.md の 36 章）。体と動き・戦闘データの元は ChatGPT のモデル V1（Pull Request #59。tools/delvas）、
// 組み込み・砂に潜る仕組み・装備・威力の調整は Claude。利用者の指示（2026-11-29）「次のモンスター登録したので仕上げまでして」。
import { existsSync, readFileSync } from 'node:fs';
import { beforeAll, describe, expect, it } from 'vitest';
import type { ActionDef, Content } from '../src/data/schemas';
import { newRun } from '../src/game/action';
import type { SimEvent } from '../src/game/events';
import { applyDamageToMonster, burrowOk, monsterBlockers, monsterBuried, monsterInGround, monsterShapes, monsterSubmerged, stepMonster, type MonsterState } from '../src/game/monster';
import { Simulation } from '../src/game/sim';
import { craft, craftRankOpen, newSave, questUnlocked, type SaveDoc } from '../src/save/profile';
import { gearRarity, itemInfo } from '../src/data/itemInfo';
import { computeGear, critChance } from '../src/game/gear';
import { questMaterials, validateAction } from '../src/data/validators';
import { baseOptions, Btn, frame, loadContent, run } from './helpers';
import { hunt } from './huntBot';

let c: Content;
beforeAll(async () => { c = await loadContent(); });
const q = (r: number): string => `quest.delvas.r${r}`;
const A = (n: string): string => `monster.delvas.${n}`;
const glb = (): { skins: { joints: number[] }[]; animations: { name: string; extras: { durationTicks: number } }[]; meshes: { primitives: { indices: number }[] }[]; accessors: { count: number }[]; materials: { name: string }[] } => {
  const raw = readFileSync(new URL('../public/assets/models/monsters/delvas_game.glb', import.meta.url));
  return JSON.parse(raw.toString('utf8', 20, 20 + raw.readUInt32LE(12)));
};
/** 1 つの狩場（硝砂海岸の調査地）で、標的に技を始めさせる */
const start = (name: string, over: { attacks?: boolean; rank?: number } = {}): { s: Simulation; m: MonsterState } => {
  const s = new Simulation(c, baseOptions({ questId: q(over.rank ?? 1), monsterAttacks: over.attacks ?? false }));
  const m = s.monsters[0]!;
  m.aware = true; m.aiEnabled = false; m.cooldown = 99999;
  m.action = newRun(c.actions.get(A(name))!, 999, m.yaw);
  return { s, m };
};
/** いまの技（代入の後でも、型が狭まらないように関数で読む） */
const nowOf = (m: MonsterState): ActionDef | undefined => m.action?.def;
const breakPart = (m: MonsterState, id: string): void => { m.parts[m.def.parts.findIndex((p) => p.id === id)]!.broken = true; };

describe('砂潜蛇デルヴァス', () => {
  it('初級〜上級の 3 件: 初級は ★3（ボルガムの緊急の後。v0.118.0）、上の級は、ガルドロスの段の道と自分の 1 つ下で開く。硝砂海岸のエリア 3 に居て、巣はエリア 9', () => {
    const doc = newSave(c, { now: '2026-11-29T00:00:00Z', appVersion: 'test', contentVersion: 'test' });
    expect(c.quests.get(q(1))!.requires).toEqual(['quest.borgam.r1']); // v0.118.0: ★3（ボルガムの緊急の後）
    expect(c.quests.get(q(2))!.requires).toEqual(['quest.basin.003', q(1)]); // v0.118.0: 初級は星の進め方の表（tests/progression.test.ts）。中級は、ガルドロスの初級と自分の初級の後（星の関所を外した）
    expect(c.quests.get(q(3))!.requires).toEqual(['quest.basin.r2.001', q(2)]);
    for (const r of [1, 2, 3]) {
      const d = c.quests.get(q(r))!;
      expect([d.fieldId, d.mapId, d.targetMonsterId, d.rankId]).toEqual(['field.coast', 'map.coast.survey', 'monster.delvas', `rank.${r}`]);
      // 星は 2・4・6（ChatGPT の案は 3・5・7。初級の大型は星 2 の決まりに合わせた）。制限時間は 25・35・45 分
      expect([d.board?.stars, d.fieldTimeLimitTicks]).toEqual([[3, 4, 6][r - 1], [25, 35, 45][r - 1]! * 3600]);
      expect(questUnlocked(doc, d)).toBe(false);
      for (const x of d.requires ?? []) doc.progress.questClears[x] = 1;
      expect(questUnlocked(doc, d)).toBe(true);
      const sim = new Simulation(c, baseOptions({ questId: q(r), field: true }));
      const m = sim.monsters[0]!;
      expect(m.hp).toBe([2350, 4900, 8300][r - 1]);
      expect(m.def.moveSpeed).toBe([2.7, 2.9, 3.1][r - 1]);
      expect(sim.monsterArea(m)?.id).toBe('a3');
    }
    expect(c.fields.get('field.coast')!.routes['monster.delvas']).toEqual({ start: 'a3', roam: ['a3', 'a2', 'a6', 'a7'], nest: 'a9' });
  });

  it('フィールド（硝砂海岸）で、巡り方のとおりにエリアを移る（3 → 2 → 6 → 7。間のエリアは通り抜ける）。弱ると、巣（エリア 9）へ行って眠る', () => {
    const s = new Simulation(c, baseOptions({ questId: q(1), field: true })), m = s.monsters[0]!;
    // 狩人は野営地に居たまま。長く居た（1000 tick 以上）エリアを、順に並べる
    const stays: string[] = [];
    let area = m.roam!.areaId, since = 0, slept = '';
    for (let i = 1; i <= 34000 && !slept; i++) {
      s.step(frame());
      if (m.roam!.areaId !== area) {
        if (i - since >= 1000) stays.push(area);
        area = m.roam!.areaId; since = i;
      }
      if (i === 30000) m.hp = Math.round(m.def.hp * 0.15);
      if (m.roam!.state === 'sleep') slept = m.roam!.areaId;
    }
    expect(stays.slice(0, 4)).toEqual(['a3', 'a2', 'a6', 'a7']);
    expect(slept).toBe('a9');
    // 眠っている所は、巣のエリアの中
    const nest = c.fields.get('field.coast')!.areas.find((x) => x.id === 'a9')!;
    expect(s.world.areaAt(m.pos.x, m.pos.z)).toBe(nest);
  }, 120000);

  it('大型の基準: 技 19（攻撃 16・咆哮・威嚇・退き）、向き直り 4 つ、攻撃の技の全部に後隙の反撃（頭か前脚。42 tick 以上）。長く走る技（11m 以上）は無い', () => {
    const d = c.monsters.get('monster.delvas')!;
    const acts = [...c.actions.values()].filter((a) => a.actionId.startsWith('monster.delvas.'));
    expect(acts).toHaveLength(23);
    const turns = [d.turnSteps!.left, d.turnSteps!.right, d.turnSteps!.backLeft, d.turnSteps!.backRight];
    expect(turns).toEqual([A('turn_l'), A('turn_r'), A('pivot_l'), A('pivot_r')]);
    const moves = acts.filter((a) => !turns.includes(a.actionId));
    expect(moves).toHaveLength(19);
    const attacks = moves.filter((a) => a.hitWindows.length > 0);
    expect(attacks).toHaveLength(16);
    for (const a of attacks) {
      expect(a.opening, a.actionId).toBeTruthy();
      // 狙える部位は頭。尾と体の横薙ぎの後は、薙いだ側の前脚（掘爪）。砂に潜る 2 つの技の後は、砂から出した背殻（v0.107.0。D-216）
      expect(a.opening!.partId, a.actionId).toBe(a.buried ? 'back' : /\.(tail|body)_[lr]$/.test(a.actionId) ? `claw_${a.actionId.at(-1)}` : 'head');
      expect(a.opening!.to - a.opening!.from, a.actionId).toBeGreaterThanOrEqual(42);
      expect(a.opening!.from, a.actionId).toBeGreaterThan(a.hitWindows.at(-1)!.to);
      // 威力は、ChatGPT の値（20〜33）の 0.9 倍
      for (const h of a.hitWindows) expect([h.baseDamage! >= 18, h.baseDamage! <= 30, h.guardCost], a.actionId).toEqual([true, true, h.baseDamage! + 8]);
    }
    expect(Math.max(...attacks.map((a) => a.hitWindows[0]!.baseDamage!))).toBe(30);
    expect(moves.filter((a) => a.hitWindows.length === 0).map((a) => a.actionId).sort()).toEqual([A('retreat'), A('roar'), A('threat')]);
    // AI の表: 18（咆哮は、表の外。向き直りも入れない）。潜る 2 つの技も入っている
    expect(d.ai.choices.map((x) => x.actionId).sort()).toEqual(moves.filter((a) => a.actionId !== A('roar')).map((a) => a.actionId).sort());
    // いちばん長く進むのは突進（10.5m）で、突進の制動が要る長さ（11m）に届かない
    const reach = (id: string): number => Math.abs(c.curves.get(c.actions.get(id)!.rootMotion.curveId!)!.keys.at(-1)![1]);
    expect([reach(A('charge')), reach(A('sand_rush')), reach(A('emerge'))]).toEqual([10.5, 7.8, 1.3]);
    expect(moves.filter((a) => a.brake)).toEqual([]);
    // 属性は持たない。弱点は水と氷（登録簿と同じ）
    expect([d.element, d.weak, d.resist]).toEqual([undefined, ['water', 'ice'], []]);
  });

  it('部位: 頭・左右の前脚（掘爪）・背殻は壊せる。前脚で転倒。背殻は硬い。転倒・怯み・気絶・眠りの表がある。押し合いの円は 5 つ（尾の先には無い）', () => {
    const d = c.monsters.get('monster.delvas')!;
    expect(d.parts.map((p) => [p.id, p.breakDurability])).toEqual([['head', 280], ['claw_l', 220], ['claw_r', 220], ['back', 360], ['body', null], ['tail', null]]);
    const part = (id: string): (typeof d.parts)[number] => d.parts.find((p) => p.id === id)!;
    expect(part('head').head).toBe(true);
    expect(part('back').hitzone.cut).toBeLessThan(part('claw_l').hitzone.cut);
    expect(part('claw_l').hitzone.cut).toBeLessThan(part('head').hitzone.cut);
    expect(d.parts.filter((p) => p.flinch?.topple).map((p) => p.id)).toEqual(['claw_l', 'claw_r']);
    const st = d.follow!.states;
    expect([st.topple?.ticks, st.flinch?.ticks, st.stun?.ticks, part('claw_l').flinch!.ticks]).toEqual([196, 56, 144, 196]);
    expect(d.follow!.sleep).toBeTruthy();
    expect(d.collision!.map((x) => x.z)).toEqual([3.9, 1.6, -0.5, -2.5, -4.4]);
    for (const id of ['loot.delvas', 'loot.delvas.r2', 'loot.delvas.r3']) expect(Object.keys(c.loot.get(id)!.breaks ?? {}).sort(), id).toEqual(['back', 'claw_l', 'claw_r', 'head']);
  });

  it('転倒している間も、尾の形は地面の上にある（もとの動きは、尾の先が地面の 3.2m 下へ沈んでいた。tools/delvas/build_delvas.py で直した）', () => {
    const s = new Simulation(c, baseOptions({ questId: q(1) })), m = s.monsters[0]!;
    m.aiEnabled = false;
    const ti = m.def.parts.findIndex((p) => p.id === 'tail'), ci = m.def.parts.findIndex((p) => p.id === 'claw_l');
    m.parts[ci]!.broken = true;
    applyDamageToMonster(m, ci, m.parts[ci]!.flinchThreshold, 'blunt', s);
    expect(m.staggerKind).toBe('topple');
    run(s, 98);
    const tail = monsterShapes(m).filter((x) => x.partIndex === ti);
    expect(tail.length).toBeGreaterThan(0);
    for (const x of tail) expect(Math.min(x.a.y, (x.b ?? x.a).y)).toBeGreaterThan(0.2);
  });
});

describe('砂に潜る技（技データの burrow。docs/spec.md の 36.3）', () => {
  it('データ: 砂中突進は 50〜91 tick が地面の下。突き上げは 34〜58 tick で、半分だけ潜る（exposed）。判定は、出てから。予告の後は、狩人を追わない', () => {
    const rush = c.actions.get(A('sand_rush'))!, em = c.actions.get(A('emerge'))!;
    expect([rush.burrow, em.burrow]).toEqual([{ from: 50, to: 91 }, { from: 34, to: 58, exposed: true }]);
    expect([rush.hitWindows[0]!.from, em.hitWindows[0]!.from]).toEqual([105, 77]);
    expect([rush.turning?.untilTick, em.turning?.untilTick]).toEqual([85, 58]);
    // ほかの技は、潜らない
    expect([...c.actions.values()].filter((a) => a.burrow && a.actionId.startsWith('monster.delvas.')).map((a) => a.actionId).sort()).toEqual([A('emerge'), A('sand_rush')]);
    // 潜る技には、前の空きが要る（壁の前では選ばない）
    const ch = (n: string): { clearAhead?: number; minDist?: number; maxDist?: number } => c.monsters.get('monster.delvas')!.ai.choices.find((x) => x.actionId === A(n))!;
    expect([ch('sand_rush').clearAhead, ch('emerge').clearAhead, ch('sand_rush').minDist, ch('sand_rush').maxDist]).toEqual([8, 2.5, 10, 14.5]);
    // 検査: 判定が、潜っている間に始まる技は通さない
    const bad: string[] = [];
    validateAction({ ...rush, burrow: { from: 50, to: 110 } }, bad);
    expect(bad.join('\n')).toContain('burrow は、最初の判定が始まる前に終わる');
    const bad2: string[] = [];
    validateAction({ ...rush, burrow: { from: 50, to: 400 } }, bad2);
    expect(bad2.join('\n')).toContain('burrow が不正');
  });

  it('砂中突進: 潜っている間は、攻撃を受ける形も、押し合いの円も無い。出ると戻る。突き上げは、形も円も残る', () => {
    const { s, m } = start('sand_rush');
    const seen: [number, boolean, number, number][] = [];
    for (let i = 0; i < 130; i++) {
      s.step(frame());
      const t = m.action!.tick;
      if ([20, 49, 50, 70, 90, 91, 110].includes(t)) seen.push([t, monsterSubmerged(m), monsterShapes(m).length > 0 ? 1 : 0, monsterBlockers(m).length]);
    }
    expect(seen).toEqual([[20, false, 1, 5], [49, false, 1, 5], [50, true, 0, 0], [70, true, 0, 0], [90, true, 0, 0], [91, false, 1, 5], [110, false, 1, 5]]);
    const e = start('emerge');
    run(e.s, 45);
    expect([e.m.action!.tick, monsterSubmerged(e.m), monsterShapes(e.m).length > 0, monsterBlockers(e.m).length]).toEqual([45, false, true, 5]);
  });

  it('砂中突進・突き上げの後は、砂に体を沈めて休む（v0.107.0。D-216）: 3 秒あまり、背殻だけが砂から出ていて、攻撃を受けるのは背殻だけ。押し合いは背の 2 つの円だけ。後隙の反撃は、その間の背殻', () => {
    const back = c.monsters.get('monster.delvas')!.parts.findIndex((p) => p.id === 'back');
    for (const [n, D, from, to] of [['sand_rush', 396, 151, 362], ['emerge', 368, 123, 334]] as const) {
      const a = c.actions.get(A(n))!;
      expect([a.durationTicks, a.buried?.from, a.buried?.to, a.buried?.parts, a.opening?.partId], n).toEqual([D, from, to, ['back'], 'back']);
      // 休む間は、判定がすべて終わった後で、後隙の反撃の区間を含む（2.5 秒以上）
      expect(a.buried!.from > a.hitWindows.at(-1)!.to && a.opening!.from >= a.buried!.from && a.opening!.to <= a.buried!.to && a.opening!.to - a.opening!.from >= 150, n).toBe(true);
      const { s, m } = start(n);
      const seen: [number, number[], number, number][] = [];
      for (let i = 0; i < D - 1; i++) {
        s.step(frame());
        const t = m.action!.tick;
        if ([from - 1, from, (from + to) >> 1, to - 1, to].includes(t)) {
          const sh = monsterShapes(m);
          seen.push([t, [...new Set(sh.map((x) => x.partIndex))], monsterBlockers(m).length, +(Math.max(...sh.filter((x) => x.partIndex === back).map((x) => Math.max(x.a.y, x.b?.y ?? x.a.y))) - m.pos.y).toFixed(1)]);
        }
      }
      const all = m.def.parts.map((_, i) => i);
      // 休む間の背殻の形（真ん中の時）: 芯は砂（地面）から 0.3〜0.5m（太さ 0.4m = 上の端は 0.7〜0.9m）。区間の始めと終わりは、沈む途中・出る途中。休む前後は、体の全部と 5 つの円
      expect(seen.map(([t, p, b]) => [t, p, b]), n).toEqual([[from - 1, all, 5], [from, [back], 2], [(from + to) >> 1, [back], 2], [to - 1, [back], 2], [to, all, 5]]);
      const mid = seen[2]![3];
      expect(mid >= 0.25 && mid <= 0.55, `${n}: ${mid}`).toBe(true);
    }
  });

  it('砂に沈めて休む間は、罠を踏まず、鎮静玉と捕獲が効かず、影も出ない扱い。背殻への攻撃は通る（部位の耐久が減る・壊れる）。技が途切れると、すぐ地上の扱いへ戻る', () => {
    const { s, m } = start('sand_rush');
    run(s, 200);
    expect([monsterInGround(m), monsterSubmerged(m), monsterBuried(m)?.parts]).toEqual([true, false, ['back']]);
    const bi = m.def.parts.findIndex((p) => p.id === 'back');
    const before = m.parts[bi]!.durability;
    applyDamageToMonster(m, bi, 50, 'blunt', s);
    expect(m.parts[bi]!.durability).toBeLessThan(before);
    m.action = null;
    expect([monsterInGround(m), monsterShapes(m).length > 2, monsterBlockers(m).length]).toEqual([false, true, 5]);
  });

  it('潜っている体の上は歩ける（押し出されない）。地上の体には、押し出される', () => {
    const over = (tick: number): number => {
      const { s, m } = start('sand_rush');
      m.action!.tick = tick;
      // 体の真ん中の円（z 1.6・半径 1.2）の上
      const f = { x: Math.sin(m.yaw), z: Math.cos(m.yaw) };
      const at = { x: m.pos.x + f.x * 1.6, y: 0, z: m.pos.z + f.z * 1.6 };
      s.player.pos = { ...at }; s.player.prevPos = { ...at };
      s.step(frame());
      return Math.hypot(s.player.pos.x - at.x, s.player.pos.z - at.z);
    };
    expect(over(60)).toBeLessThan(0.01);
    expect(over(10)).toBeGreaterThan(0.5);
  });

  it('途中で技が途切れる（怯み・討伐）と、すぐ地上の扱いへ戻る（潜ったままにならない）', () => {
    const { s, m } = start('sand_rush');
    run(s, 60);
    expect(monsterSubmerged(m)).toBe(true);
    m.action = null;
    expect([monsterSubmerged(m), monsterShapes(m).length > 0, monsterBlockers(m).length]).toEqual([false, true, 5]);
    const d = start('sand_rush');
    run(d.s, 60);
    applyDamageToMonster(d.m, d.m.def.parts.findIndex((p) => p.id === 'body'), d.m.hp + 1, 'cut', d.s);
    expect([d.m.dead, monsterSubmerged(d.m)]).toEqual([true, false]);
  });

  it('11m 先に立ったままの狩人は、砂中突進の出てくる所（105〜124 tick）で噛まれる。潜っている間は、当たらない', () => {
    const { s, m } = start('sand_rush', { attacks: true });
    const f = { x: Math.sin(m.yaw), z: Math.cos(m.yaw) }, z0 = { ...m.pos };
    s.player.pos = { x: m.pos.x + f.x * 11, y: 0, z: m.pos.z + f.z * 11 }; s.player.prevPos = { ...s.player.pos };
    let hurtAt = -1, dmg = 0;
    for (let i = 0; i < 200 && m.action; i++) {
      const t = m.action.tick;
      s.step(frame());
      const h = s.drainEvents().find((e): e is Extract<SimEvent, { type: 'player_hurt' }> => e.type === 'player_hurt');
      if (h && hurtAt < 0) { hurtAt = t; dmg = h.damage; }
    }
    expect(hurtAt).toBeGreaterThanOrEqual(105);
    expect(hurtAt).toBeLessThanOrEqual(124);
    expect(dmg).toBeGreaterThan(0);
    // 7.8m 進んでいる
    expect(Math.hypot(m.pos.x - z0.x, m.pos.z - z0.z)).toBeCloseTo(7.8, 1);
  });

  it('潜る技を選べるのは、砂地だけ（硝砂海岸の砂のエリアと、1 つの狩場）。掘爪を片方壊すと砂中突進が、両方壊すと突き上げも出ない', () => {
    const d = c.monsters.get('monster.delvas')!;
    expect(d.burrowGrounds).toEqual(['field.coast/a2', 'field.coast/a3', 'field.coast/a4', 'field.coast/a8', 'field.coast/a9', 'map.coast.survey']);
    const arena = new Simulation(c, baseOptions({ questId: q(1) })), m = arena.monsters[0]!;
    const can = (s: Simulation, x: MonsterState): boolean[] => [burrowOk(x, A('sand_rush'), s), burrowOk(x, A('emerge'), s), burrowOk(x, A('bite'), s)];
    expect(can(arena, m)).toEqual([true, true, true]);
    breakPart(m, 'claw_l');
    expect(can(arena, m)).toEqual([false, true, true]);
    breakPart(m, 'claw_r');
    expect(can(arena, m)).toEqual([false, false, true]);
    // フィールド: 居るエリア（巡り方のエリア）で決まる。洞の床（a6）・岩棚（a7）では潜らない
    const field = new Simulation(c, baseOptions({ questId: q(1), field: true })), fm = field.monsters[0]!;
    const at = (area: string): boolean[] => { fm.roam!.areaId = area; return can(field, fm); };
    expect(['a2', 'a3', 'a4', 'a8', 'a9'].map((a) => at(a)[0])).toEqual([true, true, true, true, true]);
    expect([at('a6'), at('a7')]).toEqual([[false, false, true], [false, false, true]]);
    // 砂地でない地図（盆地の訓練場）へ連れて行くと、潜らない
    const other = new Simulation(c, baseOptions({ monsterId: 'monster.delvas' }));
    expect(other.world.map.id).not.toBe('map.coast.survey');
    expect(can(other, other.monsters[0]!)).toEqual([false, false, true]);
  });

  it('AI は、掘爪を両方壊された後、潜る技を選ばない（潜る技しか無い表でも、出さない）。壊す前は、間合いが合えば出す', () => {
    const tryBurrow = (broken: boolean): string[] => {
      const s = new Simulation(c, baseOptions({ questId: q(1), monsterAttacks: true })), m = s.monsters[0]!;
      if (broken) { breakPart(m, 'claw_l'); breakPart(m, 'claw_r'); }
      const def = { ...m.def, ai: { ...m.def.ai, choices: m.def.ai.choices.filter((x) => c.actions.get(x.actionId)?.burrow).map((x) => ({ ...x, maxAngleDeg: 180 })) } };
      (m as { def: typeof def }).def = def;
      m.aware = true; m.aiEnabled = true; m.cooldown = 0; m.action = null;
      s.player.pos = { x: m.pos.x + Math.sin(m.yaw) * 12, y: 0, z: m.pos.z + Math.cos(m.yaw) * 12 }; s.player.prevPos = { ...s.player.pos };
      const seen = new Set<string>();
      for (let i = 0; i < 240; i++) {
        stepMonster(m, s.player, s);
        const a = nowOf(m);
        if (a?.burrow) seen.add(a.actionId);
      }
      return [...seen];
    };
    expect(tryBurrow(false)).toEqual([A('sand_rush')]);
    expect(tryBurrow(true)).toEqual([]);
  });
});

describe('デルヴァスの素材とモデル', () => {
  it('3 級とも、討伐して剥ぎ取れる（3 回）。報酬金と、級ごとの素材。素材 18 は、絵と持ち主の色が付き、説明に「デルヴァス」が出る', () => {
    for (const r of [1, 2, 3]) {
      const s = new Simulation(c, baseOptions({ questId: q(r) })), m = s.monsters[0]!;
      applyDamageToMonster(m, m.def.parts.findIndex((p) => p.id === 'body'), m.hp + 1, 'cut', s);
      s.step(frame());
      expect(s.hunt?.reason).toBe('slay');
      for (let i = 0; i < 3; i++) s.carve('body');
      const got = s.hunt!.loot.filter((x) => x.source === 'carve');
      expect(got).toHaveLength(3);
      for (const g of got) expect(g.itemId, g.itemId).toMatch(new RegExp(`^mat\\.delvas\\.[a-z_]+\\.r${r}$`));
      s.step(frame({ pressed: Btn.Retire }));
      expect(s.hunt?.rewards?.money).toBe([1250, 2500, 4000][r - 1]);
    }
    const mats = [...c.materials.keys()].filter((id) => id.startsWith('mat.delvas.'));
    expect(mats).toHaveLength(18);
    for (const id of mats) {
      const info = itemInfo(c, id);
      expect(info.picto, id).not.toBe('unknown');
      expect(info.sources.join(' '), id).toContain('デルヴァス');
      // 売れる
      expect(c.shop.sell.some((x) => x.itemId === id), id).toBe(true);
    }
    // 頭甲は「甲」（冠羽ではない）
    expect(['scale', 'fang', 'claw', 'crest', 'belly', 'sand_gland'].map((k) => itemInfo(c, `mat.delvas.${k}.r1`).picto)).toEqual(['scale', 'claw', 'claw', 'shell', 'hide', 'sac']);
  });

  it('専用の音（v0.92.0）: 咆哮は delvas_roar、予告は delvas_warn。砂中突進は、潜る時と出る時に sand_burst、砂の下で sand_slide。ガルドロスの声を借りない', () => {
    const sounds = (n: string): [number, string][] => c.actions.get(A(n))!.events.filter((e) => e.type === 'sound').map((e) => [e.tick, e.id]);
    expect(sounds('roar')).toEqual([[25, 'delvas_roar']]);
    const rush = c.actions.get(A('sand_rush'))!;
    // v0.107.0 から、砂に沈む時（休む前）と、休み終わって出る時にも
    expect(sounds('sand_rush').filter(([, id]) => id === 'sand_burst').map(([t]) => t)).toEqual([rush.burrow!.from, rush.burrow!.to, 138, 344]);
    expect(sounds('sand_rush').some(([t, id]) => id === 'sand_slide' && t > rush.burrow!.from && t < rush.burrow!.to)).toBe(true);
    for (const a of c.actions.values()) {
      if (!a.actionId.startsWith('monster.delvas.')) continue;
      const ids = a.events.filter((e) => e.type === 'sound').map((e) => e.id);
      expect(ids.filter((id) => id === 'galdros_roar' || id === 'galdros_warn'), a.actionId).toEqual([]);
      if (a.hitWindows.length) expect(ids, a.actionId).toContain('delvas_warn');
    }
  });

  it('モデル（npm run delvas:build の出力）: 67 関節・42 の動き・171,714 三角形（v0.90.0 から、原画に合わせた形。v0.92.0 で、背殻の上の鱗板 shell・稜のとげ crest・折れた切り株 crest_broken を分けた）。技の動きは、どれもモデルにあって、長さが同じ', () => {
    const g = glb();
    expect(g.skins[0]!.joints).toHaveLength(67);
    expect(g.animations).toHaveLength(42);
    expect(g.meshes[0]!.primitives.reduce((n, p) => n + g.accessors[p.indices]!.count / 3, 0)).toBe(171714);
    expect(g.materials.map((m) => m.name)).toEqual(['plate', 'shell', 'crest', 'crest_broken', 'mouth', 'dark', 'skin', 'tooth', 'eye', 'crystal', 'claw']);
    const clips = new Map(g.animations.map((a) => [a.name, a.extras.durationTicks]));
    for (const a of c.actions.values()) if (a.actionId.startsWith('monster.delvas.')) expect(clips.get(a.clip), a.actionId).toBe(a.durationTicks);
    // 描画の体が使う動き（src/render/delvasRig.ts）
    for (const n of ['idle', 'walk', 'run', 'limp', 'death', 'capture', 'topple', 'flinch_body', 'trap', 'paralysis', 'stun', 'sleep']) expect(clips.has('dv_' + n), n).toBe(true);
    expect([clips.get('dv_topple'), clips.get('dv_stun')]).toEqual([196, 144]);
    // 道具は、リポジトリにある（モデルそのものは入れない）
    for (const f of ['build_delvas.py', 'art_model.py', 'art_textures.py', 'blender_ao.py', 'blender_ao.npz', '../sculptkit.py', 'bake_delvas.py', 'gen_equipment.py', 'ensure.mjs', 'ensure_assets.py', 'validate_delvas.py', 'README.md']) expect(existsSync(new URL('../tools/delvas/' + f, import.meta.url)), f).toBe(true);
  });
});

describe('砂潜蛇の系列の装備（tools/delvas/gen_equipment.py の出力）', () => {
  const FAMILIES = ['heavy_blade', 'guard_blade', 'twin_blades', 'long_blade', 'war_maul', 'long_lance', 'ring_bow', 'hunting_horn', 'gunlance', 'light_bowgun', 'heavy_bowgun'];
  const SLOTS = ['head', 'chest', 'arms', 'waist', 'legs'];
  it('武器 33（11 系統 × 3 級。属性なし・会心 5・8・10）、防具 15（雷に少し強く、水と氷に弱い。急所観察と砕き）、レシピ 48。希少度は 3・5・7', () => {
    const weapons = [...c.weapons.values()].filter((w) => w.series === 'series.delvas');
    const armor = [...c.armor.values()].filter((a) => a.series === 'series.delvas');
    const recipes = [...c.recipes.values()].filter((r) => r.id.includes('.delvas.'));
    expect([weapons.length, armor.length, recipes.length]).toEqual([33, 15, 48]);
    expect(new Set(weapons.map((w) => w.name)).size).toBe(33);
    expect(new Set(armor.map((a) => a.name)).size).toBe(15);
    // 名前は、ほかの装備と重ならない
    const others = new Set([...c.weapons.values(), ...c.armor.values()].filter((x) => x.series !== 'series.delvas').map((x) => x.name));
    expect([...weapons, ...armor].filter((x) => others.has(x.name)).map((x) => x.name)).toEqual([]);
    for (const r of [1, 2, 3]) {
      for (const fam of FAMILIES) {
        const w = c.weapons.get(`weapon.${fam}.delvas.r${r}`)!;
        expect([w.family, w.rankId, w.element, w.affinity], w.id).toEqual([fam, `rank.${r}`, { type: 'none', value: 0 }, [5, 8, 10][r - 1]]);
        expect(gearRarity(c, w.id), w.id).toBe([3, 5, 7][r - 1]);
        // 攻撃は、同じ級・同じ系統のボルガムの系列より 3 高い。会心は、スパインゲイルの系列より低い
        expect(w.attack - c.weapons.get(`weapon.${fam}.borgam.r${r}`)!.attack, w.id).toBe(3);
        expect(w.affinity!, w.id).toBeLessThan(c.weapons.get(`weapon.${fam}.spinegale.r${r}`)!.affinity!);
      }
      for (const slot of SLOTS) {
        const a = c.armor.get(`armor.${slot}.delvas.r${r}`)!;
        expect([a.slot, a.resist], a.id).toEqual([slot, { thunder: 2, water: -2, ice: -1 }]);
        expect(a.skill, a.id).toEqual({ id: slot === 'arms' || slot === 'legs' ? 'part_damage' : 'weak_crit', points: 1 });
        expect(a.defense, a.id).toBeGreaterThan(c.armor.get(`armor.${slot}.borgam.r${r}`)!.defense);
      }
    }
    for (const fam of FAMILIES) expect([1, 2, 3].map((r) => c.weapons.get(`weapon.${fam}.delvas.r${r}`)!.attack), fam).toEqual([1, 2, 3].map((r) => c.weapons.get(`weapon.${fam}.delvas.r${r}`)!.attack).sort((a, b) => a - b));
  });

  it('一式を着ると、急所観察 3（やわらかい所への会心 +10）と砕き 2（部位の破壊の蓄積 +9%）が働く。水と氷に弱く、雷に強い', () => {
    const w = c.weapons.get('weapon.heavy_blade.delvas.r1')!;
    const g = computeGear(c, w, SLOTS.map((slot) => `armor.${slot}.delvas.r1`));
    expect([g.levels.get('weak_crit'), g.levels.get('part_damage')]).toEqual([3, 2]);
    expect([g.weakCrit, g.partDamage]).toEqual([10, 1.09]);
    expect([g.resist.thunder, g.resist.water, g.resist.ice]).toEqual([10, -10, -5]);
    // 会心: 武器の 5% に、やわらかい所（肉質 0.55 以上 = デルヴァスの頭）では急所観察の分が足される
    const head = c.monsters.get('monster.delvas')!.parts.find((p) => p.id === 'head')!, back = c.monsters.get('monster.delvas')!.parts.find((p) => p.id === 'back')!;
    expect(critChance(c, w, g, head.hitzone.cut)).toBeGreaterThan(critChance(c, w, g, back.hitzone.cut));
  });

  it('初級は作る・上の級は 1 つ下からの強化。素材は、その級のデルヴァスの依頼で、どれも手に入る。素材 18 のどれにも、使い道がある', () => {
    const used = new Set<string>();
    for (const r of [...c.recipes.values()].filter((x) => x.id.includes('.delvas.'))) {
      const rank = Number(r.id.at(-1));
      expect(r.kind, r.id).toBe(rank === 1 ? (('resultWeaponId' in r) ? 'craft' : 'armor_craft') : (('resultWeaponId' in r) ? 'upgrade' : 'armor_upgrade'));
      const have = questMaterials(c, c.quests.get(q(rank))!);
      for (const it of r.cost.items) { expect(have.has(it.itemId), `${r.id}: ${it.itemId}`).toBe(true); used.add(it.itemId); }
      // 同じ素材を、1 つのレシピに 2 行書かない
      expect(new Set(r.cost.items.map((x) => x.itemId)).size, r.id).toBe(r.cost.items.length);
    }
    expect([...c.materials.keys()].filter((id) => id.startsWith('mat.delvas.') && !used.has(id))).toEqual([]);
    expect(itemInfo(c, 'mat.delvas.claw.r1').uses.join(' ')).toContain('砂潜断剣');
    const r = c.recipes.get('recipe.craft.weapon.delvas.heavy_blade.r1')!;
    const base = newSave(c, { now: '2026-11-29T00:00:00Z', appVersion: 'test', contentVersion: 'test' });
    const doc: SaveDoc = { ...base, money: r.cost.money, items: Object.fromEntries(r.cost.items.map((x) => [x.itemId, x.count])) };
    expect(craftRankOpen(doc, c, r)).toBe(true);
    const next = craft(doc, r);
    expect(next.weapons).toContain('weapon.heavy_blade.delvas.r1');
    expect(next.money).toBe(0);
  });
});

describe('狩りの通し: 初級のデルヴァス（体力 2350）', () => {
  // tests/huntBot.ts の狩人（防具は輝殻、武器は最初の物）。1 つの狩場（硝砂海岸の調査地）= 砂地なので、潜る技も出る
  it('響笛・銃槍・軽弩・重弩で、制限時間（25 分）の内に討伐する。力尽きるのは 1 度まで', () => {
    let hurt = 0;
    for (const f of ['hunting_horn', 'gunlance', 'light_bowgun', 'heavy_bowgun']) {
      const l = hunt(c, f, { questId: q(1) });
      expect([l.phase, l.reason], f).toEqual(['success', 'slay']);
      expect(l.monsterMaxHp, f).toBe(2350);
      expect(l.faints, f).toBeLessThanOrEqual(1);
      expect(l.ticks, f).toBeLessThan(90000);
      hurt += l.hurt;
    }
    // 無傷では終わらない（近接は、何度も噛まれる）
    expect(hurt).toBeGreaterThan(30);
  }, 240000);

  // v0.93.0: 銃槍の狩人は、突きの高さ（1.14m の細い線）が掛かる所を狙う（tests/huntBot.ts の lanceSpot・lanceReaches）。
  // v0.92.0 までは、いちばん近い低い部位（足先・尾の先・伏せた頭）を突いて、7 割が上を通り過ぎていた（乱数の種 12 のうち、狩り切れたのは 4〜5）
  it('銃槍は、乱数の種を変えても（1・2・3）、力尽きずに狩り切る。出した技の 6 割より多くが当たる', () => {
    for (const seed of [1, 2, 3]) {
      const l = hunt(c, 'gunlance', { questId: q(1), seed });
      expect([l.phase, l.reason, l.faints], String(seed)).toEqual(['success', 'slay', 0]);
      expect(l.ticks, String(seed)).toBeLessThan(60000);
      const tried = ['thrust', 'thrust2', 'thrust3', 'shell', 'uppercut', 'shell_up', 'wyvern_fire'].reduce((n, k) => n + (l.started[k] ?? 0), 0);
      expect(l.hits / tried, String(seed)).toBeGreaterThan(0.6);
    }
  }, 240000);
});
