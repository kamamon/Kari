// ★4（初級）に出る 4 種: 轟嚢熊ドゥルガンド（No.17）・噴鼻獣ナズロク（No.18）・毒尾蜥スコルヴァ（No.19）・熾甲獣バルカドン（No.20）
// （v0.119.0。docs/spec.md の 53 章。D-228。初級の星の進め方 = 52 章・D-227 の ★4。中級・上級の依頼はデータだけ残す）。利用者の Hi3D のモデルに、Claude が骨・動き・技・素材・依頼を付けた種。
// 体と動きは tools/beast4/build_beast.py、戦闘データは bake_beast.py（npm run <種>:bake）、装備は gen_equipment.py、狩場は field_setup.py。
import { existsSync, readFileSync } from 'node:fs';
import { beforeAll, describe, expect, it } from 'vitest';
import type { Content } from '../src/data/schemas';
import { applyDamageToMonster } from '../src/game/monster';
import { Simulation } from '../src/game/sim';
import { newSave, questUnlocked } from '../src/save/profile';
import { itemInfo } from '../src/data/itemInfo';
import { baseOptions, Btn, frame, loadContent } from './helpers';

let c: Content;
beforeAll(async () => { c = await loadContent(); });
const URGENT = ['quest.veilarn.r1', 'quest.ignavorg.r1'];
const SPECIES = [
  { key: 'durgand', pre: 'dg', no: 17, field: 'ruststar', element: 'wind', weak: ['fire', 'thunder'], resist: ['wind'], hp: [4000, 6000, 9800], speed: [2.8, 3.0, 3.2], start: 'a4', nest: 'a8', tris: 199852, joints: 35, clips: 28, money: [2000, 3000, 4800],
    attacks: ['bite', 'claw_l', 'claw_r', 'claw_combo', 'charge', 'rear_slam', 'press', 'sac_blast'], breaks: ['head', 'sac', 'arm_l', 'arm_r'] },
  { key: 'nazrok', pre: 'nz', no: 18, field: 'raincliff', element: 'water', weak: ['thunder', 'ice'], resist: ['water', 'fire'], hp: [3800, 5800, 9500], speed: [2.6, 2.8, 3.0], start: 'a4', nest: 'a8', tris: 199858, joints: 36, clips: 28, money: [1900, 2900, 4700],
    attacks: ['bite', 'claw_l', 'claw_r', 'tail_swing', 'charge', 'snort_jet', 'snort_triple', 'rear_slam'], breaks: ['head', 'tail'] },
  { key: 'skorva', pre: 'sk', no: 19, field: 'dryriver', element: 'none', weak: ['ice', 'thunder'], resist: [], hp: [3600, 5400, 9000], speed: [3.2, 3.4, 3.6], start: 'a4', nest: 'a9', tris: 199834, joints: 38, clips: 29, money: [1900, 2900, 4700],
    attacks: ['bite', 'claw_l', 'claw_r', 'sting', 'sting_combo', 'tail_swing', 'poison_spit', 'leap', 'venom_slam'], breaks: ['head'] },
  { key: 'balkadon', pre: 'bk', no: 20, field: 'buriedheat', element: 'fire', weak: ['water', 'ice'], resist: ['fire'], hp: [4000, 6000, 9800], speed: [2.4, 2.6, 2.8], start: 'a7', nest: 'a10', tris: 199890, joints: 35, clips: 28, money: [2100, 3100, 5000],
    attacks: ['bite', 'claw_l', 'claw_r', 'shoulder_ram', 'rear_slam', 'fire_breath', 'tail_swing', 'press'], breaks: ['head', 'shoulder_l', 'shoulder_r', 'tail'] },
  // v0.123.0: ★5 へ上がる緊急の菌甲獣ムルガント（D-232。依頼の並びは下の「★5 へ上がる緊急」）
  { key: 'murgant', pre: 'mg', no: 21, field: 'coldcopper', element: 'none', weak: ['fire', 'thunder'], resist: ['water'], hp: [5000, 7200, 11000], speed: [2.8, 3.0, 3.2], start: 'a4', nest: 'a8', tris: 199476, joints: 33, clips: 29, money: [3200, 4000, 6000],
    attacks: ['headbutt', 'claw_l', 'claw_r', 'stomp_combo', 'charge', 'rear_slam', 'press', 'spore_burst', 'spore_breath'], breaks: ['head', 'shell', 'arm_l', 'arm_r'] },
] as const;
const STAR4 = SPECIES.filter((S) => S.key !== 'murgant');

describe('★4 の 4 種（登録簿と依頼の並び）', () => {
  it('登録簿の No.17〜21。初級の原種で、遊べる。狩場は種ごとに別で、ほかの種と重ならない', () => {
    for (const S of SPECIES) {
      const b = c.bestiary.species.find((s) => s.id === `monster.${S.key}`)!;
      expect([b.no, b.rank, b.variant, b.state, b.class], S.key).toEqual([S.no, 'rank.1', 'base', 'implemented', 'large']);
      expect(c.monsters.has(`monster.${S.key}`)).toBe(true);
      const routes = Object.keys(c.fields.get(`field.${S.field}`)!.routes);
      expect(routes, S.key).toEqual([`monster.${S.key}`]);
    }
  });

  it('初級の ★4 の依頼は ★4 の緊急 2 件の後（星の進め方）。中級 ★4・上級 ★6 の依頼はデータだけ残り、受付から隠れる', () => {
    for (const S of STAR4) {
      const one = c.quests.get(`quest.${S.key}.r1`)!;
      expect([one.board?.stars, one.board?.lane, one.rankId, one.hidden ?? false]).toEqual([4, 'free', 'rank.1', false]);
      expect([...new Set(one.requires)].sort()).toEqual([...URGENT].sort());
      const doc = newSave(c, { now: '2026-12-01T00:00:00Z', appVersion: 'test', contentVersion: 'test' });
      doc.progress.questClears['quest.veilarn.r1'] = 1;
      expect(questUnlocked(doc, one)).toBe(false);
      for (const id of URGENT) doc.progress.questClears[id] = 1;
      expect(questUnlocked(doc, one)).toBe(true);
      const four = c.quests.get(`quest.${S.key}.r2`)!;
      expect([four.board?.stars, four.rankId, four.hidden, four.requires]).toEqual([4, 'rank.2', true, ['quest.basin.003']]);
      const six = c.quests.get(`quest.${S.key}.r3`)!;
      expect([six.board?.stars, six.rankId, six.hidden, six.requires]).toEqual([6, 'rank.3', true, ['quest.basin.r2.001', `quest.${S.key}.r2`]]);
    }
  });
});

for (const S of SPECIES) {
  const q = (r: number): string => `quest.${S.key}.r${r}`;
  const A = (n: string): string => `monster.${S.key}.${n}`;
  describe(`${S.key}`, () => {
    it('依頼 3 件（初級・中級・上級）。体力・速さは級ごと。狩場の始めのエリアに居て、巡り方と巣を持つ', () => {
      for (const [i, r] of [1, 2, 3].entries()) {
        const d = c.quests.get(q(r))!;
        expect([d.fieldId, d.mapId, d.targetMonsterId, d.rankId]).toEqual([`field.${S.field}`, `map.${S.field}.survey`, `monster.${S.key}`, `rank.${r}`]);
        const sim = new Simulation(c, baseOptions({ questId: q(r), field: true }));
        const m = sim.monsters[0]!;
        expect(m.hp).toBe(S.hp[i]);
        expect(m.def.moveSpeed).toBe(S.speed[i]);
        expect(sim.monsterArea(m)?.id).toBe(S.start);
      }
      const route = c.fields.get(`field.${S.field}`)!.routes[`monster.${S.key}`]!;
      expect([route.start, route.nest]).toEqual([S.start, S.nest]);
    });

    it('攻撃のどれにも後隙の反撃（30 tick 以上）。咆哮・威嚇・退き・向き直り 4 を持つ。突進は制動、尾の回転は 360°。属性と弱点', () => {
      const m = c.monsters.get(`monster.${S.key}`)!;
      for (const n of S.attacks) {
        const a = c.actions.get(A(n))!;
        expect(a.hitWindows.length, n).toBeGreaterThan(0);
        expect(a.opening!.to - a.opening!.from, n).toBeGreaterThanOrEqual(30);
      }
      for (const n of ['roar', 'threat', 'retreat', 'turn_l', 'turn_r', 'pivot_l', 'pivot_r']) expect(c.actions.has(A(n)), n).toBe(true);
      expect([...c.actions.keys()].filter((id) => id.startsWith(`monster.${S.key}.`))).toHaveLength(S.attacks.length + 7);
      expect(m.ai.choices.map((x) => x.actionId).filter((id) => S.attacks.some((n) => id === A(n)))).toHaveLength(S.attacks.length);
      for (const n of S.attacks) {
        const a = c.actions.get(A(n))!;
        if (n === 'charge' || n === 'shoulder_ram') expect(a.brake, n).toBeTruthy();
        if (n === 'tail_swing') expect(a.spin?.degrees, n).toBe(360);
      }
      expect([m.element ?? 'none', m.weak, m.resist]).toEqual([S.element, [...S.weak], [...S.resist]]);
    });

    it('部位: 壊せる所、後脚で転倒。転倒・怯み・気絶の表がある', () => {
      const m = c.monsters.get(`monster.${S.key}`)!;
      expect(m.parts.filter((p) => p.breakDurability).map((p) => p.id)).toEqual([...S.breaks]);
      expect(m.parts.find((p) => p.flinch?.topple)!.id).toBe('hind');
      expect(Object.keys(m.follow!.states ?? {}).sort()).toEqual(['flinch', 'stun', 'topple']);
    });

    it('3 級とも討伐して 3 回剥ぎ取れる。報酬金。素材 18 は絵が決まり、説明に種の名前が出て、売れる。系列の装備 22・10（中級を作り、上級は強化。初級の装備はまだ）', () => {
      for (const [i, r] of [1, 2, 3].entries()) {
        const s = new Simulation(c, baseOptions({ questId: q(r) })), m = s.monsters[0]!;
        applyDamageToMonster(m, m.def.parts.findIndex((p) => p.id === 'body'), m.hp + 1, 'cut', s);
        s.step(frame());
        expect(s.hunt?.reason).toBe('slay');
        for (let k = 0; k < 3; k++) s.carve('body');
        expect(s.hunt!.loot.filter((x) => x.source === 'carve')).toHaveLength(3);
        s.step(frame({ pressed: Btn.Retire }));
        expect(s.hunt?.rewards?.money).toBe(S.money[i]);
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
      expect([w.length, a.length]).toEqual([22, 10]);
      expect(new Set(w.map((x) => x.rankId))).toEqual(new Set(['rank.2', 'rank.3']));
      for (const x of w) expect(x.element.type, x.id).toBe(S.element);
      if (S.key === 'skorva') for (const x of w) expect(x.status?.kind, x.id).toBe('poison');
      if (S.key === 'murgant') for (const x of w) expect(x.status?.kind, x.id).toBe('para');
    });

    it(`モデル（npm run ${S.key}:build の出力）: 関節・動きの数・三角形。技の動きは、どれもモデルにあって長さが同じ`, () => {
      const raw = readFileSync(new URL(`../public/assets/models/monsters/${S.key}_game.glb`, import.meta.url));
      const g = JSON.parse(raw.toString('utf8', 20, 20 + raw.readUInt32LE(12))) as { skins: { joints: number[] }[]; animations: { name: string; extras: { durationTicks: number } }[]; meshes: { primitives: { indices: number }[] }[]; accessors: { count: number }[] };
      expect(g.skins[0]!.joints).toHaveLength(S.joints);
      expect(g.animations).toHaveLength(S.clips);
      const dur = new Map(g.animations.map((a) => [a.name, a.extras.durationTicks]));
      expect(g.meshes[0]!.primitives.reduce((n, p) => n + g.accessors[p.indices]!.count / 3, 0)).toBe(S.tris);
      for (const a of c.actions.values()) if (a.actionId.startsWith(`monster.${S.key}.`)) expect(dur.get(a.clip), a.clip).toBe(a.durationTicks);
      expect([...dur.keys()].every((n) => n.startsWith(`${S.pre}_`))).toBe(true);
      expect(existsSync(new URL(`../art-source/monster/${S.key}/hi3d/${S.key}_hi3d.glb`, import.meta.url))).toBe(true);
    });
  });
}

describe('★5 へ上がる緊急（菌甲獣ムルガント。v0.123.0。D-232）', () => {
  const STAR4_QUESTS = ['quest.rimegale.r1', 'quest.aragnel.r1', 'quest.narvarg.r1', ...STAR4.map((S) => `quest.${S.key}.r1`)];
  it('初級の ★5 の緊急（掲示の lane = urgent）。★4 の狩り 7 件と ★4 の緊急 2 件を全部終えると開き、終えると狩人の星が 5 になる。準備中の行は看板の撃退だけ', () => {
    const one = c.quests.get('quest.murgant.r1')!;
    expect([one.board?.stars, one.board?.lane, one.rankId, one.hidden ?? false]).toEqual([5, 'urgent', 'rank.1', false]);
    expect([...new Set(one.requires)].sort()).toEqual([...URGENT, ...STAR4_QUESTS].sort());
    const doc = newSave(c, { now: '2026-12-02T00:00:00Z', appVersion: 'test', contentVersion: 'test' });
    for (const id of [...URGENT, ...STAR4_QUESTS.slice(1)]) doc.progress.questClears[id] = 1;
    expect(questUnlocked(doc, one)).toBe(false);
    doc.progress.questClears[STAR4_QUESTS[0]!] = 1;
    expect(questUnlocked(doc, one)).toBe(true);
    expect(c.board.progression!.plans.map((p) => p.id)).toEqual(['plan.flagship.repel']);
    for (const r of [2, 3]) expect(c.quests.get(`quest.murgant.r${r}`)!.hidden).toBe(true);
  });

  it('甲を揺すって降らす胞子・胞子の息・叩きつけで落ちる胞子は、どれも麻痺。茸の甲は硬く、壊すと肉が通る', () => {
    const burst = c.actions.get('monster.murgant.spore_burst')!;
    expect(burst.hitWindows[0]!.status?.kind).toBe('para');
    expect(burst.hazards![0]).toMatchObject({ pattern: 'around', look: 'para', status: { kind: 'para' } });
    expect(c.actions.get('monster.murgant.spore_breath')!.hazards![0]).toMatchObject({ pattern: 'line', look: 'para', status: { kind: 'para' } });
    expect(c.actions.get('monster.murgant.rear_slam')!.hazards![0]).toMatchObject({ pattern: 'around', look: 'para' });
    const shell = c.monsters.get('monster.murgant')!.parts.find((p) => p.id === 'shell')!;
    expect(shell.hitzone.cut).toBeLessThan(0.35);
    expect(shell.brokenHitzone!.cut).toBeGreaterThan(shell.hitzone.cut);
    expect(c.bestiary.species.find((s) => s.id === 'monster.murgant')!.statuses).toEqual(['paralysis']);
  });
});

describe('種ごとの仕組み', () => {
  it('轟嚢熊: 轟嚢の咆哮は、当たると気絶をためる。まわりにも衝撃（地面の判定）が広がる', () => {
    const a = c.actions.get('monster.durgand.sac_blast')!;
    expect(a.hitWindows[0]!.status?.kind).toBe('stun');
    expect(a.hazards![0]).toMatchObject({ pattern: 'around', status: { kind: 'stun' } });
  });

  it('噴鼻獣: 鼻の水噴射は、口の前から一列に落ちる水（三連は 3 回）', () => {
    expect(c.actions.get('monster.nazrok.snort_jet')!.hazards![0]).toMatchObject({ pattern: 'line', look: 'water' });
    expect(c.actions.get('monster.nazrok.snort_triple')!.hazards).toHaveLength(3);
  });

  it('熾甲獣: 立ち上がっての叩きつけで、まわりに火が噴き出す。火の息は一列', () => {
    expect(c.actions.get('monster.balkadon.rear_slam')!.hazards![0]).toMatchObject({ pattern: 'around', look: 'fire' });
    expect(c.actions.get('monster.balkadon.fire_breath')!.hazards![0]).toMatchObject({ pattern: 'line', look: 'fire' });
  });

  it('毒尾蜥: 尾の針は毒。尾を切ると、針の技（刺し・三連の刺し・叩きつけ）は噛みつきに替わり、切った尾から剥ぎ取れる', () => {
    expect(c.actions.get('monster.skorva.sting')!.hitWindows[0]!.status?.kind).toBe('poison');
    expect(c.actions.get('monster.skorva.sting_combo')!.hitWindows).toHaveLength(3);
    const m = c.monsters.get('monster.skorva')!;
    const tail = m.parts.find((p) => p.id === 'tail')!;
    expect(tail.sever?.shapesAfter).toHaveLength(1);
    for (const n of ['sting', 'sting_combo', 'venom_slam']) {
      expect(m.ai.choices.find((x) => x.actionId === `monster.skorva.${n}`)!.ifSevered, n).toEqual({ partId: 'tail', actionId: 'monster.skorva.bite' });
    }
    expect(c.loot.get('loot.skorva')!.severed?.tail).toBeTruthy();
    expect(c.quests.get('quest.skorva.r2')!.supplies?.some((x) => x.itemId === 'item.antidote')).toBe(true);
  });
});
