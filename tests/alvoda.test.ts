// 瀑鰭獣アルヴォーダ（v0.89.0。D-193〜D-195。docs/spec.md の 37 章）。体と動き・戦闘データの元・水場の案は ChatGPT のモデル V1（Pull Request #60。tools/alvoda）、
// 組み込み・深い水場と潜水の仕組み・装備・横倒しの姿の直しは Claude。利用者の指示（2026-11-29）「アルヴォーダも同じように作り込んで出力して」（狩れる所まで、と確かめた）。
import { existsSync, readFileSync } from 'node:fs';
import { beforeAll, describe, expect, it } from 'vitest';
import type { ActionDef, Content } from '../src/data/schemas';
import { newRun } from '../src/game/action';
import type { SimEvent } from '../src/game/events';
import { alvodaCan, applyDamageToMonster, applyStatusDamage, AV_DIVE, divePosition, monsterBlockers, monsterHidden, monsterShapes, monsterSubmerged, poolOf, seekTicks, stepMonster, type MonsterState } from '../src/game/monster';
import { headingTo } from '../src/game/roam';
import { Simulation } from '../src/game/sim';
import { craft, craftRankOpen, newSave, questUnlocked, type SaveDoc } from '../src/save/profile';
import { gearRarity, itemInfo } from '../src/data/itemInfo';
import { computeGear, typedElementZone } from '../src/game/gear';
import { questMaterials, validateField } from '../src/data/validators';
import { baseOptions, Btn, frame, loadContent, press, run } from './helpers';
import { hunt } from './huntBot';

let c: Content;
beforeAll(async () => { c = await loadContent(); });
const q = (r: number): string => `quest.alvoda.r${r}`;
const A = (n: string): string => `monster.alvoda.${n}`;
const DIVE = 'monster.alvoda.dive_refill';
const nowOf = (m: MonsterState): ActionDef | undefined => m.action?.def;
const glb = (): { skins: { joints: number[] }[]; animations: { name: string; extras: { durationTicks: number } }[]; meshes: { primitives: { indices: number }[] }[]; accessors: { count: number }[]; materials: { name: string }[] } => {
  const raw = readFileSync(new URL('../public/assets/models/monsters/alvoda_game.glb', import.meta.url));
  return JSON.parse(raw.toString('utf8', 20, 20 + raw.readUInt32LE(12)));
};
/** 1 つの狩場（銅苔段丘の調査区画。水場がある）。標的は気づいていて、狩人は標的の正面 7m */
const arena = (over: { attacks?: boolean; rank?: number } = {}): { s: Simulation; m: MonsterState } => {
  const s = new Simulation(c, baseOptions({ questId: q(over.rank ?? 1), monsterAttacks: over.attacks ?? false }));
  const m = s.monsters[0]!;
  m.aware = true; m.aiEnabled = true; m.cooldown = 0; m.pendingRoar = false; m.action = null;
  s.player.pos = { x: m.pos.x + Math.sin(m.yaw) * 7, y: 0, z: m.pos.z + Math.cos(m.yaw) * 7 }; s.player.prevPos = { ...s.player.pos };
  return { s, m };
};
const breakPart = (m: MonsterState, id: string): void => { m.parts[m.def.parts.findIndex((p) => p.id === id)]!.broken = true; };

describe('瀑鰭獣アルヴォーダ', () => {
  it('初級〜上級の 3 件: 初級は ★3（ボルガムの緊急の後。v0.118.0）、上の級は、ガルドロスの段の道と自分の 1 つ下で開く。銅苔段丘のエリア 3 に居て、巣はエリア 9', () => {
    const doc = newSave(c, { now: '2026-11-29T00:00:00Z', appVersion: 'test', contentVersion: 'test' });
    expect([1, 2, 3].map((r) => c.quests.get(q(r))!.requires)).toEqual([['quest.borgam.r1'], ['quest.basin.003', q(1)], ['quest.basin.r2.001', q(2)]]); // v0.118.0: 初級は星の進め方の表（tests/progression.test.ts）。中級は、ガルドロスの初級と自分の初級の後（星の関所を外した）
    for (const r of [1, 2, 3]) {
      const d = c.quests.get(q(r))!;
      expect([d.fieldId, d.mapId, d.targetMonsterId, d.rankId]).toEqual(['field.copperterrace', 'map.copperterrace.survey', 'monster.alvoda', `rank.${r}`]);
      // 星は 2・4・6（ChatGPT の案は 3・5・7）。制限時間は 25・35・45 分
      expect([d.board?.stars, d.fieldTimeLimitTicks]).toEqual([[3, 4, 6][r - 1], [25, 35, 45][r - 1]! * 3600]);
      expect(questUnlocked(doc, d)).toBe(false);
      for (const x of d.requires ?? []) doc.progress.questClears[x] = 1;
      expect(questUnlocked(doc, d)).toBe(true);
      const sim = new Simulation(c, baseOptions({ questId: q(r), field: true }));
      const m = sim.monsters[0]!;
      expect(m.hp).toBe([2450, 5100, 8700][r - 1]);
      expect(m.def.moveSpeed).toBe([2.9, 3.1, 3.3][r - 1]);
      expect(m.alvoda).toEqual({ charge: 100, capacity: 100, retry: 0, seek: 0, limit: 0 });
      expect(sim.monsterArea(m)?.id).toBe('a3');
    }
    expect(c.fields.get('field.copperterrace')!.routes['monster.alvoda']).toEqual({ start: 'a3', roam: ['a3', 'a2', 'a4', 'a7'], nest: 'a9' });
  });

  it('フィールド（銅苔段丘）で、巡り方のとおりにエリアを移る。弱ると、巣（エリア 9）へ行って眠る', () => {
    const s = new Simulation(c, baseOptions({ questId: q(1), field: true })), m = s.monsters[0]!;
    const seen = new Set<string>([m.roam!.areaId]);
    let slept = '';
    for (let i = 1; i <= 42000 && !slept; i++) {
      s.step(frame());
      seen.add(m.roam!.areaId);
      if (i === 34000) m.hp = Math.round(m.def.hp * 0.15);
      if (m.roam!.state === 'sleep') slept = m.roam!.areaId;
    }
    for (const a of ['a3', 'a2', 'a4']) expect(seen.has(a), a).toBe(true);
    expect(slept).toBe('a9');
  }, 120000);

  it('大型の基準: 技 19（攻撃 15・咆哮・威嚇・退き・潜って給水）、向き直り 4 つ、攻撃の技の全部に後隙の反撃（頭）。属性は水、弱点は雷と氷', () => {
    const d = c.monsters.get('monster.alvoda')!;
    const acts = [...c.actions.values()].filter((a) => a.actionId.startsWith('monster.alvoda.'));
    expect(acts).toHaveLength(23);
    const turns = [d.turnSteps!.left, d.turnSteps!.right, d.turnSteps!.backLeft, d.turnSteps!.backRight];
    expect(turns).toEqual([A('turn_l'), A('turn_r'), A('pivot_l'), A('pivot_r')]);
    const moves = acts.filter((a) => !turns.includes(a.actionId));
    expect(moves).toHaveLength(19);
    const attacks = moves.filter((a) => a.hitWindows.length > 0);
    expect(attacks).toHaveLength(15);
    for (const a of attacks) {
      expect(a.opening?.partId, a.actionId).toBe('head');
      expect(a.opening!.to - a.opening!.from, a.actionId).toBeGreaterThanOrEqual(30);
      expect(a.opening!.from, a.actionId).toBeGreaterThan(a.hitWindows.at(-1)!.to);
    }
    expect(moves.filter((a) => a.hitWindows.length === 0).map((a) => a.actionId).sort()).toEqual([DIVE, A('retreat'), A('roar'), A('threat')]);
    // AI の表: 17（咆哮と、潜って給水は、表の外。向き直りも入れない）
    expect(d.ai.choices.map((x) => x.actionId).sort()).toEqual(moves.filter((a) => ![A('roar'), DIVE].includes(a.actionId)).map((a) => a.actionId).sort());
    // 水の技 5 つ。水流は、口から 9.2m の柱（判定の軌道の長さ）。爆水は、地面の判定（霧の見た目・予告 36 tick）
    const jets = ['water_jet', 'water_sweep_l', 'water_sweep_r'].map((n) => c.tracks.get(c.actions.get(A(n))!.hitWindows[0]!.shapeTrack)!);
    expect(jets.map((t) => t.to)).toEqual([9.2, 9.2, 9.2]);
    expect(c.actions.get(A('water_burst'))!.hazards!.map((h) => [h.look, h.warnTicks, h.count])).toEqual([['mist', 36, 3]]);
    expect([d.element, d.weak, d.resist]).toEqual(['water', ['thunder', 'ice'], ['water']]);
  });

  it('背鰭の当たりは、見た目の背鰭の高さまである（v0.92.0。v0.100.0 から Hi3D の体: 膜の上の縁は、地面から 約 3.8m。下は、背の上から）', () => {
    const fin = c.monsters.get('monster.alvoda')!.parts.find((p) => p.id === 'fin')!;
    expect(fin.shapes).toHaveLength(4);
    const tops = fin.shapes.map((s) => Math.max(s.a[1]!, (s.b ?? s.a)[1]!) + s.r), lows = fin.shapes.map((s) => Math.min(s.a[1]!, (s.b ?? s.a)[1]!) - s.r);
    expect(Math.max(...tops)).toBeGreaterThan(3.6);
    expect(Math.max(...tops)).toBeLessThan(4.0);
    expect(Math.min(...lows)).toBeGreaterThan(1.9);
    expect(Math.min(...lows)).toBeLessThan(2.4);
  });

  it('部位: 頭・貯水嚢・左右の前脚・背鰭・尾鰭は壊せる。前脚で転倒。転倒・怯み・気絶・眠りの表がある', () => {
    const d = c.monsters.get('monster.alvoda')!;
    expect(d.parts.map((p) => [p.id, p.breakDurability])).toEqual([['head', 280], ['sac', 250], ['claw_l', 220], ['claw_r', 220], ['fin', 240], ['tail', 260], ['hind', null], ['body', null]]);
    expect(d.parts.find((p) => p.id === 'head')!.head).toBe(true);
    expect(d.parts.filter((p) => p.flinch?.topple).map((p) => p.id)).toEqual(['claw_l', 'claw_r']);
    const st = d.follow!.states;
    expect([st.topple?.ticks, st.flinch?.ticks, st.stun?.ticks]).toEqual([196, 56, 144]);
    expect(d.follow!.sleep).toBeTruthy();
    for (const id of ['loot.alvoda', 'loot.alvoda.r2', 'loot.alvoda.r3']) expect(Object.keys(c.loot.get(id)!.breaks ?? {}).sort(), id).toEqual(['claw_l', 'claw_r', 'fin', 'head', 'sac', 'tail']);
  });

  it('転倒している間、胴は地面に着き（浮かない）、尾も前脚も地面の上にある（もとの動きは、胴が 0.5m 浮き、下の脚と尾が地面の下にあった。tools/alvoda/build_alvoda.py で直した）', () => {
    const s = new Simulation(c, baseOptions({ questId: q(1) })), m = s.monsters[0]!;
    m.aiEnabled = false;
    const ci = m.def.parts.findIndex((p) => p.id === 'claw_l');
    const stand = monsterShapes(m).find((x) => m.def.parts[x.partIndex]!.id === 'body')!.a.y;
    m.parts[ci]!.broken = true;
    applyDamageToMonster(m, ci, m.parts[ci]!.flinchThreshold, 'blunt', s);
    expect(m.staggerKind).toBe('topple');
    run(s, 98);
    const of = (id: string): { lo: number; y: number }[] => monsterShapes(m).filter((x) => m.def.parts[x.partIndex]!.id === id).map((x) => ({ lo: Math.min(x.a.y, (x.b ?? x.a).y) - x.r, y: Math.min(x.a.y, (x.b ?? x.a).y) }));
    // 胴の芯は、立っている時より 0.3m 以上低い（脇が地面に着く高さ）
    expect(of('body')[0]!.y).toBeLessThan(stand - 0.3);
    for (const id of ['tail', 'claw_l', 'claw_r', 'hind']) for (const x of of(id)) expect(x.y, id).toBeGreaterThan(-0.05);
  });
});

describe('貯水（水の技で減る。docs/spec.md の 37.2）', () => {
  it('水が足りない技は選べない。背鰭を壊すと水流の薙ぎが、尾鰭を壊すと後ろへの飛沫が出ない。貯水嚢を壊すと、上限が 55', () => {
    const { s, m } = arena();
    const can = (n: string): boolean => alvodaCan(m, A(n));
    expect(['water_jet', 'water_sweep_l', 'water_burst', 'back_splash', 'bite'].map(can)).toEqual([true, true, true, true, true]);
    m.alvoda!.charge = 29;
    expect(['water_jet', 'water_sweep_l', 'water_burst', 'back_splash', 'bite'].map(can)).toEqual([false, false, false, true, true]);
    m.alvoda!.charge = 100;
    breakPart(m, 'fin');
    expect(['water_jet', 'water_sweep_l', 'water_sweep_r', 'back_splash'].map(can)).toEqual([true, false, false, true]);
    breakPart(m, 'tail');
    expect(['water_jet', 'back_splash'].map(can)).toEqual([true, false]);
    breakPart(m, 'sac');
    m.aiEnabled = false;
    stepMonster(m, s.player, s);
    expect([m.alvoda!.capacity, m.alvoda!.charge]).toEqual([55, 55]);
  });

  it('水流を出すと、水が 30 減る', () => {
    const { s, m } = arena({ attacks: true });
    const def = { ...m.def, ai: { ...m.def.ai, choices: m.def.ai.choices.filter((x) => x.actionId === A('water_jet')).map((x) => ({ ...x, maxAngleDeg: 180, minDist: 0, maxDist: 50 })) } };
    (m as { def: typeof def }).def = def;
    for (let i = 0; i < 200 && nowOf(m)?.actionId !== A('water_jet'); i++) stepMonster(m, s.player, s);
    expect(nowOf(m)?.actionId).toBe(A('water_jet'));
    expect(m.alvoda!.charge).toBe(70);
  });
});

describe('深い水場と、潜って給水する技（docs/spec.md の 37.3）', () => {
  it('銅苔段丘のエリア 3 と、1 つの狩場の地図に、同じ水場がある（半径 11m。岸は縁から 3m 外）。フィールドの検査: エリアの外・岩や出口の上・岸の無い水場は通さない', () => {
    const f = c.fields.get('field.copperterrace')!, a3 = f.areas.find((a) => a.id === 'a3')!;
    const pool = { id: 'pool.copperterrace.a3', x: 906, z: -21, r: 11, shore: { x: 906, z: -7, yaw: 3.1416 } };
    expect(a3.pools).toEqual([pool]);
    expect(c.maps.get('map.copperterrace.survey')!.pools).toEqual([pool]);
    // v0.93.0: 巡るエリアのうち、エリア 2・7 にも水場（半径 10m）。エリア 4 には無い
    expect(f.areas.filter((a) => a.pools?.length).map((a) => [a.id, a.pools!.map((p) => `${p.id}:${p.r}`).join()])).toEqual([['a2', 'pool.copperterrace.a2:10'], ['a3', 'pool.copperterrace.a3:11'], ['a7', 'pool.copperterrace.a7:10']]);
    const broken = (fn: (p: typeof pool) => void): string => {
      const g = JSON.parse(JSON.stringify(f)) as typeof f;
      fn(g.areas.find((a) => a.id === 'a3')!.pools![0]!);
      const e: string[] = [];
      validateField(c, g, e);
      return e.join('\n');
    };
    expect(broken(() => undefined)).toBe('');
    expect(broken((p) => void (p.x = 935))).toContain('水場がエリアの外か、外周に近すぎる');
    expect(broken((p) => { p.x = 893; p.z = -12; })).toContain('岩と重なる');
    expect(broken((p) => void (p.shore = { x: 906, z: -20, yaw: 0 }))).toContain('岸（shore）は、水場の縁から 1.5〜8m 外');
  });

  it('狩人は、水場へ歩いて入れない（縁で止まる）', () => {
    const { s, m } = arena();
    m.aiEnabled = false;
    const pool = poolOf(m, s)!;
    s.player.pos = { x: pool.x, y: 0, z: pool.shore.z + 6 }; s.player.prevPos = { ...s.player.pos };
    s.player.yaw = Math.PI;
    // 水場の真ん中へ向かって、10 秒歩く
    run(s, 600, () => frame({ moveX: 0, moveZ: -1 }));
    const d = Math.hypot(s.player.pos.x - pool.x, s.player.pos.z - pool.z);
    expect(d).toBeGreaterThan(pool.r);
    expect(d).toBeLessThan(pool.r + 1.2);
  });

  it('データ: 420 tick。水の中は 30〜318 tick（当たらない・押し合わない）。上がった後に、頭を狙える隙（324〜396）', () => {
    const d = c.actions.get(DIVE)!;
    expect([d.durationTicks, d.burrow, d.opening, d.hitWindows.length]).toEqual([420, { from: AV_DIVE.enter, to: AV_DIVE.shore }, { partId: 'head', from: 324, to: 396 }, 0]);
    // 位置は tick から決まる: 岸 → 水場の真ん中 → ひと回り → 同じ岸。入る時は水場を向き、上がる時は外を向く
    const pool = c.maps.get('map.copperterrace.survey')!.pools![0]!;
    const at = (t: number): number[] => { const p = divePosition(pool, t); return [Math.round(p.x * 10) / 10, Math.round(p.z * 10) / 10]; };
    expect([at(0), at(29), at(120), at(245.999), at(318), at(419)]).toEqual([[906, -7], [906, -7], [906, -21], [906, -21], [906, -7], [906, -7]]);
    expect(Math.cos(divePosition(pool, 10).yaw - Math.PI)).toBeCloseTo(1, 4);
    expect(Math.cos(divePosition(pool, 330).yaw)).toBeCloseTo(1, 4);
    // 水の中に居る間は、いつも水場の円の中
    // 体が沈み切っている間（66〜290 tick。tools/alvoda/build_alvoda.py の DIVE_DEPTH）は、いつも水場の円の中（縁から 1m より内側）
    for (let t = 66; t <= 290; t += 7) { const p = divePosition(pool, t); expect(Math.hypot(p.x - pool.x, p.z - pool.z), String(t)).toBeLessThan(pool.r - 1); }
  });

  it('水が少なくなると、同じエリアの水場の岸へ歩いて、潜る。潜っている間は当たらず・押し合わず・ロックも外れる。岸へ上がると、水が満ちる。上がった後 20 秒は、また潜らない', () => {
    const { s, m } = arena();
    m.alvoda!.charge = 10;
    let started = -1;
    for (let i = 0; i < 700 && started < 0; i++) { s.step(frame()); if (nowOf(m)?.actionId === DIVE) started = i; }
    expect(started).toBeGreaterThan(0);
    const pool = poolOf(m, s)!;
    expect([m.pos.x, m.pos.z]).toEqual([pool.shore.x, pool.shore.z]);
    const seen: [number, boolean, boolean, number, number][] = [];
    while (nowOf(m)?.actionId === DIVE) {
      const t = m.action!.tick;
      if ([10, 29, 30, 150, 317, 318, 400].includes(t)) seen.push([t, monsterSubmerged(m), monsterHidden(m), monsterShapes(m).length > 0 ? 1 : 0, monsterBlockers(m).length > 0 ? 1 : 0]);
      s.step(frame());
    }
    expect(seen).toEqual([[10, false, false, 1, 1], [29, false, false, 1, 1], [30, true, true, 0, 0], [150, true, true, 0, 0], [317, true, true, 0, 0], [318, false, false, 1, 1], [400, false, false, 1, 1]]);
    expect([m.alvoda!.charge, m.pos.x, m.pos.z]).toEqual([100, pool.shore.x, pool.shore.z]);
    expect(m.alvoda!.retry).toBeGreaterThan(700);
    // 待ちの間は、水が減っていても潜らない
    m.alvoda!.charge = 5;
    for (let i = 0; i < 300; i++) { s.step(frame()); expect(nowOf(m)?.actionId, String(i)).not.toBe(DIVE); }
  });

  it('岸へ着けない時は、歩き出した時に決めた長さ（6 秒 + 岸までの遠さを歩く分）であきらめて、地上の技で戦う。水場の無いエリアでは、給水に行かない', () => {
    const { s, m } = arena({ attacks: true });
    m.alvoda!.charge = 10;
    // 歩けなくする
    const move = s.world.move.bind(s.world);
    (s.world as { move: typeof s.world.move }).move = (pos, r, dx, dz, others) => { if (pos === m.pos) return; move(pos, r, dx, dz, others); };
    const pool0 = poolOf(m, s)!, limit = seekTicks(pool0, Math.hypot(pool0.shore.x - m.pos.x, pool0.shore.z - m.pos.z));
    expect(limit).toBeGreaterThan(AV_DIVE.seekLimit + 100);
    expect(limit).toBeLessThan(900);
    const seen = new Set<string>();
    let gaveUp = -1, atGiveUp: number[] = [];
    for (let i = 0; i < 1100; i++) {
      s.step(frame()); const a = nowOf(m); if (a) seen.add(a.actionId); s.player.hp = 100;
      if (gaveUp < 0 && m.alvoda!.retry > 0) { gaveUp = i; atGiveUp = [m.alvoda!.seek, m.alvoda!.limit, m.alvoda!.retry]; }
    }
    expect(seen.has(DIVE)).toBe(false);
    // あきらめるのは、決めた長さを歩こうとした後（技を出している tick は数えない）。あきらめたら、10 秒は向かわない
    expect(gaveUp).toBeGreaterThanOrEqual(limit);
    expect(gaveUp).toBeLessThan(limit + 60);
    expect(atGiveUp).toEqual([0, 0, AV_DIVE.retryBlocked]);
    // あきらめた後は、ほかの技を出している（水の要らない技か、向き直り）
    expect(seen.size).toBeGreaterThan(0);
    for (const id of seen) expect(alvodaCan({ ...m, alvoda: { ...m.alvoda!, charge: 10 } } as MonsterState, id) || id.includes('turn') || id.includes('pivot'), id).toBe(true);
    // 水場の無いエリア（エリア 4。v0.92.0 までは、エリア 2 と 7 にも無かった）
    const f = new Simulation(c, baseOptions({ questId: q(1), field: true })), fm = f.monsters[0]!;
    const a4 = c.fields.get('field.copperterrace')!.areas.find((a) => a.id === 'a4')!;
    fm.pos = { x: a4.center!.x, y: 0, z: a4.center!.z }; fm.prevPos = { ...fm.pos };
    expect(poolOf(fm, f)).toBeNull();
    fm.aware = true; fm.aiEnabled = true; fm.cooldown = 0; fm.pendingRoar = false; fm.action = null;
    fm.roam!.areaId = 'a4'; fm.roam!.state = 'stay'; fm.roam!.ticks = 99999;
    f.player.pos = { x: a4.center!.x + 8, y: 0, z: a4.center!.z }; f.player.prevPos = { ...f.player.pos };
    fm.alvoda!.charge = 10;
    for (let i = 0; i < 600; i++) { f.step(frame()); expect(nowOf(fm)?.actionId, String(i)).not.toBe(DIVE); expect(fm.alvoda!.seek).toBe(0); f.player.hp = 100; }
  });

  it('水場は、エリアの中心（道しるべ）・出口から中心への道・ほかのエリアから着く所・採取点から離れている（エリア 2・3・7）。岸は、採取点から 5m 以上', () => {
    const f = c.fields.get('field.copperterrace')!, R = c.monsters.get('monster.alvoda')!.bodyRadius;
    const seg = (px: number, pz: number, ax: number, az: number, bx: number, bz: number): number => {
      const dx = bx - ax, dz = bz - az, L = dx * dx + dz * dz, u = L ? Math.max(0, Math.min(1, ((px - ax) * dx + (pz - az) * dz) / L)) : 0;
      return Math.hypot(px - (ax + dx * u), pz - (az + dz * u));
    };
    const nodes = c.regionalGathering!.get('field.copperterrace')!.nodes;
    for (const area of f.areas.filter((a) => a.pools?.length)) {
      const p = area.pools![0]!, ctr = area.center!;
      expect(Math.hypot(ctr.x - p.x, ctr.z - p.z), area.id).toBeGreaterThan(p.r + 8);
      // 出口から中心への道（大型が、エリアを移る時に通る）は、水場の縁から、体の半径 + 4m より遠い
      for (const e of area.exits) expect(seg(p.x, p.z, e.x, e.z, ctr.x, ctr.z), `${area.id} ${e.to}`).toBeGreaterThan(p.r + R + 4);
      // ほかのエリアから着く所（狩人・大型）も、水場の外
      for (const other of f.areas) for (const e of other.exits) if (e.to === area.id) for (const a of [e.arrive, e.arriveLarge]) if (a) expect(Math.hypot(a.x - p.x, a.z - p.z), `${other.id} → ${area.id}`).toBeGreaterThan(p.r + R + 4);
      const here = nodes.filter((n) => n.areaId === area.id);
      expect(here.length, area.id).toBeGreaterThan(0);
      for (const n of here) {
        expect(Math.hypot(n.x - p.x, n.z - p.z), n.id).toBeGreaterThan(p.r + 3.5);
        expect(Math.hypot(n.x - p.shore.x, n.z - p.shore.z), n.id).toBeGreaterThan(5);
      }
      // 岸は水場を向く。潜っている間（体が沈み切っている 66〜290 tick）は、水場の円の中
      expect(Math.cos(p.shore.yaw - Math.atan2(p.x - p.shore.x, p.z - p.shore.z)), area.id).toBeGreaterThan(0.9999);
      for (let t = 66; t <= 290; t += 7) { const d = divePosition(p, t); expect(Math.hypot(d.x - p.x, d.z - p.z), `${area.id} ${t}`).toBeLessThan(p.r - 1); }
    }
  });

  it('フィールドのエリア 2・3・7 の、どこに居ても、水が少なくなると、そのエリアの岸へ歩いて潜り、水が満ちる（歩いてよい長さは、岸までの遠さで決まる = 広いエリアの端からでも着く）', () => {
    const f = c.fields.get('field.copperterrace')!;
    const far: Record<string, number> = {};
    for (const id of ['a2', 'a3', 'a7']) {
      const def = f.areas.find((a) => a.id === id)!, pool = def.pools![0]!;
      const probe = new Simulation(c, baseOptions({ questId: q(1), field: true }));
      const geo = probe.world.areaAt(def.center!.x, def.center!.z), level = probe.world.groundHeight(pool.shore.x, pool.shore.z);
      const ok = (x: number, z: number): boolean => probe.world.inArea(geo, x, z, 4) && Math.hypot(x - pool.x, z - pool.z) > pool.r + 3 && def.rocks.every((r) => Math.hypot(x - r.x, z - r.z) > r.r + 3) && Math.abs(probe.world.groundHeight(x, z) - level) < 0.01;
      // 始める所: エリアの中心・ほかのエリアから着く所（大型）・11m おきの格子
      const starts: { x: number; z: number }[] = [def.center!];
      for (const other of f.areas) for (const e of other.exits) if (e.to === id) starts.push(e.arriveLarge ?? e.arrive);
      for (let x = def.bounds.minX; x <= def.bounds.maxX; x += 11) for (let z = def.bounds.minZ; z <= def.bounds.maxZ; z += 11) if (ok(x, z)) starts.push({ x, z });
      expect(starts.length, id).toBeGreaterThan(20);
      far[id] = 0;
      for (const p of starts) {
        const s = new Simulation(c, baseOptions({ questId: q(1), field: true })), m = s.monsters[0]!;
        m.pos = { x: p.x, y: s.world.groundHeight(p.x, p.z), z: p.z }; m.prevPos = { ...m.pos };
        m.aware = true; m.aiEnabled = true; m.cooldown = 0; m.pendingRoar = false; m.action = null;
        m.roam!.areaId = id; m.roam!.state = 'stay'; m.roam!.ticks = 99999;
        // 狩人は、同じエリアの、岸と反対の側（大型の 7m 先。エリアの外になるなら、中心の側）
        const dist = Math.hypot(pool.shore.x - p.x, pool.shore.z - p.z) || 1;
        let hx = p.x - ((pool.shore.x - p.x) / dist) * 7, hz = p.z - ((pool.shore.z - p.z) / dist) * 7;
        if (!ok(hx, hz)) { const d = Math.hypot(def.center!.x - p.x, def.center!.z - p.z) || 1; hx = p.x + ((def.center!.x - p.x) / d) * Math.min(7, d); hz = p.z + ((def.center!.z - p.z) / d) * Math.min(7, d); }
        s.player.pos = { x: hx, y: 0, z: hz }; s.player.prevPos = { ...s.player.pos };
        m.alvoda!.charge = 10;
        const label = `${id} (${Math.round(p.x)}, ${Math.round(p.z)}) ${Math.round(dist)}m`, limit = seekTicks(pool, dist);
        far[id] = Math.max(far[id]!, dist);
        let n = 0;
        while (nowOf(m)?.actionId !== DIVE && n <= limit) { s.step(frame()); n++; s.player.hp = 100; }
        expect(nowOf(m)?.actionId, label).toBe(DIVE);
        expect([m.pos.x, m.pos.z], label).toEqual([pool.shore.x, pool.shore.z]);
        expect(poolOf(m, s)?.id, label).toBe(pool.id);
        // 岸で構えて、水場の中へ入り、同じ岸へ上がる
        let inside = 0;
        while (nowOf(m)?.actionId === DIVE) { if (monsterSubmerged(m) && Math.hypot(m.pos.x - pool.x, m.pos.z - pool.z) < pool.r) inside++; s.step(frame()); }
        expect(inside, label).toBeGreaterThan(200);
        expect([m.alvoda!.charge, m.pos.x, m.pos.z], label).toEqual([100, pool.shore.x, pool.shore.z]);
      }
    }
    // v0.92.0 までの 6 秒（28.8m）では着けない遠さから、始めている
    for (const id of ['a2', 'a3', 'a7']) expect(far[id], id).toBeGreaterThan(40);
    expect(seekTicks(f.areas.find((a) => a.id === 'a3')!.pools![0]!, 0)).toBe(360 + 138);
    expect(seekTicks(f.areas.find((a) => a.id === 'a2')!.pools![0]!, 60)).toBe(360 + 875);
  }, 120000);

  it('巡っている時（出口へ向かう・ぶらつく）の向きは、水場を、大きな岩と同じに、脇へ回る（エリアの中の側）', () => {
    const f = c.fields.get('field.copperterrace')!;
    for (const id of ['a2', 'a3', 'a7']) {
      const def = f.areas.find((a) => a.id === id)!, pool = def.pools![0]!;
      const s = new Simulation(c, baseOptions({ questId: q(1), field: true })), m = s.monsters[0]!, R = m.def.bodyRadius;
      const geo = s.world.areaAt(def.center!.x, def.center!.z);
      // 水場をはさんだ 2 点（縁から 6m 外。どちらもエリアの中になる向きを選ぶ）
      let pair: number[] | null = null;
      for (let deg = 0; deg < 180 && !pair; deg += 15) {
        const ux = Math.sin((deg * Math.PI) / 180), uz = Math.cos((deg * Math.PI) / 180), L = pool.r + 6;
        const a = [pool.x - ux * L, pool.z - uz * L, pool.x + ux * L, pool.z + uz * L];
        if (s.world.inArea(geo, a[0]!, a[1]!, R + 1) && s.world.inArea(geo, a[2]!, a[3]!, R + 1) && def.rocks.every((r) => Math.hypot(a[0]! - r.x, a[1]! - r.z) > r.r + R + 1 && Math.hypot(a[2]! - r.x, a[3]! - r.z) > r.r + R + 1)) pair = a;
      }
      expect(pair, id).not.toBeNull();
      const [ax, az, bx, bz] = pair as [number, number, number, number];
      m.pos = { x: ax, y: 0, z: az }; m.prevPos = { ...m.pos };
      m.roam!.areaId = id;
      // まっすぐ（水場の真ん中を通る向き）ではなく、脇を目指す
      const straight = Math.atan2(bx - ax, bz - az), want = headingTo(m, bx, bz, s);
      expect(Math.abs(Math.atan2(Math.sin(want - straight), Math.cos(want - straight))), id).toBeGreaterThan(0.5);
      // その向きへ歩き続けると、水場に触れずに（縁から、体の半径より近づかない）、向こう側へ着く。道のりは、まっすぐの 2 倍より短い
      let near = Infinity, n = 0;
      const step = 4.8 / 60;
      while (Math.hypot(bx - m.pos.x, bz - m.pos.z) > 1.5 && n < 3000) {
        const yaw = headingTo(m, bx, bz, s);
        s.world.move(m.pos, R, Math.sin(yaw) * step, Math.cos(yaw) * step);
        near = Math.min(near, Math.hypot(m.pos.x - pool.x, m.pos.z - pool.z) - pool.r);
        n++;
      }
      expect(Math.hypot(bx - m.pos.x, bz - m.pos.z), id).toBeLessThanOrEqual(1.5);
      expect(near, id).toBeGreaterThan(R);
      expect(n * step, id).toBeLessThan(Math.hypot(bx - ax, bz - az) * 2);
    }
  });

  it('潜っている間は、罠を踏まない・鎮静玉が当たらない。岸に居る時は、どちらも効く', () => {
    const TRAP = 'item.bind_trap', ORB = 'item.calm_orb';
    const use = (s: Simulation, id: string): SimEvent[] => {
      s.player.itemIndex = s.player.items.findIndex((x) => x.itemId === id);
      const ev = run(s, 1, () => press(Btn.Item));
      ev.push(...run(s, 130));
      return ev;
    };
    const { s, m } = arena();
    m.aiEnabled = false;
    const pool = poolOf(m, s)!;
    // 狩人は、岸の 2.5m 手前で、水場（岸）を向く
    s.player.pos = { x: pool.shore.x, y: 0, z: pool.shore.z + 2.5 }; s.player.prevPos = { ...s.player.pos }; s.player.yaw = Math.PI;
    m.pos = { x: pool.shore.x - 20, y: 0, z: pool.shore.z + 20 }; m.prevPos = { ...m.pos };
    use(s, TRAP);
    run(s, 30);
    // 潜り始め（31〜60 tick。まだ岸のすぐ先 = 罠の真上の辺り）に留める
    const hold = (): void => { m.action = newRun(c.actions.get(DIVE)!, 990, m.yaw); m.action.tick = 40; };
    hold();
    s.step(frame());
    expect([monsterSubmerged(m), Math.hypot(m.pos.x - s.player.pos.x, m.pos.z - s.player.pos.z) < 4]).toEqual([true, true]);
    for (let i = 0; i < 20; i++) { hold(); s.step(frame()); }
    expect(m.trapTicks).toBe(0);
    // 鎮静玉: 潜っている相手には当たらない
    s.player.yaw = Math.PI;
    const orig = s.step.bind(s);
    let ev: SimEvent[] = [];
    (s as { step: typeof s.step }).step = (f) => { hold(); orig(f); };
    ev = use(s, ORB);
    (s as { step: typeof s.step }).step = orig;
    expect(ev.filter((e): e is Extract<SimEvent, { type: 'item_effect' }> => e.type === 'item_effect').map((e) => [e.kind, e.ok])).toEqual([['tranq', false]]);
    expect(m.tranq).toBe(0);
    // 岸に上がっている時（技の外）は、罠にかかる
    m.action = null;
    m.pos = { x: s.player.pos.x, y: 0, z: s.player.pos.z - 1 }; m.prevPos = { ...m.pos };
    run(s, 3);
    expect(m.trapTicks).toBeGreaterThan(0);
  });

  it('水の中で倒れた時（潜る前に付いた毒など）は、体が岸へ戻る（剥ぎ取れる）', () => {
    const { s, m } = arena();
    m.aiEnabled = false;
    const pool = poolOf(m, s)!;
    m.action = newRun(c.actions.get(DIVE)!, 991, m.yaw);
    run(s, 150);
    expect([monsterSubmerged(m), Math.hypot(m.pos.x - pool.x, m.pos.z - pool.z) < pool.r]).toEqual([true, true]);
    applyStatusDamage(m, m.hp + 1, s);
    expect(m.dead).toBe(true);
    expect([m.pos.x, m.pos.z]).toEqual([pool.shore.x, pool.shore.z]);
    s.step(frame());
    expect(s.hunt?.reason).toBe('slay');
    // 狩人が岸まで歩いて行って、剥ぎ取れる
    expect(Math.hypot(m.pos.x - pool.x, m.pos.z - pool.z)).toBeGreaterThan(pool.r + 2);
    s.player.pos = { x: pool.shore.x + 2, y: 0, z: pool.shore.z + 1 }; s.player.prevPos = { ...s.player.pos };
    s.step(frame());
    expect(s.carveTarget()).toBe('body');
  });
});

describe('アルヴォーダの素材とモデル', () => {
  it('3 級とも、討伐して剥ぎ取れる（3 回）。報酬金と、級ごとの素材。素材 18 は、絵と持ち主の色が付き、説明に「アルヴォーダ」が出て、売れる', () => {
    for (const r of [1, 2, 3]) {
      const s = new Simulation(c, baseOptions({ questId: q(r) })), m = s.monsters[0]!;
      applyDamageToMonster(m, m.def.parts.findIndex((p) => p.id === 'body'), m.hp + 1, 'cut', s);
      s.step(frame());
      expect(s.hunt?.reason).toBe('slay');
      for (let i = 0; i < 3; i++) s.carve('body');
      const got = s.hunt!.loot.filter((x) => x.source === 'carve');
      expect(got).toHaveLength(3);
      for (const g of got) expect(g.itemId, g.itemId).toMatch(new RegExp(`^mat\\.alvoda\\.[a-z_]+\\.r${r}$`));
      s.step(frame({ pressed: Btn.Retire }));
      expect(s.hunt?.rewards?.money).toBe([1450, 2900, 4400][r - 1]);
    }
    const mats = [...c.materials.keys()].filter((id) => id.startsWith('mat.alvoda.'));
    expect(mats).toHaveLength(18);
    for (const id of mats) {
      const info = itemInfo(c, id);
      expect(info.picto, id).not.toBe('unknown');
      expect(info.sources.join(' '), id).toContain('アルヴォーダ');
      expect(c.shop.sell.some((x) => x.itemId === id), id).toBe(true);
    }
    expect(['scale', 'fang', 'claw', 'sail', 'tail_fin', 'sac'].map((k) => itemInfo(c, `mat.alvoda.${k}.r1`).picto)).toEqual(['scale', 'claw', 'claw', 'hide', 'hide', 'sac']);
  });

  it('専用の音（v0.92.0）: 咆哮は alvoda_roar、予告は alvoda_warn。水流は water_jet、爆水と飛沫と潜水は water_plunge。ガルドロスの声を借りない', () => {
    const sounds = (n: string): [number, string][] => c.actions.get(A(n))!.events.filter((e) => e.type === 'sound').map((e) => [e.tick, e.id]);
    expect(sounds('roar')).toEqual([[25, 'alvoda_roar']]);
    for (const n of ['water_jet', 'water_sweep_l', 'water_sweep_r']) expect(sounds(n).map(([, id]) => id), n).toEqual(['alvoda_warn', 'water_jet']);
    for (const n of ['water_burst', 'back_splash']) expect(sounds(n).map(([, id]) => id), n).toContain('water_plunge');
    expect(sounds('dive_refill')).toEqual([[30, 'water_plunge'], [316, 'water_plunge']]);
    for (const a of c.actions.values()) {
      if (!a.actionId.startsWith('monster.alvoda.')) continue;
      const ids = a.events.filter((e) => e.type === 'sound').map((e) => e.id);
      expect(ids.filter((id) => id === 'galdros_roar' || id === 'galdros_warn'), a.actionId).toEqual([]);
      if (a.hitWindows.length) expect(ids, a.actionId).toContain('alvoda_warn');
    }
  });

  it('モデル（npm run alvoda:build の出力）: 106 関節・41 の動き・201,262 三角形（v0.100.0 から、利用者の Hi3D のモデル。v0.102.0 から口の中）。背鰭と尾鰭の材質の名前は fin・finblue のまま（壊すと、くすむ）。技の動きは、どれもモデルにあって、長さが同じ', () => {
    const g = glb();
    expect(g.skins[0]!.joints).toHaveLength(106);
    expect(g.animations).toHaveLength(41);
    expect(g.meshes[0]!.primitives.reduce((n, p) => n + g.accessors[p.indices]!.count / 3, 0)).toBe(201262);
    expect(g.materials.map((m) => m.name)).toEqual(['plate', 'fin', 'finblue', 'mouth']);
    const clips = new Map(g.animations.map((a) => [a.name, a.extras.durationTicks]));
    for (const a of c.actions.values()) if (a.actionId.startsWith('monster.alvoda.')) expect(clips.get(a.clip), a.actionId).toBe(a.durationTicks);
    for (const n of ['idle', 'walk', 'run', 'limp', 'death', 'capture', 'topple', 'flinch_body', 'trap', 'paralysis', 'stun', 'sleep', 'dive_refill']) expect(clips.has('av_' + n), n).toBe(true);
    for (const f of ['build_alvoda.py', 'hi3d_rig.py', 'hi3d_body.py', '../../art-source/monster/alvoda/hi3d/alvoda_hi3d.glb', 'art_model.py', 'art_textures.py', 'blender_ao.py', 'blender_ao.npz', '../sculptkit.py', 'bake_alvoda.py', 'gen_equipment.py', 'field_setup.py', 'ensure.mjs', 'ensure_assets.py', 'validate_alvoda.py', 'README.md']) expect(existsSync(new URL('../tools/alvoda/' + f, import.meta.url)), f).toBe(true);
  });
});

describe('瀑鰭獣の系列の装備（tools/alvoda/gen_equipment.py の出力）', () => {
  const FAMILIES = ['heavy_blade', 'guard_blade', 'twin_blades', 'long_blade', 'war_maul', 'long_lance', 'ring_bow', 'hunting_horn', 'gunlance', 'light_bowgun', 'heavy_bowgun'];
  const SLOTS = ['head', 'chest', 'arms', 'waist', 'legs'];
  it('武器 33（11 系統 × 3 級。水属性 20・29・42）、防具 15（水に強く、雷と氷に弱い。個別属性耐性と属性調律の水・息継ぎ）、レシピ 48。希少度は 3・5・7', () => {
    const weapons = [...c.weapons.values()].filter((w) => w.series === 'series.alvoda');
    const armor = [...c.armor.values()].filter((a) => a.series === 'series.alvoda');
    const recipes = [...c.recipes.values()].filter((r) => r.id.includes('.alvoda.'));
    expect([weapons.length, armor.length, recipes.length]).toEqual([33, 15, 48]);
    const others = new Set([...c.weapons.values(), ...c.armor.values()].filter((x) => x.series !== 'series.alvoda').map((x) => x.name));
    expect(new Set([...weapons, ...armor].map((x) => x.name)).size).toBe(48);
    expect([...weapons, ...armor].filter((x) => others.has(x.name)).map((x) => x.name)).toEqual([]);
    for (const r of [1, 2, 3]) {
      for (const fam of FAMILIES) {
        const w = c.weapons.get(`weapon.${fam}.alvoda.r${r}`)!;
        expect([w.family, w.rankId, w.element], w.id).toEqual([fam, `rank.${r}`, { type: 'water', value: [20, 29, 42][r - 1] }]);
        expect(gearRarity(c, w.id), w.id).toBe([3, 5, 7][r - 1]);
        expect(w.attack - c.weapons.get(`weapon.${fam}.borgam.r${r}`)!.attack, w.id).toBe(1);
      }
      for (const slot of SLOTS) {
        const a = c.armor.get(`armor.${slot}.alvoda.r${r}`)!;
        expect([a.slot, a.resist], a.id).toEqual([slot, { water: 3, thunder: -2, ice: -1 }]);
        expect(a.skill, a.id).toEqual(slot === 'legs' ? { id: 'stamina_recovery', points: 1 } : { id: slot === 'head' || slot === 'waist' ? 'element_resistance' : 'element_tuning', element: 'water', points: 1 });
        expect(a.defense, a.id).toBeGreaterThan(c.armor.get(`armor.${slot}.delvas.r${r}`)!.defense - 1);
      }
    }
    // 一式: 水の耐性 = 3 × 5 + 個別属性耐性 2、属性調律 2、息継ぎ 1
    const g = computeGear(c, c.weapons.get('weapon.heavy_blade.alvoda.r1')!, SLOTS.map((slot) => `armor.${slot}.alvoda.r1`));
    expect([g.levels.get('element_resistance:water'), g.levels.get('element_tuning:water'), g.levels.get('stamina_recovery')]).toEqual([2, 2, 1]);
    expect(g.resist.water).toBeGreaterThan(15);
    // 属性調律（水）は、水の武器を持っている時だけ効く（Lv2 = 7%）。ほかの属性の武器では効かない
    expect(g.element).toBeCloseTo(1.07, 6);
    expect(computeGear(c, c.weapons.get('weapon.heavy_blade.borgam.r1')!, SLOTS.map((slot) => `armor.${slot}.alvoda.r1`)).element).toBe(1);
    // 同じ直しで、フロストアルド（氷）・ボルガム（雷）の系列の属性調律も、その属性の武器で効くようになった
    expect(computeGear(c, c.weapons.get('weapon.heavy_blade.frostald.r1')!, SLOTS.map((slot) => `armor.${slot}.frostald.r1`)).element).toBeGreaterThan(1);
    expect(computeGear(c, c.weapons.get('weapon.heavy_blade.borgam.r1')!, SLOTS.map((slot) => `armor.${slot}.borgam.r1`)).element).toBeGreaterThan(1);
  });

  it('初級は作る・上の級は 1 つ下からの強化。素材は、その級のアルヴォーダの依頼で、どれも手に入る。素材 18 のどれにも、使い道がある', () => {
    const used = new Set<string>();
    for (const r of [...c.recipes.values()].filter((x) => x.id.includes('.alvoda.'))) {
      const rank = Number(r.id.at(-1));
      expect(r.kind, r.id).toBe(rank === 1 ? (('resultWeaponId' in r) ? 'craft' : 'armor_craft') : (('resultWeaponId' in r) ? 'upgrade' : 'armor_upgrade'));
      const have = questMaterials(c, c.quests.get(q(rank))!);
      for (const it of r.cost.items) { expect(have.has(it.itemId), `${r.id}: ${it.itemId}`).toBe(true); used.add(it.itemId); }
      expect(new Set(r.cost.items.map((x) => x.itemId)).size, r.id).toBe(r.cost.items.length);
    }
    expect([...c.materials.keys()].filter((id) => id.startsWith('mat.alvoda.') && !used.has(id))).toEqual([]);
    const r = c.recipes.get('recipe.craft.weapon.alvoda.heavy_blade.r1')!;
    const base = newSave(c, { now: '2026-11-29T00:00:00Z', appVersion: 'test', contentVersion: 'test' });
    const doc: SaveDoc = { ...base, money: r.cost.money, items: Object.fromEntries(r.cost.items.map((x) => [x.itemId, x.count])) };
    expect(craftRankOpen(doc, c, r)).toBe(true);
    expect(craft(doc, r).weapons).toContain('weapon.heavy_blade.alvoda.r1');
  });

  it('水は、ボルガムとデルヴァスの弱点（部位の属性の係数が上がる）で、アルヴォーダ自身には効きにくい', () => {
    const zone = (id: string, part: string): number => { const d = c.monsters.get(id)!; return typedElementZone(c, d, d.parts.find((p) => p.id === part)!, 'water'); };
    const plain = (id: string, part: string): number => c.monsters.get(id)!.parts.find((p) => p.id === part)!.elementZone ?? 0;
    expect(zone('monster.borgam', 'head')).toBeGreaterThan(plain('monster.borgam', 'head'));
    expect(zone('monster.delvas', 'head')).toBeGreaterThan(plain('monster.delvas', 'head'));
    expect(zone('monster.alvoda', 'head')).toBeLessThan(plain('monster.alvoda', 'head'));
  });
});

describe('狩りの通し: 初級のアルヴォーダ（体力 2450）', () => {
  // tests/huntBot.ts の狩人（防具は輝殻、武器は最初の物）。1 つの狩場（銅苔段丘の調査区画。水場がある）
  it('響笛・銃槍・軽弩・重弩で、制限時間（25 分）の内に討伐する。力尽きるのは 1 度まで', () => {
    let hurt = 0;
    for (const f of ['hunting_horn', 'gunlance', 'light_bowgun', 'heavy_bowgun']) {
      const l = hunt(c, f, { questId: q(1) });
      expect([l.phase, l.reason], f).toEqual(['success', 'slay']);
      expect(l.monsterMaxHp, f).toBe(2450);
      expect(l.faints, f).toBeLessThanOrEqual(1);
      expect(l.ticks, f).toBeLessThan(90000);
      hurt += l.hurt;
    }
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
