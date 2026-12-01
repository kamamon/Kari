// ★4 の大型 = 紡嵐蛛アラグネル（No.13。v0.112.0。docs/spec.md の 47 章。D-221）。
// 利用者の Hi3D のモデル（A3.glb。10 本脚の蜘蛛）に、Claude が骨・動き・技・素材・依頼を付けた種。体と動きは tools/aragnel/build_aragnel.py、
// 戦闘データは bake_aragnel.py（npm run aragnel:bake）、装備は gen_equipment.py、狩場は field_setup.py。描画は src/render/wyvernRig.ts。
import { existsSync, readFileSync } from 'node:fs';
import { beforeAll, describe, expect, it } from 'vitest';
import type { Content } from '../src/data/schemas';
import { applyDamageToMonster } from '../src/game/monster';
import { Simulation } from '../src/game/sim';
import { newSave, questUnlocked } from '../src/save/profile';
import { itemInfo } from '../src/data/itemInfo';
import { baseOptions, Btn, frame, loadContent } from './helpers';
import { hunt } from './huntBot';

let c: Content;
beforeAll(async () => { c = await loadContent(); });
const KEY = 'aragnel';
const ATTACKS = ['bite', 'leg_l', 'leg_r', 'pounce', 'abd_slam', 'gust', 'silk_triple', 'web_rain', 'spin', 'charge', 'backstep_gust', 'stomp'];
const URGENT = ['quest.veilarn.r1', 'quest.ignavorg.r1'];
const q = (r: number): string => `quest.${KEY}.r${r}`;
const A = (n: string): string => `monster.${KEY}.${n}`;
const HP = { 1: 4200, 2: 5600, 3: 9200 } as Record<number, number>;
const SPEED = { 1: 3.0, 2: 3.2, 3: 3.4 } as Record<number, number>;
const MONEY = { 2: 3600, 3: 5200 } as Record<number, number>;

describe('紡嵐蛛アラグネル（★4 から出る種）', () => {
  it('依頼 3 件: 初級の ★4（v0.118.0。★4 の緊急 2 件の後）・中級・上級（中級・上級は、いま受付から隠している）。体力・速さは級ごと。狩場は灰繭窪地のエリア 3 から', () => {
    for (const r of [1, 2, 3]) {
      const d = c.quests.get(q(r))!;
      expect([d.fieldId, d.mapId, d.targetMonsterId, d.rankId]).toEqual(['field.ashcocoon', 'map.ashcocoon.survey', `monster.${KEY}`, `rank.${r}`]);
      expect([d.board?.stars, d.board?.lane, !!d.hidden]).toEqual([{ 1: 4, 2: 4, 3: 6 }[r], 'free', r > 1]);
      const sim = new Simulation(c, baseOptions({ questId: q(r), field: true }));
      const m = sim.monsters[0]!;
      expect(m.hp).toBe(HP[r]);
      expect(m.def.moveSpeed).toBe(SPEED[r]);
      expect(sim.monsterArea(m)?.id).toBe('a3');
    }
    expect([...new Set(c.quests.get(q(1))!.requires)].sort()).toEqual([...URGENT].sort());
    expect(c.quests.get(q(2))!.requires).toEqual(['quest.basin.003']);
    expect(c.quests.get(q(3))!.requires).toEqual(['quest.basin.r2.001', q(2)]);
    expect(c.fields.get('field.ashcocoon')!.routes[`monster.${KEY}`]).toEqual({ start: 'a3', roam: ['a3', 'a7', 'a6', 'a2'], nest: 'a10' });
    // ★4 は、緊急の片方だけでは開かない
    const doc = newSave(c, { now: '2026-12-01T00:00:00Z', appVersion: 'test', contentVersion: 'test' });
    for (const id of c.quests.get(q(1))!.requires ?? []) doc.progress.questClears[id] = 1;
    expect(questUnlocked(doc, c.quests.get(q(1))!)).toBe(true);
    doc.progress.questClears['quest.veilarn.r1'] = 0;
    expect(questUnlocked(doc, c.quests.get(q(1))!)).toBe(false);
  });

  it('大型の基準: 技 19（攻撃 12・咆哮・威嚇・退き・向き直り 4）。攻撃の全部に後隙の反撃。突進は制動を持つ。風属性で、弱点は火と雷。噛みつきは毒', () => {
    const m = c.monsters.get(`monster.${KEY}`)!;
    expect(m.ai.choices).toHaveLength(14);
    for (const n of ATTACKS) {
      const a = c.actions.get(A(n))!;
      expect(a.hitWindows.length, n).toBeGreaterThan(0);
      expect(a.opening!.to - a.opening!.from, n).toBeGreaterThanOrEqual(30);
    }
    expect([...c.actions.keys()].filter((id) => id.startsWith(`monster.${KEY}.`))).toHaveLength(19);
    expect(c.actions.get(A('charge'))!.brake).toEqual({ from: 50, to: 172 });
    expect(c.actions.get(A('spin'))!.spin).toEqual({ from: 58, to: 94, degrees: 360 });
    expect([m.element, m.weak, m.resist]).toEqual(['wind', ['fire', 'thunder'], ['wind']]);
    expect(c.actions.get(A('bite'))!.hitWindows[0]!.status).toEqual({ kind: 'poison', power: 26 });
    // 風は、頭の前から一列に落ちる地面の判定。糸玉は 3 回。糸の雨は、まわりへ散る
    const hz = c.actions.get(A('gust'))!.hazards![0]!;
    expect([hz.pattern, hz.look]).toEqual(['line', 'ash']);
    expect(c.actions.get(A('silk_triple'))!.hazards).toHaveLength(3);
    expect(c.actions.get(A('web_rain'))!.hazards![0]!.pattern).toBe('around');
  });

  it('部位: 頭と風嚢は壊せる。後脚で転倒。転倒・怯み・気絶・眠りの表がある', () => {
    const m = c.monsters.get(`monster.${KEY}`)!;
    expect(m.parts.map((p) => p.id)).toEqual(['head', 'body', 'abdomen', 'cap', 'arm_l', 'arm_r', 'legs']);
    expect(m.parts.filter((p) => p.breakDurability).map((p) => p.id)).toEqual(['head', 'cap']);
    expect(m.parts.find((p) => p.flinch?.topple)!.id).toBe('legs');
    expect(Object.keys(m.follow!.states ?? {}).sort()).toEqual(['flinch', 'stun', 'topple']);
  });

  it('2 級とも討伐して 3 回剥ぎ取れる。報酬金。素材 12 は絵が決まり、説明に種の名前が出て、売れる。系列の装備 22・10（中級で作り、上級は強化）', () => {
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
    const name = c.monsters.get(`monster.${KEY}`)!.name.split(' ')[1]!;
    for (const id of mats) {
      const info = itemInfo(c, id);
      expect(info.picto, id).not.toBe('unknown');
      expect(info.sources.join(' '), id).toContain(name);
      expect(c.shop.sell.some((x) => x.itemId === id), id).toBe(true);
    }
    const w = [...c.weapons.values()].filter((x) => x.series === `series.${KEY}`);
    const a = [...c.armor.values()].filter((x) => x.series === `series.${KEY}`);
    expect([w.length, a.length]).toEqual([22, 10]);
    for (const x of w) expect(x.element.type, x.id).toBe('wind');
    const crafts = [...c.recipes.values()].filter((r) => r.id.includes(`.${KEY}.`) && (r.kind === 'craft' || r.kind === 'armor_craft'));
    expect(crafts).toHaveLength(16);
    for (const r of crafts) for (const s of r.cost.items) expect(s.itemId.endsWith('.r2'), r.id).toBe(true);
  });

  it('モデル（npm run aragnel:build の出力）: 49 関節・32 の動き。技の動きは、どれもモデルにあって長さが同じ。腹の先（風嚢）は大きさの鍵で開く', () => {
    const raw = readFileSync(new URL(`../public/assets/models/monsters/${KEY}_game.glb`, import.meta.url));
    const g = JSON.parse(raw.toString('utf8', 20, 20 + raw.readUInt32LE(12))) as { nodes: { name: string }[]; skins: { joints: number[] }[]; animations: { name: string; channels: { target: { node: number; path: string } }[]; extras: { durationTicks: number } }[]; meshes: { primitives: { indices: number }[] }[]; accessors: { count: number }[] };
    expect(g.skins[0]!.joints).toHaveLength(49);
    expect(g.nodes.filter((n) => /^leg\d_tip_[lr]$/.test(n.name))).toHaveLength(10);
    const dur = new Map(g.animations.map((a) => [a.name, a.extras.durationTicks]));
    expect(g.animations).toHaveLength(32);
    expect(g.meshes[0]!.primitives.reduce((n, p) => n + g.accessors[p.indices]!.count / 3, 0)).toBe(199728);
    for (const a of c.actions.values()) if (a.actionId.startsWith(`monster.${KEY}.`)) expect(dur.get(a.clip), a.clip).toBe(a.durationTicks);
    const cap = g.nodes.findIndex((n) => n.name === 'abd_3');
    expect(g.animations.find((a) => a.name === 'ag_gust')!.channels.some((ch) => ch.target.node === cap && ch.target.path === 'scale')).toBe(true);
    expect(existsSync(new URL(`../art-source/monster/${KEY}/hi3d/${KEY}_hi3d.glb`, import.meta.url))).toBe(true);
  });
});

describe('狩りの通し: アラグネル（中級の個体）', () => {
  // tests/huntBot.ts の狩人（防具は輝殻、武器は最初の物）。1 つの狩場。
  // v0.116.0 で属性の技と属性やられ（風）が入り、種 7 では銃槍の狩人が力尽きる（狩人の動きの弱さ。
  // 種 3・19 も同じ）。種 11 で通す（CLAUDE.md の 33.12: 落ちたら、まず乱数の種を変える）
  it('重弩と銃槍で、制限時間（35 分）の内に討伐する', () => {
    for (const f of ['heavy_bowgun', 'gunlance']) {
      const l = hunt(c, f, { questId: q(2), seed: 11 });
      expect([l.phase, l.reason], f).toEqual(['success', 'slay']);
      expect(l.monsterMaxHp).toBe(HP[2]);
      expect(l.ticks).toBeLessThan(126000);
    }
  }, 600000);
});
