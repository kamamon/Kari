// ★6 の大型 = 雷套竜ラメルザード（No.22）・轟管獣オルガノス（No.23）（v0.124.0。docs/spec.md の 56 章。D-233）。
// 利用者の Hi3D のモデル 2 体に、Claude が骨・動き・技・素材・依頼・装備を付けた種。初級の ★6 で初めて出る（★6 へ上がる緊急 = 看板モンスターの撃退の後）。
// 体と動きは tools/beast6/build.py、戦闘データは bake.py（npm run <種>:bake）、装備は gen_equipment.py、狩場は field_setup.py。種の表は tools/beast6/species/<種>.py。
import { existsSync, readFileSync } from 'node:fs';
import { beforeAll, describe, expect, it } from 'vitest';
import type { Content } from '../src/data/schemas';
import { requireName } from '../src/data/progression';
import { applyDamageToMonster, BREAK_LOCKS } from '../src/game/monster';
import { Simulation } from '../src/game/sim';
import { newSave, questUnlocked } from '../src/save/profile';
import { itemInfo } from '../src/data/itemInfo';
import { baseOptions, frame, Btn, loadContent } from './helpers';
import { hunt } from './huntBot';

let c: Content;
beforeAll(async () => { c = await loadContent(); });

interface Case {
  key: string; name: string; field: string; route: { start: string; roam: string[]; nest: string };
  attacks: string[]; parts: string[]; breakable: string[]; element: [string, string[], string[]];
  hp: number[]; speed: number[]; money: number[]; joints: number; triangles: number; mats: string;
  locks: Record<string, string>; status: string | null;
}
const CASES: Case[] = [
  {
    key: 'lamelzard', name: 'ラメルザード', field: 'glassplain', route: { start: 'a3', roam: ['a3', 'a2', 'a4', 'a7', 'a6', 'a9'], nest: 'a10' },
    attacks: ['bite', 'fan_sweep', 'shoulder_l', 'shoulder_r', 'charge', 'bolt', 'bolt_triple', 'backstep_bolt', 'fan_slam', 'discharge', 'body_press'],
    parts: ['head', 'mantle', 'fan', 'tail', 'arm_l', 'arm_r', 'hind', 'body'], breakable: ['head', 'mantle', 'fan'],
    element: ['thunder', ['ice', 'water'], ['thunder', 'wind']], hp: [4600, 7400, 11200], speed: [2.5, 2.7, 2.9], money: [2400, 4000, 5800],
    joints: 37, triangles: 199692, mats: '雷套竜', locks: { discharge: 'mantle', fan_slam: 'fan' }, status: null,
  },
  {
    key: 'organos', name: 'オルガノス', field: 'echohall', route: { start: 'a4', roam: ['a4', 'a5', 'a6', 'a7', 'a2'], nest: 'a8' },
    attacks: ['bite', 'tail_sweep', 'shoulder_l', 'shoulder_r', 'charge', 'blast', 'blast_triple', 'backstep_blast', 'resonance', 'head_slam', 'body_press'],
    parts: ['head', 'crest', 'sac', 'tail', 'arm_l', 'arm_r', 'hind', 'body'], breakable: ['crest', 'sac'],
    element: ['wind', ['fire', 'ice'], ['wind', 'water']], hp: [4900, 7800, 11800], speed: [2.3, 2.5, 2.7], money: [2500, 4100, 6000],
    joints: 36, triangles: 201242, mats: '轟管獣', locks: { resonance: 'crest', blast_triple: 'sac' }, status: 'stun',
  },
];

for (const K of CASES) {
  const q = (r: number): string => `quest.${K.key}.r${r}`;
  const A = (n: string): string => `monster.${K.key}.${n}`;
  describe(`★6 の大型 ${K.name}`, () => {
    it('依頼 3 件: 初級の ★6・中級・上級（中級・上級は、いま受付から隠している）。体力・速さは級ごと。狩場の巡り方のとおりに出る', () => {
      for (const r of [1, 2, 3]) {
        const d = c.quests.get(q(r))!;
        expect([d.fieldId, d.mapId, d.targetMonsterId, d.rankId]).toEqual([`field.${K.field}`, `map.${K.field}.survey`, `monster.${K.key}`, `rank.${r}`]);
        expect([d.board?.stars, d.board?.lane, !!d.hidden]).toEqual([r === 2 ? 5 : 6, 'free', r > 1]);
        const sim = new Simulation(c, baseOptions({ questId: q(r), field: true }));
        const m = sim.monsters[0]!;
        expect(m.hp).toBe(K.hp[r - 1]);
        expect(m.def.moveSpeed).toBe(K.speed[r - 1]);
        expect(sim.monsterArea(m)?.id).toBe(K.route.start);
      }
      expect(c.fields.get(`field.${K.field}`)!.routes[`monster.${K.key}`]).toEqual(K.route);
    });

    it('初級の ★6 の依頼は、★6 へ上がる緊急（看板モンスターの撃退。いま準備中）の後に開く = いまは開かない（D-233）', () => {
      const d = c.quests.get(q(1))!;
      expect(d.requires).toEqual(['plan.flagship.repel']);
      expect(requireName(c, 'plan.flagship.repel')).toBe('看板モンスターの撃退（準備中）');
      const doc = newSave(c, { now: '2026-12-02T00:00:00Z', appVersion: 'test', contentVersion: 'test' });
      for (const x of c.quests.values()) if (x.rankId === 'rank.1') doc.progress.questClears[x.id] = 1;
      doc.progress.questClears[q(1)] = 0;
      expect(questUnlocked(doc, d)).toBe(false);
      doc.progress.questClears['plan.flagship.repel'] = 1;   // 撃退の依頼ができたら、その達成で開く
      expect(questUnlocked(doc, d)).toBe(true);
    });

    it('大型の基準: 技 18（攻撃 11・咆哮・威嚇・退き・向き直り 4）。攻撃の全部に後隙の反撃（30 tick 以上）。突進は制動を持つ。属性と弱点', () => {
      const m = c.monsters.get(`monster.${K.key}`)!;
      expect(m.ai.choices).toHaveLength(13);
      for (const n of K.attacks) {
        const a = c.actions.get(A(n))!;
        expect(a.hitWindows.length, n).toBeGreaterThan(0);
        expect(a.opening!.to - a.opening!.from, n).toBeGreaterThanOrEqual(30);
      }
      expect([...c.actions.keys()].filter((id) => id.startsWith(`monster.${K.key}.`))).toHaveLength(18);
      expect(c.actions.get(A('charge'))!.brake).toEqual({ from: 52, to: 176 });
      expect([m.element, m.weak, m.resist]).toEqual(K.element);
      // 状態異常（轟管獣は、轟きで気絶）
      const st = new Set(K.attacks.flatMap((n) => c.actions.get(A(n))!.hitWindows.map((h) => h.status?.kind)).filter((x) => x));
      expect([...st]).toEqual(K.status ? [K.status] : []);
    });

    it('部位: 壊せる部位と、後脚で転倒。転倒・怯み・気絶の表がある。壊すと出さなくなる技（BREAK_LOCKS）は、その部位を壊すと選ばない', () => {
      const m = c.monsters.get(`monster.${K.key}`)!;
      expect(m.parts.map((p) => p.id)).toEqual(K.parts);
      expect(m.parts.filter((p) => p.breakDurability).map((p) => p.id)).toEqual(K.breakable);
      expect(m.parts.find((p) => p.flinch?.topple)!.id).toBe('hind');
      expect(Object.keys(m.follow!.states ?? {}).sort()).toEqual(['flinch', 'stun', 'topple']);
      expect(Object.fromEntries(Object.entries(BREAK_LOCKS).filter(([k]) => k.startsWith(`monster.${K.key}.`)).map(([k, v]) => [k.split('.').pop(), v]))).toEqual(K.locks);
      const picks = (broken: string | null): Set<string> => {
        const out = new Set<string>();
        for (let seed = 1; seed <= 60; seed++) {
          for (const back of [false, true]) {
            const s = new Simulation(c, baseOptions({ questId: q(1), seed }));
            const mm = s.monsters[0]!;
            if (broken) mm.parts[mm.def.parts.findIndex((p) => p.id === broken)]!.broken = true;
            mm.aware = true; mm.cooldown = 0;
            const d = back ? -5 : 5;
            s.player.pos.x = mm.pos.x + Math.sin(mm.yaw) * d; s.player.pos.z = mm.pos.z + Math.cos(mm.yaw) * d;
            for (let i = 0; i < 40 && !mm.action; i++) s.step(frame());
            if (mm.action) out.add(mm.action.def.actionId);
          }
        }
        return out;
      };
      for (const [n, part] of Object.entries(K.locks)) {
        expect(picks(part).has(A(n)), `${n} / ${part}`).toBe(false);
      }
    });

    it('どの級も討伐して 3 回剥ぎ取れる。報酬金。素材 18 は絵が決まり、説明に種の名前が出て、売れる。系列の装備 33・15・48（初級を工房で作る）', () => {
      for (const r of [1, 2, 3]) {
        const s = new Simulation(c, baseOptions({ questId: q(r) })), m = s.monsters[0]!;
        applyDamageToMonster(m, m.def.parts.findIndex((p) => p.id === 'body'), m.hp + 1, 'cut', s);
        s.step(frame());
        expect(s.hunt?.reason).toBe('slay');
        for (let i = 0; i < 3; i++) s.carve('body');
        expect(s.hunt!.loot.filter((x) => x.source === 'carve')).toHaveLength(3);
        s.step(frame({ pressed: Btn.Retire }));
        expect(s.hunt?.rewards?.money).toBe(K.money[r - 1]);
      }
      const mats = [...c.materials.keys()].filter((id) => id.startsWith(`mat.${K.key}.`));
      expect(mats).toHaveLength(18);
      for (const id of mats) {
        const info = itemInfo(c, id);
        expect(info.picto, id).not.toBe('unknown');
        expect(info.sources.join(' '), id).toContain(K.name);
        expect(c.shop.sell.some((x) => x.itemId === id), id).toBe(true);
        expect(c.materials.get(id)!.name.startsWith(K.mats), id).toBe(true);
      }
      const w = [...c.weapons.values()].filter((x) => x.series === `series.${K.key}`);
      const a = [...c.armor.values()].filter((x) => x.series === `series.${K.key}`);
      expect([w.length, a.length]).toEqual([33, 15]);
      for (const x of w) expect(x.element.type, x.id).toBe(K.element[0]);
      const rec = [...c.recipes.values()].filter((x) => x.id.includes(`.${K.key}.`));
      expect(rec).toHaveLength(48);
      expect(rec.filter((x) => x.kind === 'craft' || x.kind === 'armor_craft').every((x) => x.id.endsWith('.r1'))).toBe(true);
    });

    it(`モデル（npm run ${K.key}:build の出力）: ${K.joints} 関節・31 の動き・${K.triangles} 三角形。技の動きは、どれもモデルにあって長さが同じ`, () => {
      const raw = readFileSync(new URL(`../public/assets/models/monsters/${K.key}_game.glb`, import.meta.url));
      const g = JSON.parse(raw.toString('utf8', 20, 20 + raw.readUInt32LE(12))) as { nodes: { name: string }[]; skins: { joints: number[] }[]; animations: { name: string; extras: { durationTicks: number } }[]; meshes: { primitives: { indices: number }[] }[]; accessors: { count: number }[] };
      expect(g.skins[0]!.joints).toHaveLength(K.joints);
      const dur = new Map(g.animations.map((a) => [a.name, a.extras.durationTicks]));
      expect(g.animations).toHaveLength(31);
      expect(g.meshes[0]!.primitives.reduce((n, p) => n + g.accessors[p.indices]!.count / 3, 0)).toBe(K.triangles);
      for (const a of c.actions.values()) if (a.actionId.startsWith(`monster.${K.key}.`)) expect(dur.get(a.clip), a.clip).toBe(a.durationTicks);
      expect(existsSync(new URL(`../art-source/monster/${K.key}/hi3d/${K.key}_hi3d.glb`, import.meta.url))).toBe(true);
    });
  });

  describe(`狩りの通し: ${K.name}（初級の ★6 の個体）`, () => {
    // tests/huntBot.ts の狩人（防具は輝殻、武器は最初の物）。1 つの狩場
    it('重弩と銃槍で、制限時間（30 分）の内に討伐する', () => {
      for (const f of ['heavy_bowgun', 'gunlance']) {
        const l = hunt(c, f, { questId: q(1) });
        expect([l.phase, l.reason], f).toEqual(['success', 'slay']);
        expect(l.monsterMaxHp).toBe(K.hp[0]);
        expect(l.ticks).toBeLessThan(108000);
      }
    }, 600000);
  });
}
