// 沼呑蛙グラボッグ（v0.109.0。docs/spec.md の 45 章。D-218）。利用者の Hi3D のモデルに、Claude が骨・動き・技・素材・依頼を付けた種。
// 体と動きは tools/grabog/build_grabog.py、戦闘データは bake_grabog.py（npm run grabog:bake）、装備は gen_equipment.py、狩場は field_setup.py。
import { existsSync, readFileSync } from 'node:fs';
import { beforeAll, describe, expect, it } from 'vitest';
import type { Content } from '../src/data/schemas';
import { newRun } from '../src/game/action';
import { applyDamageToMonster, monsterShapes, type MonsterState } from '../src/game/monster';
import { Simulation } from '../src/game/sim';
import { newSave, questUnlocked } from '../src/save/profile';
import { itemInfo } from '../src/data/itemInfo';
import { baseOptions, Btn, frame, loadContent } from './helpers';
import { hunt } from './huntBot';

let c: Content;
beforeAll(async () => { c = await loadContent(); });
const q = (r: number): string => `quest.grabog.r${r}`;
const A = (n: string): string => `monster.grabog.${n}`;
const ATTACKS = ['bite', 'tongue', 'tongue_l', 'tongue_r', 'slap_l', 'slap_r', 'kick', 'hop_crush', 'leap', 'belly_flop', 'spin', 'spit', 'croak_blast', 'hop_rush'];
const glb = (): { skins: { joints: number[] }[]; nodes: { name: string }[]; animations: { name: string; channels: { target: { path: string } }[]; extras: { durationTicks: number } }[]; meshes: { primitives: { indices: number }[] }[]; accessors: { count: number }[]; materials: { name: string }[]; extras: { size: number[] } } => {
  const raw = readFileSync(new URL('../public/assets/models/monsters/grabog_game.glb', import.meta.url));
  return JSON.parse(raw.toString('utf8', 20, 20 + raw.readUInt32LE(12)));
};
const start = (name: string): { s: Simulation; m: MonsterState } => {
  const s = new Simulation(c, baseOptions({ questId: q(1), monsterAttacks: false }));
  const m = s.monsters[0]!;
  m.aware = true; m.aiEnabled = false; m.cooldown = 99999;
  m.action = newRun(c.actions.get(A(name))!, 999, m.yaw);
  return { s, m };
};

describe('沼呑蛙グラボッグ', () => {
  it('初級〜上級の 3 件: 初級は ★3（ボルガムの緊急の後。v0.118.0）、上の級は、ガルドロスの段の道と自分の 1 つ下で開く。沈根沢地のエリア 3 に居て、巣はエリア 9', () => {
    const doc = newSave(c, { now: '2026-12-01T00:00:00Z', appVersion: 'test', contentVersion: 'test' });
    expect(c.quests.get(q(1))!.requires).toEqual(['quest.borgam.r1']); // v0.118.0: ★3（ボルガムの緊急の後）
    expect(c.quests.get(q(2))!.requires).toEqual(['quest.basin.003', q(1)]); // v0.118.0: 初級は星の進め方の表（tests/progression.test.ts）。中級は、ガルドロスの初級と自分の初級の後（星の関所を外した）
    expect(c.quests.get(q(3))!.requires).toEqual(['quest.basin.r2.001', q(2)]);
    for (const r of [1, 2, 3]) {
      const d = c.quests.get(q(r))!;
      expect([d.fieldId, d.mapId, d.targetMonsterId, d.rankId]).toEqual(['field.sunkenroot', 'map.sunkenroot.survey', 'monster.grabog', `rank.${r}`]);
      expect([d.board?.stars, d.fieldTimeLimitTicks]).toEqual([[3, 4, 6][r - 1], [25, 35, 45][r - 1]! * 3600]);
      expect(questUnlocked(doc, d)).toBe(false);
      for (const x of d.requires ?? []) doc.progress.questClears[x] = 1;
      expect(questUnlocked(doc, d)).toBe(true);
      const sim = new Simulation(c, baseOptions({ questId: q(r), field: true }));
      const m = sim.monsters[0]!;
      expect(m.hp).toBe([2500, 5200, 8800][r - 1]);
      expect(m.def.moveSpeed).toBe([2.6, 2.8, 3.0][r - 1]);
      expect(sim.monsterArea(m)?.id).toBe('a3');
    }
    expect(c.fields.get('field.sunkenroot')!.routes['monster.grabog']).toEqual({ start: 'a3', roam: ['a3', 'a2', 'a6', 'a8', 'a7'], nest: 'a9' });
  });

  it('フィールド（沈根沢地）で、巡り方のとおりにエリアを移る（3 → 2 → 6 → 8 → 7）。弱ると、巣（エリア 9）へ行って眠る', () => {
    const s = new Simulation(c, baseOptions({ questId: q(1), field: true })), m = s.monsters[0]!;
    const stays: string[] = [];
    let area = m.roam!.areaId, since = 0, slept = '';
    for (let i = 1; i <= 44000 && !slept; i++) {
      s.step(frame());
      if (m.roam!.areaId !== area) {
        if (i - since >= 1000) stays.push(area);
        area = m.roam!.areaId; since = i;
      }
      if (i === 40000) m.hp = Math.round(m.def.hp * 0.15);
      if (m.roam!.state === 'sleep') slept = m.roam!.areaId;
    }
    expect(stays.slice(0, 5)).toEqual(['a3', 'a2', 'a6', 'a8', 'a7']);
    expect(slept).toBe('a9');
  }, 120000);

  it('大型の基準: 技 17（攻撃 14・咆哮・威嚇・退き）、向き直り 4 つ、攻撃の技の全部に後隙の反撃。長く跳び続ける連続跳び（13.5m）は制動を持つ', () => {
    const m = c.monsters.get('monster.grabog')!;
    const chosen = m.ai.choices.map((x) => x.actionId);
    expect(chosen).toHaveLength(16);
    for (const n of ATTACKS) {
      const a = c.actions.get(A(n))!;
      expect(a.hitWindows.length, n).toBeGreaterThan(0);
      expect(a.opening, n).toBeDefined();
      expect(a.opening!.to - a.opening!.from, n).toBeGreaterThanOrEqual(30);
    }
    expect([...c.actions.keys()].filter((id) => id.startsWith('monster.grabog.'))).toHaveLength(21);
    expect(m.turnSteps).toMatchObject({ left: A('turn_l'), right: A('turn_r'), backLeft: A('pivot_l'), backRight: A('pivot_r') });
    expect(c.actions.get(A('hop_rush'))!.brake).toEqual({ from: 52, to: 184 });
    expect(c.actions.get(A('spin'))!.spin).toEqual({ from: 58, to: 98, degrees: 360 });
    // 水の技を持ち、火と雷に弱く、水に強い
    expect([m.element, m.weak, m.resist]).toEqual(['water', ['fire', 'thunder'], ['water']]);
  });

  it('舌: 舌打ちは、伸び切った判定の区間に 9m より先まで届き、当たると麻痺がたまる。横薙ぎは、前から横まで振れる', () => {
    const tr = c.tracks.get('gb_track_tongue')!;
    expect(tr.to).toBeGreaterThan(9);
    expect(c.actions.get(A('tongue'))!.hitWindows[0]!.status).toEqual({ kind: 'para', power: 40 });
    const sw = c.tracks.get('gb_track_tongue_l')!;
    const [s, e] = [c.actions.get(A('tongue_l'))!.hitWindows[0]!.from, c.actions.get(A('tongue_l'))!.hitWindows[0]!.to];
    const yaw = (t: number): number => Math.atan2(sw.keys[t]!.dir[0]!, sw.keys[t]!.dir[2]!);
    // 左薙ぎ: 右前（−）から、体の左（+X。+）へ振る
    expect(yaw(s)).toBeLessThan(0);
    expect(yaw(e)).toBeGreaterThan(1);
  });

  it('跳ぶ技の間、体の形（部位の当たり）は地面から持ち上がり、着くと戻る', () => {
    const { s, m } = start('leap');
    const low = (): number => Math.min(...monsterShapes(m).filter((x) => m.def.parts[x.partIndex]!.id === 'body').map((x) => Math.min(x.a.y, (x.b ?? x.a).y)));
    const before = low();
    let top = before;
    for (let i = 0; i < 128; i++) { s.step(frame()); top = Math.max(top, low()); }
    expect(top - before).toBeGreaterThan(3);
  });

  it('部位: 頭・鳴き袋・背の角は壊せる。後脚で転倒。転倒・怯み・気絶・眠りの表がある', () => {
    const m = c.monsters.get('monster.grabog')!;
    expect(m.parts.filter((p) => p.breakDurability).map((p) => p.id)).toEqual(['head', 'throat', 'back']);
    expect(m.parts.find((p) => p.flinch?.topple)!.id).toBe('hind');
    const f = m.follow!;
    expect(Object.keys(f.states ?? {}).sort()).toEqual(['flinch', 'stun', 'topple']);
    expect(f.sleep).not.toBeNull();
  });
});

describe('グラボッグの素材とモデル', () => {
  it('3 級とも、討伐して剥ぎ取れる（3 回）。報酬金と、級ごとの素材。素材 18 は、絵が決まり、説明に「グラボッグ」が出て、売れる', () => {
    for (const r of [1, 2, 3]) {
      const s = new Simulation(c, baseOptions({ questId: q(r) })), m = s.monsters[0]!;
      applyDamageToMonster(m, m.def.parts.findIndex((p) => p.id === 'body'), m.hp + 1, 'cut', s);
      s.step(frame());
      expect(s.hunt?.reason).toBe('slay');
      for (let i = 0; i < 3; i++) s.carve('body');
      const got = s.hunt!.loot.filter((x) => x.source === 'carve');
      expect(got).toHaveLength(3);
      for (const g of got) expect(g.itemId, g.itemId).toMatch(new RegExp(`^mat\\.grabog\\.[a-z_]+\\.r${r}$`));
      s.step(frame({ pressed: Btn.Retire }));
      expect(s.hunt?.rewards?.money).toBe([1300, 2600, 4100][r - 1]);
    }
    const mats = [...c.materials.keys()].filter((id) => id.startsWith('mat.grabog.'));
    expect(mats).toHaveLength(18);
    for (const id of mats) {
      const info = itemInfo(c, id);
      expect(info.picto, id).not.toBe('unknown');
      expect(info.sources.join(' '), id).toContain('グラボッグ');
      expect(c.shop.sell.some((x) => x.itemId === id), id).toBe(true);
    }
    expect(['hide', 'horn', 'tongue', 'sac', 'web', 'gland'].map((k) => itemInfo(c, `mat.grabog.${k}.r1`).picto)).toEqual(['hide', 'claw', 'hide', 'sac', 'hide', 'sac']);
  });

  it('系列の装備: 武器 33（麻痺）・防具 15（水に強く、火と雷に弱い）・レシピ 48', () => {
    const w = [...c.weapons.values()].filter((x) => x.series === 'series.grabog');
    const a = [...c.armor.values()].filter((x) => x.series === 'series.grabog');
    expect([w.length, a.length]).toEqual([33, 15]);
    for (const x of w) expect(x.status?.kind, x.id).toBe('para');
    for (const x of a) expect(x.resist, x.id).toEqual({ water: 3, fire: -2, thunder: -1 });
  });

  it('モデル（npm run grabog:build の出力）: 33 関節・34 の動き・200,888 三角形。技の動きは、どれもモデルにあって、長さが同じ。鳴き袋と舌の大きさが動く', () => {
    const g = glb();
    expect(g.skins[0]!.joints).toHaveLength(33);
    expect(g.animations).toHaveLength(34);
    expect(g.meshes[0]!.primitives.reduce((n, p) => n + g.accessors[p.indices]!.count / 3, 0)).toBe(200888);
    expect(g.materials.map((m) => m.name)).toEqual(['skin', 'tongue']);
    const size = g.extras.size;
    expect(size[0]).toBeCloseTo(5.21, 1);
    expect(size[2]).toBeCloseTo(5.5, 1);
    const dur = new Map(g.animations.map((a) => [a.name, a.extras.durationTicks]));
    for (const a of c.actions.values()) if (a.actionId.startsWith('monster.grabog.')) expect(dur.get(a.clip), a.clip).toBe(a.durationTicks);
    expect(g.animations.find((a) => a.name === 'gb_croak_blast')!.channels.some((ch) => ch.target.path === 'scale')).toBe(true);
    for (const f of ['build_grabog.py', 'bake_grabog.py', 'gen_equipment.py', 'field_setup.py', 'ensure.mjs', 'ensure_assets.py', 'README.md']) expect(existsSync(new URL('../tools/grabog/' + f, import.meta.url)), f).toBe(true);
    expect(existsSync(new URL('../art-source/monster/grabog/hi3d/grabog_hi3d.glb', import.meta.url))).toBe(true);
  });
});

describe('狩りの通し: 初級のグラボッグ（体力 2500）', () => {
  // tests/huntBot.ts の狩人（防具は輝殻、武器は最初の物）。1 つの狩場（沈根沢地の調査地）
  it('響笛・銃槍・軽弩・重弩で、制限時間（25 分）の内に討伐する。力尽きるのは 1 度まで', () => {
    let hurt = 0;
    for (const f of ['hunting_horn', 'gunlance', 'light_bowgun', 'heavy_bowgun']) {
      const l = hunt(c, f, { questId: q(1) });
      expect([l.phase, l.reason], f).toEqual(['success', 'slay']);
      expect(l.monsterMaxHp, f).toBe(2500);
      expect(l.faints, f).toBeLessThanOrEqual(1);
      expect(l.ticks, f).toBeLessThan(90000);
      hurt += l.hurt;
    }
    expect(hurt).toBeGreaterThan(20);
  }, 300000);
});
