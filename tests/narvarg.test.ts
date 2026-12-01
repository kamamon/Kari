// ★4 の大型 = 氷鬚獣ナルヴァーグ（No.14。v0.113.0。docs/spec.md の 48 章。D-222）。
// 利用者の Hi3D のモデル（A2.glb）に、Claude が骨・動き・技・素材・依頼を付けた種。中級（★4）で初めて出る。
// 体と動きは tools/narvarg/build_narvarg.py、戦闘データは bake_narvarg.py（npm run narvarg:bake）、装備は gen_equipment.py、狩場は field_setup.py。
import { existsSync, readFileSync } from 'node:fs';
import { beforeAll, describe, expect, it } from 'vitest';
import type { Content } from '../src/data/schemas';
import { newRun } from '../src/game/action';
import { applyDamageToMonster } from '../src/game/monster';
import { Simulation } from '../src/game/sim';
import { newSave, questUnlocked } from '../src/save/profile';
import { itemInfo } from '../src/data/itemInfo';
import { baseOptions, Btn, frame, loadContent } from './helpers';
import { hunt } from './huntBot';

let c: Content;
beforeAll(async () => { c = await loadContent(); });
const KEY = 'narvarg';
const q = (r: number): string => `quest.${KEY}.r${r}`;
const A = (n: string): string => `monster.${KEY}.${n}`;
const ATTACKS = ['bite', 'fluke_sweep', 'shoulder_l', 'shoulder_r', 'charge', 'breath', 'breath_triple', 'fluke_slam', 'belly_slide', 'body_press', 'backstep_breath'];
const URGENT = ['quest.veilarn.r1', 'quest.ignavorg.r1'];
const HP: Record<number, number> = { 1: 3600, 2: 6000, 3: 9800 };
const SPEED: Record<number, number> = { 1: 2.5, 2: 2.7, 3: 2.9 };
const MONEY: Record<number, number> = { 2: 3600, 3: 5200 };

describe('氷鬚獣ナルヴァーグ', () => {
  it('依頼 3 件: 初級の ★4（v0.118.0。★4 の緊急 2 件の後）・中級・上級（中級・上級は、いま受付から隠している）。体力・速さは級ごと。鉛雲高地のエリア 3 から出て、巡り方のとおり', () => {
    for (const r of [1, 2, 3]) {
      const d = c.quests.get(q(r))!;
      expect([d.fieldId, d.mapId, d.targetMonsterId, d.rankId]).toEqual(['field.leadcloud', 'map.leadcloud.survey', `monster.${KEY}`, `rank.${r}`]);
      expect([d.board?.stars, d.board?.lane, !!d.hidden]).toEqual([r === 3 ? 6 : 4, 'free', r > 1]);
      const sim = new Simulation(c, baseOptions({ questId: q(r), field: true }));
      const m = sim.monsters[0]!;
      expect(m.hp).toBe(HP[r]);
      expect(m.def.moveSpeed).toBe(SPEED[r]);
      expect(sim.monsterArea(m)?.id).toBe('a3');
    }
    expect(c.fields.get('field.leadcloud')!.routes[`monster.${KEY}`]).toEqual({ start: 'a3', roam: ['a3', 'a2', 'a6', 'a7', 'a4'], nest: 'a8' });
  });

  it('初級の ★4 の依頼は、★4 へ上がる緊急 2 件の両方の後に開く（v0.118.0）。中級は段の道の初級の後・上級は段の道の中級と自分の中級の後', () => {
    expect(c.quests.get(q(1))!.requires).toEqual(URGENT);
    expect(c.quests.get(q(2))!.requires).toEqual(['quest.basin.003']);
    expect(c.quests.get(q(3))!.requires).toEqual(['quest.basin.r2.001', q(2)]);
    const doc = newSave(c, { now: '2026-12-01T00:00:00Z', appVersion: 'test', contentVersion: 'test' });
    const d = c.quests.get(q(1))!;
    expect(questUnlocked(doc, d)).toBe(false);
    for (const id of d.requires ?? []) doc.progress.questClears[id] = 1;
    expect(questUnlocked(doc, d)).toBe(true);
    doc.progress.questClears['quest.ignavorg.r1'] = 0;
    expect(questUnlocked(doc, d)).toBe(false);
  });

  it('大型の基準: 技 18（攻撃 11・咆哮・威嚇・退き・向き直り 4）。攻撃の全部に後隙の反撃（30 tick 以上）。突進と腹滑りは制動を持つ。氷属性、弱点は火と雷', () => {
    const m = c.monsters.get(`monster.${KEY}`)!;
    expect(m.ai.choices).toHaveLength(13);
    for (const n of ATTACKS) {
      const a = c.actions.get(A(n))!;
      expect(a.hitWindows.length, n).toBeGreaterThan(0);
      expect(a.opening!.to - a.opening!.from, n).toBeGreaterThanOrEqual(30);
    }
    expect([...c.actions.keys()].filter((id) => id.startsWith(`monster.${KEY}.`))).toHaveLength(18);
    expect(c.actions.get(A('charge'))!.brake).toEqual({ from: 52, to: 176 });
    expect(c.actions.get(A('belly_slide'))!.brake).toEqual({ from: 104, to: 196 });
    expect(c.actions.get(A('fluke_sweep'))!.spin).toEqual({ from: 56, to: 100, degrees: 360 });
    expect([m.element, m.weak, m.resist]).toEqual(['ice', ['fire', 'thunder'], ['ice', 'water']]);
    // 息は、口の前から一列に落ちる氷の地面の判定。尾びれの叩きつけは、体の周りに氷が突き出る
    const hz = c.actions.get(A('breath'))!.hazards![0]!;
    expect([hz.pattern, hz.look]).toEqual(['line', 'ice']);
    expect(c.actions.get(A('breath_triple'))!.hazards).toHaveLength(3);
    expect(c.actions.get(A('fluke_slam'))!.hazards!.map((h) => [h.pattern, h.look, h.count])).toEqual([['around', 'ice', 6]]);
  });

  it('部位: 頭と尾びれは壊せる。後脚で転倒。転倒・怯み・気絶・眠りの表がある。尾びれを壊すと、尾びれの叩きつけを選ばない', () => {
    const m = c.monsters.get(`monster.${KEY}`)!;
    expect(m.parts.map((p) => p.id)).toEqual(['head', 'neck', 'fluke', 'tail', 'arm_l', 'arm_r', 'hind', 'body']);
    expect(m.parts.filter((p) => p.breakDurability).map((p) => p.id)).toEqual(['head', 'fluke']);
    expect(m.parts.find((p) => p.flinch?.topple)!.id).toBe('hind');
    expect(Object.keys(m.follow!.states ?? {}).sort()).toEqual(['flinch', 'stun', 'topple']);
    // 尾びれの叩きつけだけが出る所（真後ろ・近く）に狩人を置いて、壊す前と後で選ぶ技を比べる
    const picks = (broken: boolean): Set<string> => {
      const out = new Set<string>();
      for (let seed = 1; seed <= 40; seed++) {
        const s = new Simulation(c, baseOptions({ questId: q(2), seed }));
        const mm = s.monsters[0]!;
        if (broken) mm.parts[mm.def.parts.findIndex((p) => p.id === 'fluke')]!.broken = true;
        mm.aware = true; mm.cooldown = 0;
        s.player.pos.x = mm.pos.x - Math.sin(mm.yaw) * 5; s.player.pos.z = mm.pos.z - Math.cos(mm.yaw) * 5;
        for (let i = 0; i < 40 && !mm.action; i++) s.step(frame());
        if (mm.action) out.add(mm.action.def.actionId);
      }
      return out;
    };
    expect(picks(true).has(A('fluke_slam'))).toBe(false);
  });

  it('腹滑りは、倒れ込んでから長く前へ滑る（技の移動は 20m。壁や岩で止まることがあるので、12m より先へ進むことを確かめる）', () => {
    const s = new Simulation(c, baseOptions({ questId: q(2), monsterAttacks: false }));
    const m = s.monsters[0]!;
    m.aware = true; m.aiEnabled = false; m.cooldown = 99999;
    const x0 = m.pos.x, z0 = m.pos.z;
    m.action = newRun(c.actions.get(A('belly_slide'))!, 999, m.yaw);
    for (let i = 0; i < 290; i++) s.step(frame());
    expect(Math.hypot(m.pos.x - x0, m.pos.z - z0)).toBeGreaterThan(12);
  });

  it('中級・上級とも討伐して 3 回剥ぎ取れる。報酬金。素材 12 は絵が決まり、説明に種の名前が出て、売れる。系列の装備 22・10・32（中級を工房で作る）', () => {
    for (const r of [2, 3]) {
      const s = new Simulation(c, baseOptions({ questId: q(r) })), m = s.monsters[0]!;
      applyDamageToMonster(m, m.def.parts.findIndex((p) => p.id === 'body'), m.hp + 1, 'cut', s);
      s.step(frame());
      expect(s.hunt?.reason).toBe('slay');
      for (let i = 0; i < 3; i++) s.carve('body');
      expect(s.hunt!.loot.filter((x) => x.source === 'carve')).toHaveLength(3);
      s.step(frame({ pressed: Btn.Retire }));
      expect(s.hunt?.rewards?.money).toBe(MONEY[r]);
    }
    const mats = [...c.materials.keys()].filter((id) => id.startsWith(`mat.${KEY}.`));
    expect(mats).toHaveLength(18); // 初級 6（v0.118.0。tools/rank1/gen.mjs）・中級 6・上級 6
    for (const id of mats) {
      const info = itemInfo(c, id);
      expect(info.picto, id).not.toBe('unknown');
      expect(info.sources.join(' '), id).toContain('ナルヴァーグ');
      expect(c.shop.sell.some((x) => x.itemId === id), id).toBe(true);
    }
    const w = [...c.weapons.values()].filter((x) => x.series === `series.${KEY}`);
    const a = [...c.armor.values()].filter((x) => x.series === `series.${KEY}`);
    expect([w.length, a.length]).toEqual([22, 10]);
    for (const x of w) expect(x.element.type, x.id).toBe('ice');
    const rec = [...c.recipes.values()].filter((x) => x.id.includes(`.${KEY}.`));
    expect(rec).toHaveLength(32);
    expect(rec.filter((x) => x.kind === 'craft' || x.kind === 'armor_craft').every((x) => x.id.endsWith('.r2'))).toBe(true);
  });

  it('モデル（npm run narvarg:build の出力）: 36 関節・31 の動き・198,464 三角形。技の動きは、どれもモデルにあって長さが同じ。尾びれの骨がある', () => {
    const raw = readFileSync(new URL(`../public/assets/models/monsters/${KEY}_game.glb`, import.meta.url));
    const g = JSON.parse(raw.toString('utf8', 20, 20 + raw.readUInt32LE(12))) as { nodes: { name: string }[]; skins: { joints: number[] }[]; animations: { name: string; extras: { durationTicks: number } }[]; meshes: { primitives: { indices: number }[] }[]; accessors: { count: number }[] };
    expect(g.skins[0]!.joints).toHaveLength(36);
    expect(g.nodes.some((n) => n.name === 'fluke')).toBe(true);
    const dur = new Map(g.animations.map((a) => [a.name, a.extras.durationTicks]));
    expect(g.animations).toHaveLength(31);
    expect(g.meshes[0]!.primitives.reduce((n, p) => n + g.accessors[p.indices]!.count / 3, 0)).toBe(198464);
    for (const a of c.actions.values()) if (a.actionId.startsWith(`monster.${KEY}.`)) expect(dur.get(a.clip), a.clip).toBe(a.durationTicks);
    expect(existsSync(new URL(`../art-source/monster/${KEY}/hi3d/${KEY}_hi3d.glb`, import.meta.url))).toBe(true);
    expect(c.monsters.get(`monster.${KEY}`)!.flight).toBeUndefined();
  });
});

describe('狩りの通し: ナルヴァーグ（中級の個体）', () => {
  // tests/huntBot.ts の狩人（防具は輝殻、武器は最初の物）。1 つの狩場
  it('重弩と銃槍で、制限時間（35 分）の内に討伐する', () => {
    for (const f of ['heavy_bowgun', 'gunlance']) {
      const l = hunt(c, f, { questId: q(2) });
      expect([l.phase, l.reason], f).toEqual(['success', 'slay']);
      expect(l.monsterMaxHp).toBe(HP[2]);
      expect(l.ticks).toBeLessThan(126000);
    }
  }, 600000);
});
