// ★3 の緊急の 2 種: 霧翼竜ヴェイラーン（No.11）・焔殻竜イグナヴォルグ（No.12）（v0.110.0。docs/spec.md の 46 章。D-219）。
// 利用者の Hi3D のモデルに、Claude が骨・動き・技・素材・依頼を付けた種。体と動きは tools/wyvern/build_wyvern.py、
// 戦闘データは bake_wyvern.py（npm run veilarn:bake・ignavorg:bake）、装備は gen_equipment.py、狩場は field_setup.py。
import { existsSync, readFileSync } from 'node:fs';
import { beforeAll, describe, expect, it } from 'vitest';
import type { Content } from '../src/data/schemas';
import { newRun } from '../src/game/action';
import { applyDamageToMonster, monsterBlockers, monsterShapes } from '../src/game/monster';
import { Simulation } from '../src/game/sim';
import { newSave, questUnlocked } from '../src/save/profile';
import { itemInfo } from '../src/data/itemInfo';
import { baseOptions, Btn, frame, loadContent } from './helpers';
import { hunt } from './huntBot';

let c: Content;
beforeAll(async () => { c = await loadContent(); });
const SPECIES = [
  { key: 'veilarn', field: 'heavyfog', element: 'mist', weak: ['fire', 'wind'], resist: ['mist', 'ice'], hp: [3200, 5900, 9600], speed: [3.0, 3.2, 3.4], start: 'a3', route: ['a3', 'a2', 'a6', 'a4'], tris: 199732, look: 'mist', status: 'sleep', money: [2600, 3300, 4900] },
  { key: 'ignavorg', field: 'emberplateau', element: 'fire', weak: ['water', 'ice'], resist: ['fire'], hp: [3400, 6200, 10000], speed: [2.6, 2.8, 3.0], start: 'a7', route: ['a7', 'a4', 'a2', 'a3', 'a6'], tris: 199522, look: 'fire', status: null, money: [2700, 3400, 5000] },
] as const;
const ATTACKS = ['bite', 'tail_spin', 'wing_l', 'wing_r', 'charge', 'breath', 'breath_triple', 'hover_rain', 'dive', 'stomp', 'backstep_breath'];
const URGENT = ['quest.veilarn.r1', 'quest.ignavorg.r1'];

describe('★3 から ★4 へ上がる緊急（v0.118.0 から、★4 の一覧に出る。D-227。全体は tests/progression.test.ts）', () => {
  it('緊急は 2 件（★4・初級の受付）。★3 の狩りと ★3 の緊急（ボルガム）の全部の後に開く', () => {
    for (const id of URGENT) {
      const q = c.quests.get(id)!;
      expect([q.board?.stars, q.board?.lane, q.rankId]).toEqual([4, 'urgent', 'rank.1']);
      expect(q.requires).toEqual(['quest.borgam.r1', 'quest.delvas.r1', 'quest.alvoda.r1', 'quest.gravants.r1', 'quest.grabog.r1', 'quest.spinegale.r1.twin']);
    }
  });

  it('初級の ★4 のほかの依頼は、どれも 2 つの緊急の両方を条件に持つ（片方だけでは開かない）', () => {
    const four = [...c.quests.values()].filter((q) => q.rankId === 'rank.1' && q.board?.stars === 4 && q.board.lane !== 'urgent');
    expect(four.map((q) => q.id).sort()).toEqual(['quest.aragnel.r1', 'quest.balkadon.r1', 'quest.durgand.r1', 'quest.narvarg.r1', 'quest.nazrok.r1', 'quest.rimegale.r1', 'quest.skorva.r1']); // v0.119.0: ★4 の 4 種（D-228）
    for (const q of four) {
      expect(q.requires, q.id).toEqual(URGENT);
      const doc = newSave(c, { now: '2026-12-01T00:00:00Z', appVersion: 'test', contentVersion: 'test' });
      for (const id of q.requires ?? []) doc.progress.questClears[id] = 1;
      expect(questUnlocked(doc, q), q.id).toBe(true);
      doc.progress.questClears['quest.ignavorg.r1'] = 0;
      expect(questUnlocked(doc, q), q.id).toBe(false);
      doc.progress.questClears['quest.ignavorg.r1'] = 1;
      doc.progress.questClears['quest.veilarn.r1'] = 0;
      expect(questUnlocked(doc, q), q.id).toBe(false);
    }
  });
});

for (const S of SPECIES) {
  const q = (r: number): string => `quest.${S.key}.r${r}`;
  const A = (n: string): string => `monster.${S.key}.${n}`;
  describe(`${S.key}`, () => {
    it('依頼 3 件: 緊急（★4。v0.118.0）・中級（★4）・上級（★6）。体力・速さは級ごと。狩場のエリアから出て、巡り方のとおり', () => {
      for (const r of [1, 2, 3]) {
        const d = c.quests.get(q(r))!;
        expect([d.fieldId, d.mapId, d.targetMonsterId, d.rankId]).toEqual([`field.${S.field}`, `map.${S.field}.survey`, `monster.${S.key}`, `rank.${r}`]);
        expect(d.board?.stars).toBe([4, 4, 6][r - 1]);
        const sim = new Simulation(c, baseOptions({ questId: q(r), field: true }));
        const m = sim.monsters[0]!;
        expect(m.hp).toBe(S.hp[r - 1]);
        expect(m.def.moveSpeed).toBe(S.speed[r - 1]);
        expect(sim.monsterArea(m)?.id).toBe(S.start);
      }
      expect(c.quests.get(q(2))!.requires).toEqual(expect.arrayContaining(['quest.basin.003', ...URGENT]));
      expect(c.quests.get(q(3))!.requires).toEqual(['quest.basin.r2.001', q(2)]);
      expect(c.fields.get(`field.${S.field}`)!.routes[`monster.${S.key}`]).toEqual({ start: S.start, roam: [...S.route], nest: 'a10' });
    });

    it('大型の基準: 技 18（攻撃 11・咆哮・威嚇・退き・向き直り 4）。攻撃の全部に後隙の反撃。突進は制動を持つ。属性と弱点', () => {
      const m = c.monsters.get(`monster.${S.key}`)!;
      expect(m.ai.choices).toHaveLength(13);
      for (const n of ATTACKS) {
        const a = c.actions.get(A(n))!;
        expect(a.hitWindows.length, n).toBeGreaterThan(0);
        expect(a.opening!.to - a.opening!.from, n).toBeGreaterThanOrEqual(30);
      }
      expect([...c.actions.keys()].filter((id) => id.startsWith(`monster.${S.key}.`))).toHaveLength(18);
      expect(c.actions.get(A('charge'))!.brake).toEqual({ from: 52, to: 176 });
      expect(c.actions.get(A('tail_spin'))!.spin).toEqual({ from: 56, to: 100, degrees: 360 });
      expect([m.element, m.weak, m.resist]).toEqual([S.element, [...S.weak], [...S.resist]]);
      // 息は、口の前から狙った所へ一列に落ちる地面の判定（霧 = 眠り）
      const hz = c.actions.get(A('breath'))!.hazards![0]!;
      expect([hz.pattern, hz.look, hz.status?.kind ?? null]).toEqual(['line', S.look, S.status]);
      expect(c.actions.get(A('breath_triple'))!.hazards).toHaveLength(3);
    });

    it('空へ上がる技（空からの雨・急降下）の間、体の当たりは地面から高く上がり、降りると戻る', () => {
      for (const name of ['hover_rain', 'dive']) {
        const s = new Simulation(c, baseOptions({ questId: q(1), monsterAttacks: false }));
        const m = s.monsters[0]!;
        m.aware = true; m.aiEnabled = false; m.cooldown = 99999;
        m.action = newRun(c.actions.get(A(name))!, 999, m.yaw);
        const low = (): number => Math.min(...monsterShapes(m).filter((x) => m.def.parts[x.partIndex]!.id === 'body').map((x) => Math.min(x.a.y, (x.b ?? x.a).y)));
        const before = low();
        let top = before;
        for (let i = 0; i < 150; i++) { s.step(frame()); top = Math.max(top, low()); }
        expect(top - before, name).toBeGreaterThan(4);
      }
    });

    it('部位: 頭・左翼・右翼・尾は壊せる。後脚で転倒。転倒・怯み・気絶・眠りの表がある', () => {
      const m = c.monsters.get(`monster.${S.key}`)!;
      expect(m.parts.filter((p) => p.breakDurability).map((p) => p.id)).toEqual(['head', 'wing_l', 'wing_r', 'tail']);
      expect(m.parts.find((p) => p.flinch?.topple)!.id).toBe('hind');
      expect(Object.keys(m.follow!.states ?? {}).sort()).toEqual(['flinch', 'stun', 'topple']);
    });

    it('3 級とも討伐して 3 回剥ぎ取れる。報酬金。素材 18 は絵が決まり、説明に種の名前が出て、売れる。系列の装備 33・15・48', () => {
      for (const r of [1, 2, 3]) {
        const s = new Simulation(c, baseOptions({ questId: q(r) })), m = s.monsters[0]!;
        applyDamageToMonster(m, m.def.parts.findIndex((p) => p.id === 'body'), m.hp + 1, 'cut', s);
        s.step(frame());
        expect(s.hunt?.reason).toBe('slay');
        for (let i = 0; i < 3; i++) s.carve('body');
        expect(s.hunt!.loot.filter((x) => x.source === 'carve')).toHaveLength(3);
        s.step(frame({ pressed: Btn.Retire }));
        expect(s.hunt?.rewards?.money).toBe(S.money[r - 1]);
      }
      const mats = [...c.materials.keys()].filter((id) => id.startsWith(`mat.${S.key}.`));
      expect(mats).toHaveLength(18);
      const name = c.monsters.get(`monster.${S.key}`)!.name.split(' ')[1]!;
      for (const id of mats) {
        const info = itemInfo(c, id);
        expect(info.picto, id).not.toBe('unknown');
        expect(info.sources.join(' '), id).toContain(name);
        expect(c.shop.sell.some((x) => x.itemId === id), id).toBe(true);
      }
      const w = [...c.weapons.values()].filter((x) => x.series === `series.${S.key}`);
      const a = [...c.armor.values()].filter((x) => x.series === `series.${S.key}`);
      expect([w.length, a.length]).toEqual([33, 15]);
      for (const x of w) expect(x.element.type, x.id).toBe(S.element);
    });

    it('モデル（npm run 種:build の出力）: 49 関節・34 の動き（v0.111.0 で飛び立つ・飛ぶ・降り立つを足した）。技の動きは、どれもモデルにあって長さが同じ', () => {
      const raw = readFileSync(new URL(`../public/assets/models/monsters/${S.key}_game.glb`, import.meta.url));
      const g = JSON.parse(raw.toString('utf8', 20, 20 + raw.readUInt32LE(12))) as { skins: { joints: number[] }[]; animations: { name: string; extras: { durationTicks: number } }[]; meshes: { primitives: { indices: number }[] }[]; accessors: { count: number }[] };
      expect(g.skins[0]!.joints).toHaveLength(49);
      const dur = new Map(g.animations.map((a) => [a.name, a.extras.durationTicks]));
      expect(g.animations).toHaveLength(34);
      for (const n of ['takeoff', 'land']) expect(dur.get(`${S.key === 'veilarn' ? 'vl' : 'ig'}_${n}`)).toBe(c.monsters.get(`monster.${S.key}`)!.flight![`${n}Ticks` as 'takeoffTicks' | 'landTicks']);
      expect(g.meshes[0]!.primitives.reduce((n, p) => n + g.accessors[p.indices]!.count / 3, 0)).toBe(S.tris);
      for (const a of c.actions.values()) if (a.actionId.startsWith(`monster.${S.key}.`)) expect(dur.get(a.clip), a.clip).toBe(a.durationTicks);
      expect(existsSync(new URL(`../art-source/monster/${S.key}/hi3d/${S.key}_hi3d.glb`, import.meta.url))).toBe(true);
    });
  });
}

describe('飛んでエリアを移る（v0.111.0。D-220。2G の飛竜の移動）', () => {
  /** 居る時間を終わらせて、エリアを移るまで進める。tick ごとの段・高さ・エリアを返す */
  const flyOnce = (key: string, seed = 3) => {
    const sim = new Simulation(c, baseOptions({ questId: `quest.${key}.r1`, field: true, seed }));
    const m = sim.monsters[0]!;
    m.roam!.ticks = 1;
    const log: { phase: string; y: number; g: number; area: string; x: number; z: number }[] = [];
    let moved = '';
    for (let i = 0; i < 1200; i++) {
      sim.step(frame());
      for (const e of sim.drainEvents()) if (e.type === 'monster_move') moved = e.areaId;
      const f = m.roam!.fly;
      log.push({ phase: f?.phase ?? '-', y: m.pos.y, g: sim.world.groundHeight(m.pos.x, m.pos.z), area: m.roam!.areaId, x: m.pos.x, z: m.pos.z });
      if (moved && !f) break;
    }
    return { sim, m, log, moved };
  };

  for (const key of ['veilarn', 'ignavorg']) {
    it(`${key}: その場で飛び立ち、高く飛び去り、次のエリアの空から降りて、降り立つ（出口まで歩かない）`, () => {
      const { m, log, moved } = flyOnce(key);
      const F = m.def.flight!;
      const phases = log.map((x) => x.phase).filter((p, i, a) => p !== a[i - 1]);
      expect(phases).toEqual(['takeoff', 'out', 'in', 'land', '-']);
      const count = (p: string): number => log.filter((x) => x.phase === p).length;
      expect([count('takeoff'), count('in'), count('land')]).toEqual([F.takeoffTicks, F.inTicks, F.landTicks]);
      // 飛び立つ間は、その場（横へ動かない）。上がる高さは hover
      const take = log.filter((x) => x.phase === 'takeoff');
      expect(Math.hypot(take.at(-1)!.x - take[0]!.x, take.at(-1)!.z - take[0]!.z)).toBeLessThan(0.01);
      expect(Math.max(...take.map((x) => x.y - take[0]!.y))).toBeCloseTo(F.hover, 1);
      // 飛び去る間に hover + climb まで上がり、エリアを移る。降りてきて、着く所で地面に立つ
      expect(Math.max(...log.map((x) => x.y))).toBeGreaterThan(F.hover + F.climb - 0.5);
      expect(moved).toBe(m.roam!.areaId);
      expect(log.find((x) => x.phase === 'in')!.area).toBe(moved);
      const end = log.at(-1)!;
      expect(end.y).toBeCloseTo(end.g, 5);
      const area = c.fields.get(`field.${SPECIES.find((s) => s.key === key)!.field}`)!.areas.find((a) => a.id === moved)!;
      expect(area.exits.length).toBeGreaterThan(0);
      // 1 回の移動は 10 秒足らず（歩く種は出口まで歩く）
      expect(log.length).toBeLessThan(F.takeoffTicks + F.outTicks + F.inTicks + F.landTicks + 5);
    });
  }

  it('高い所（飛び去る・降りてくる）では怯まない。低い所（飛び立つ）で怯むと、地面へ落ちて、そのエリアに残る', () => {
    const { sim, m } = (() => {
      const sim = new Simulation(c, baseOptions({ questId: 'quest.veilarn.r1', field: true, seed: 3 }));
      return { sim, m: sim.monsters[0]! };
    })();
    m.roam!.ticks = 1;
    const area0 = m.roam!.areaId;
    while (!(m.roam!.fly?.phase === 'takeoff' && m.roam!.fly.t >= 70)) sim.step(frame());
    const head = m.def.parts.findIndex((p) => p.id === 'head');
    applyDamageToMonster(m, head, 600, 'blunt', sim);
    expect(m.staggerTicks).toBeGreaterThan(0);
    let landed = -1;
    for (let i = 0; i < 300 && landed < 0; i++) {
      sim.step(frame());
      if (!m.roam!.fly) landed = i;
    }
    expect(landed).toBeGreaterThan(0);
    expect(m.pos.y).toBeCloseTo(sim.world.groundHeight(m.pos.x, m.pos.z), 5);
    expect(m.roam!.areaId).toBe(area0);
    expect(m.roam!.state).toBe('stay');
    // もう一度移ろうとして、今度は高い所で叩いても、怯まずに飛び去る
    m.roam!.ticks = 1;
    m.staggerTicks = 0;
    while ((m.roam!.fly?.phase as string | undefined) !== 'out') sim.step(frame());
    for (let i = 0; i < 20; i++) sim.step(frame());
    m.flinchImmune = 0;
    applyDamageToMonster(m, head, 600, 'blunt', sim);
    sim.step(frame());
    expect([m.staggerTicks, m.roam!.fly?.phase]).toEqual([0, 'out']);
  });

  it('飛んでいる間（地面から 2.5m より上）は、狩人と押し合わない', () => {
    const sim = new Simulation(c, baseOptions({ questId: 'quest.ignavorg.r1', field: true, seed: 3 }));
    const m = sim.monsters[0]!;
    m.roam!.ticks = 1;
    while (m.roam!.fly?.phase !== 'out') sim.step(frame());
    expect(monsterBlockers(m)).toEqual([]);
  });
});

describe('狩りの通し: 緊急の 2 種（初級の個体）', () => {
  // tests/huntBot.ts の狩人（防具は輝殻、武器は最初の物）。1 つの狩場
  it('重弩と銃槍で、制限時間（30 分）の内に討伐する', () => {
    for (const S of SPECIES) {
      for (const f of ['heavy_bowgun', 'gunlance']) {
        const l = hunt(c, f, { questId: `quest.${S.key}.r1` });
        expect([l.phase, l.reason], `${S.key} ${f}`).toEqual(['success', 'slay']);
        expect(l.monsterMaxHp).toBe(S.hp[0]);
        expect(l.ticks).toBeLessThan(108000);
      }
    }
  }, 600000);
});
