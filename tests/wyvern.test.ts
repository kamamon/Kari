// ★3 の緊急の 2 種: 霧翼竜ヴェイラーン（No.11）・焔殻竜イグナヴォルグ（No.12）（v0.110.0。docs/spec.md の 46 章。D-219）。
// 利用者の Hi3D のモデルに、Claude が骨・動き・技・素材・依頼を付けた種。体と動きは tools/wyvern/build_wyvern.py、
// 戦闘データは bake_wyvern.py（npm run veilarn:bake・ignavorg:bake）、装備は gen_equipment.py、狩場は field_setup.py。
import { existsSync, readFileSync } from 'node:fs';
import { beforeAll, describe, expect, it } from 'vitest';
import type { Content } from '../src/data/schemas';
import { newRun } from '../src/game/action';
import { applyDamageToMonster, monsterShapes } from '../src/game/monster';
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

describe('★3 から ★4 へ上がる緊急（星の関所）', () => {
  it('緊急は 2 件（★3・初級の受付）。グラボッグの初級と ★3 の 2 頭の狩猟の後に開く', () => {
    for (const id of URGENT) {
      const q = c.quests.get(id)!;
      expect([q.board?.stars, q.board?.lane, q.rankId]).toEqual([3, 'urgent', 'rank.1']);
      expect(q.requires).toEqual(['quest.grabog.r1', 'quest.spinegale.r1.twin']);
    }
    expect(c.board.starGates).toEqual([expect.objectContaining({ stars: 4, requires: URGENT })]);
  });

  it('★4 の依頼は、どれも 2 つの緊急の両方を条件に持つ（片方だけでは開かない）。★5 から上は、★4 の依頼を経て開く', () => {
    const four = [...c.quests.values()].filter((q) => q.board?.stars === 4);
    expect(four.length).toBeGreaterThanOrEqual(11);
    for (const q of four) {
      expect(q.requires, q.id).toEqual(expect.arrayContaining(URGENT));
      const doc = newSave(c, { now: '2026-12-01T00:00:00Z', appVersion: 'test', contentVersion: 'test' });
      for (const id of q.requires ?? []) doc.progress.questClears[id] = 1;
      expect(questUnlocked(doc, q), q.id).toBe(true);
      doc.progress.questClears['quest.ignavorg.r1'] = 0;
      expect(questUnlocked(doc, q), q.id).toBe(false);
      doc.progress.questClears['quest.ignavorg.r1'] = 1;
      doc.progress.questClears['quest.veilarn.r1'] = 0;
      expect(questUnlocked(doc, q), q.id).toBe(false);
    }
    for (const q of c.quests.values()) {
      if ((q.board?.stars ?? 0) <= 4) continue;
      expect((q.requires ?? []).some((id) => (c.quests.get(id)?.board?.stars ?? 0) >= 4), q.id).toBe(true);
    }
  });
});

for (const S of SPECIES) {
  const q = (r: number): string => `quest.${S.key}.r${r}`;
  const A = (n: string): string => `monster.${S.key}.${n}`;
  describe(`${S.key}`, () => {
    it('依頼 3 件: 緊急（★3）・中級（★4）・上級（★6）。体力・速さは級ごと。狩場のエリアから出て、巡り方のとおり', () => {
      for (const r of [1, 2, 3]) {
        const d = c.quests.get(q(r))!;
        expect([d.fieldId, d.mapId, d.targetMonsterId, d.rankId]).toEqual([`field.${S.field}`, `map.${S.field}.survey`, `monster.${S.key}`, `rank.${r}`]);
        expect(d.board?.stars).toBe([3, 4, 6][r - 1]);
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

    it('モデル（npm run 種:build の出力）: 49 関節・31 の動き。技の動きは、どれもモデルにあって長さが同じ', () => {
      const raw = readFileSync(new URL(`../public/assets/models/monsters/${S.key}_game.glb`, import.meta.url));
      const g = JSON.parse(raw.toString('utf8', 20, 20 + raw.readUInt32LE(12))) as { skins: { joints: number[] }[]; animations: { name: string; extras: { durationTicks: number } }[]; meshes: { primitives: { indices: number }[] }[]; accessors: { count: number }[] };
      expect(g.skins[0]!.joints).toHaveLength(49);
      expect(g.animations).toHaveLength(31);
      expect(g.meshes[0]!.primitives.reduce((n, p) => n + g.accessors[p.indices]!.count / 3, 0)).toBe(S.tris);
      const dur = new Map(g.animations.map((a) => [a.name, a.extras.durationTicks]));
      for (const a of c.actions.values()) if (a.actionId.startsWith(`monster.${S.key}.`)) expect(dur.get(a.clip), a.clip).toBe(a.durationTicks);
      expect(existsSync(new URL(`../art-source/monster/${S.key}/hi3d/${S.key}_hi3d.glb`, import.meta.url))).toBe(true);
    });
  });
}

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
