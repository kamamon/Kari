// 雷腕獣ボルガム（v0.86.0。D-187。docs/spec.md の 35 章）。体と動きは ChatGPT のモデル V2（tools/borgam）、技・当たり・帯電・素材・依頼は Claude。
// 利用者の指示（2026-11-29）「ガルドロスとボルガム実装して」。
import { existsSync, readFileSync } from 'node:fs';
import { beforeAll, describe, expect, it } from 'vitest';
import type { Content } from '../src/data/schemas';
import { applyDamageToMonster, borgamCan, stepMonster, type MonsterState } from '../src/game/monster';
import { Simulation } from '../src/game/sim';
import { newSave, questUnlocked } from '../src/save/profile';
import { gearRarity, itemInfo } from '../src/data/itemInfo';
import { questMaterials } from '../src/data/validators';
import { typedElementZone } from '../src/game/gear';
import { craft, craftRankOpen, type SaveDoc } from '../src/save/profile';
import { baseOptions, Btn, frame, loadContent } from './helpers';
import { hunt } from './huntBot';

let c: Content;
beforeAll(async () => { c = await loadContent(); });
const q = (r: number): string => `quest.borgam.r${r}`;
const A = (n: string): string => `monster.borgam.${n}`;
const now = (m: MonsterState): string | undefined => m.action?.def.actionId;
const glb = (): { skins: { joints: number[] }[]; animations: { name: string; extras: { durationTicks: number } }[]; meshes: { primitives: { indices: number }[] }[]; accessors: { count: number }[]; materials: { name: string }[]; extras: { monsterId: string; quality: string } } => {
  const raw = readFileSync(new URL('../public/assets/models/monsters/borgam_game.glb', import.meta.url));
  return JSON.parse(raw.toString('utf8', 20, 20 + raw.readUInt32LE(12)));
};

describe('雷腕獣ボルガム', () => {
  it('初級〜上級の 3 件: 初級は ★3 へ上がる緊急（★2 の狩りの全部の後。v0.118.0）、上の級は、ガルドロスの段の道と自分の 1 つ下で開く。霧灯樹海のエリア 3 に居て、巣はエリア 10', () => {
    const doc = newSave(c, { now: '2026-11-29T00:00:00Z', appVersion: 'test', contentVersion: 'test' });
    expect(c.quests.get(q(1))!.requires).toEqual(['quest.basin.003', 'quest.spinegale_juv.r1', 'quest.spinegale.r1', 'quest.frostald.r1', 'quest.venolka.r1']); // v0.118.0: ★3 へ上がる緊急（★2 の狩りの全部の後）
    for (const r of [1, 2, 3]) {
      const d = c.quests.get(q(r))!;
      expect([d.fieldId, d.targetMonsterId, d.rankId]).toEqual(['field.mistforest', 'monster.borgam', `rank.${r}`]);
      expect(questUnlocked(doc, d)).toBe(false);
      for (const x of d.requires ?? []) doc.progress.questClears[x] = 1;
      expect(questUnlocked(doc, d)).toBe(true);
      const sim = new Simulation(c, baseOptions({ questId: q(r), field: true }));
      const m = sim.monsters[0]!;
      expect(m.hp).toBe([2100, 4400, 7400][r - 1]);
      expect(m.def.moveSpeed).toBe([2.9, 3.1, 3.3][r - 1]);
      expect(m.borgam).toEqual({ charge: [100, 120, 140][r - 1], capacity: [100, 120, 140][r - 1], rank: r });
      expect(sim.monsterArea(m)?.id).toBe('a3');
    }
    expect(c.fields.get('field.mistforest')!.routes['monster.borgam']).toEqual({ start: 'a3', roam: ['a3', 'a2', 'a6', 'a4', 'a7'], nest: 'a10' });
  });

  it('大型の基準: 技 20（攻撃 16・咆哮・威嚇・退き・帯電）、向き直り 4 つ、突進（12.5m）に制動、攻撃の技の全部に後隙の反撃', () => {
    const d = c.monsters.get('monster.borgam')!;
    const acts = [...c.actions.values()].filter((a) => a.actionId.startsWith('monster.borgam.'));
    expect(acts).toHaveLength(24);
    const turns = [d.turnSteps!.left, d.turnSteps!.right, d.turnSteps!.backLeft, d.turnSteps!.backRight];
    expect(turns).toEqual([A('turn_l'), A('turn_r'), A('pivot_l'), A('pivot_r')]);
    const moves = acts.filter((a) => !turns.includes(a.actionId));
    expect(moves.length).toBeGreaterThanOrEqual(17);
    const attacks = moves.filter((a) => a.hitWindows.length > 0);
    expect(attacks).toHaveLength(16);
    for (const a of attacks) {
      expect(a.opening, a.actionId).toBeTruthy();
      expect(a.opening!.partId, a.actionId).toBe('head');
      expect(a.opening!.to - a.opening!.from, a.actionId).toBeGreaterThanOrEqual(30);
      expect(a.opening!.from, a.actionId).toBeGreaterThan(a.hitWindows.at(-1)!.to);
    }
    expect(moves.filter((a) => a.hitWindows.length === 0).map((a) => a.actionId).sort()).toEqual([A('recharge'), A('retreat'), A('roar'), A('threat')]);
    // AI の表: 18（咆哮と帯電は、表の外。向き直りも入れない）
    expect(d.ai.choices.map((x) => x.actionId).sort()).toEqual(moves.filter((a) => ![A('roar'), A('recharge')].includes(a.actionId)).map((a) => a.actionId).sort());
    // 長く走るのは突進だけ（11m 以上）。制動は、走る区間の中
    const far = moves.filter((a) => a.rootMotion.curveId && Math.abs(c.curves.get(a.rootMotion.curveId)!.keys.at(-1)![1]) >= 11);
    expect(far.map((a) => a.actionId)).toEqual([A('charge')]);
    expect(far[0]!.brake).toEqual({ from: far[0]!.hitWindows[0]!.from, to: far[0]!.hitWindows[0]!.to });
    // 雷の技（地面の判定）は 4 つ。見た目は雷、予告は 34 tick 以上
    const bolts = moves.filter((a) => (a.hazards?.length ?? 0) > 0);
    expect(bolts.map((a) => a.actionId).sort()).toEqual([A('shock_l'), A('shock_r'), A('thunder_burst'), A('thunder_slam')]);
    for (const a of bolts) for (const h of a.hazards!) expect([h.look, h.warnTicks >= 34], a.actionId).toEqual(['spark', true]);
    // 属性の印は、登録簿と同じ
    expect([d.element, d.weak, d.resist]).toEqual(['thunder', ['ice', 'water'], ['thunder']]);
  });

  it('部位: 頭・左右の腕・背は壊せる。腕は硬く、結晶を壊すとやわらかくなる。後脚で転倒。転倒・怯み・気絶・眠りの表がある', () => {
    const d = c.monsters.get('monster.borgam')!;
    expect(d.parts.map((p) => [p.id, p.breakDurability !== null])).toEqual([['head', true], ['arm_l', true], ['arm_r', true], ['back', true], ['hind', false], ['tail', false], ['body', false]]);
    const arm = d.parts.find((p) => p.id === 'arm_l')!, head = d.parts.find((p) => p.id === 'head')!;
    expect(head.head).toBe(true);
    expect(arm.hitzone.cut).toBeLessThan(head.hitzone.cut);
    expect(arm.brokenHitzone!.cut - arm.hitzone.cut).toBeCloseTo(0.2, 6);
    expect(d.parts.filter((p) => p.flinch?.topple).map((p) => p.id)).toEqual(['hind']);
    const st = d.follow!.states;
    expect([st.topple?.ticks, st.flinch?.ticks, st.stun?.ticks]).toEqual([196, 56, 144]);
    expect(d.parts.find((p) => p.id === 'hind')!.flinch!.ticks).toBe(196);
    expect(d.follow!.sleep).toBeTruthy();
    // 素材の表は、壊せる部位の全部にある（3 級とも）
    for (const id of ['loot.borgam', 'loot.borgam.r2', 'loot.borgam.r3']) expect(Object.keys(c.loot.get(id)!.breaks ?? {}).sort(), id).toEqual(['arm_l', 'arm_r', 'back', 'head']);
  });

  it('帯電: 雷の技で減り、少なくなると溜め直す。背の結晶を壊すと上限が下がり、腕の結晶を壊すと、その腕の地走りが出ない。級で技が増える', () => {
    const s = new Simulation(c, baseOptions({ questId: q(1) })), m = s.monsters[0]!;
    // 初級: 雷の叩きつけ（中級から）と、二連の叩きつけ（上級から）は出さない
    expect([borgamCan(m, A('thunder_slam')), borgamCan(m, A('double_slam')), borgamCan(m, A('thunder_burst')), borgamCan(m, A('shock_l'))]).toEqual([false, false, true, true]);
    const s2 = new Simulation(c, baseOptions({ questId: q(2) })), s3 = new Simulation(c, baseOptions({ questId: q(3) }));
    expect([borgamCan(s2.monsters[0]!, A('thunder_slam')), borgamCan(s2.monsters[0]!, A('double_slam'))]).toEqual([true, false]);
    expect([borgamCan(s3.monsters[0]!, A('thunder_slam')), borgamCan(s3.monsters[0]!, A('double_slam'))]).toEqual([true, true]);
    // 足りなければ選べない
    m.borgam!.charge = 30;
    expect([borgamCan(m, A('thunder_burst')), borgamCan(m, A('shock_r')), borgamCan(m, A('slam'))]).toEqual([false, true, true]);
    // 少なくなると、技の合間に帯電し直して、満ちる
    m.aware = true; m.aiEnabled = true; m.action = null; m.cooldown = 0;
    s.player.pos = { ...m.pos, z: m.pos.z + 6 };
    m.borgam!.charge = 12;
    stepMonster(m, s.player, s);
    expect(now(m)).toBe(A('recharge'));
    for (let i = 1; i < 215; i++) stepMonster(m, s.player, s);
    expect(m.borgam!.charge).toBe(100);
    // 壊す
    for (const id of ['back', 'arm_l']) {
      const i = m.def.parts.findIndex((p) => p.id === id);
      applyDamageToMonster(m, i, m.def.parts[i]!.breakDurability! + 1, 'blunt', s);
      expect(m.parts[i]!.broken, id).toBe(true);
    }
    stepMonster(m, s.player, s);
    expect([m.borgam!.capacity, m.borgam!.charge]).toEqual([55, 55]);
    expect([borgamCan(m, A('shock_l')), borgamCan(m, A('shock_r'))]).toEqual([false, true]);
  });

  it('雷の技を出すと、帯電が技の分だけ減る。背の結晶を壊した後は、雷の数と広さと威力が減る', () => {
    const cast = (broken: boolean): { left: number; n: number; r: number; dmg: number } => {
      const s = new Simulation(c, baseOptions({ questId: q(1), monsterAttacks: true })), m = s.monsters[0]!;
      if (broken) { const i = m.def.parts.findIndex((p) => p.id === 'back'); m.parts[i]!.broken = true; }
      m.aware = true; m.aiEnabled = true; m.cooldown = 0; m.action = null;
      s.player.pos = { ...m.pos, z: m.pos.z + 7 }; s.player.prevPos = { ...s.player.pos };
      // 放電だけを選ばせる
      const def = { ...m.def, ai: { ...m.def.ai, choices: m.def.ai.choices.filter((x) => x.actionId === A('thunder_burst')).map((x) => ({ ...x, maxAngleDeg: 180, minDist: 0, maxDist: 50 })) } };
      (m as { def: typeof def }).def = def;
      for (let i = 0; i < 400 && s.hazards.length === 0; i++) stepMonster(m, s.player, s);
      expect(now(m)).toBe(A('thunder_burst'));
      return { left: m.borgam!.charge, n: s.hazards.length, r: s.hazards[0]!.radius, dmg: s.hazards[0]!.baseDamage };
    };
    const full = cast(false), weak = cast(true);
    // 放電は 45 使う: 満ちた 100 から 55 へ。背を壊した後は、上限 55 から 10 へ
    expect(full).toEqual({ left: 55, n: 5, r: 1.35, dmg: 20 });
    expect(weak.left).toBe(10);
    expect([weak.n, weak.dmg]).toEqual([4, 14]);
    expect(weak.r).toBeCloseTo(1.35 * 0.85, 6);
  });

  it('3 級とも、討伐して剥ぎ取れる（3 回）。報酬金と、級ごとの素材。素材 21 は、絵と持ち主の色が付き、説明に「雷腕獣ボルガム」が出る', () => {
    for (const r of [1, 2, 3]) {
      const s = new Simulation(c, baseOptions({ questId: q(r) })), m = s.monsters[0]!;
      applyDamageToMonster(m, m.def.parts.findIndex((p) => p.id === 'body'), m.hp + 1, 'cut', s);
      s.step(frame());
      expect(s.hunt?.reason).toBe('slay');
      for (let i = 0; i < 3; i++) s.carve('body');
      const got = s.hunt!.loot.filter((x) => x.source === 'carve');
      expect(got).toHaveLength(3);
      for (const g of got) expect(g.itemId, g.itemId).toMatch(new RegExp(`^mat\\.borgam\\.[a-z_]+\\.r${r}$`));
      s.step(frame({ pressed: Btn.Retire }));
      expect(s.hunt?.rewards?.money).toBe([1050, 2100, 4000][r - 1]);
    }
    const mats = [...c.materials.keys()].filter((id) => id.startsWith('mat.borgam.'));
    expect(mats).toHaveLength(21);
    for (const id of mats) {
      const info = itemInfo(c, id);
      expect(info.picto, id).not.toBe('unknown');
      expect(info.sources.join(' '), id).toContain('ボルガム');
    }
    expect(['fur', 'tusk', 'arm_plate', 'crystal', 'mane', 'claw'].map((k) => itemInfo(c, `mat.borgam.${k}.r1`).picto)).toEqual(['hide', 'claw', 'shell', 'gem', 'hide', 'claw']);
  });

  it('モデル（npm run borgam:build の出力）: 92 関節・49 の動き・372,178 三角形。技の動きは、どれもモデルにあって、長さが同じ', () => {
    const g = glb();
    expect([g.extras.monsterId, g.extras.quality]).toEqual(['monster.borgam', 'game']);
    expect(g.skins[0]!.joints).toHaveLength(92);
    expect(g.animations).toHaveLength(49);
    expect(g.meshes[0]!.primitives.reduce((n, p) => n + g.accessors[p.indices]!.count / 3, 0)).toBe(372178);
    expect(g.materials.map((m) => m.name)).toEqual(['fur_dark', 'fur_mane', 'rock', 'crystal', 'skin', 'arm_skin', 'claw', 'ivory', 'mouth', 'eye', 'card_dark', 'card_mane']);
    const clips = new Map(g.animations.map((a) => [a.name, a.extras.durationTicks]));
    for (const a of c.actions.values()) if (a.actionId.startsWith('monster.borgam.')) expect(clips.get(a.clip), a.actionId).toBe(a.durationTicks);
    // 描画の体が使う動き（src/render/borgamRig.ts）
    for (const n of ['idle', 'walk', 'trot', 'sprint', 'limp', 'death', 'capture', 'topple', 'flinch_body', 'trap', 'paralysis', 'stun', 'sleep']) expect(clips.has('bg_' + n), n).toBe(true);
    // 道具と絵の元は、リポジトリにある（モデルそのものは入れない）
    for (const f of ['build_borgam.py', 'bake_combat.py', 'blender_crystal.json', 'reference_tiles.jpg', 'material_source/provenance.json']) expect(existsSync(new URL('../tools/borgam/' + f, import.meta.url)), f).toBe(true);
  });
});

describe('雷腕獣の系列の装備（v0.87.0。tools/borgam/gen_equipment.py の出力）', () => {
  const FAMILIES = ['heavy_blade', 'guard_blade', 'twin_blades', 'long_blade', 'war_maul', 'long_lance', 'ring_bow', 'hunting_horn', 'gunlance', 'light_bowgun', 'heavy_bowgun'];
  const SLOTS = ['head', 'chest', 'arms', 'waist', 'legs'];
  it('武器 33（11 系統 × 3 級。雷属性 18・26・38）、防具 15（雷に強く、氷と水に弱い。個別属性耐性と属性調律の雷）、レシピ 48。希少度は 3・5・7', () => {
    const weapons = [...c.weapons.values()].filter((w) => w.series === 'series.borgam');
    const armor = [...c.armor.values()].filter((a) => a.series === 'series.borgam');
    const recipes = [...c.recipes.values()].filter((r) => r.id.includes('.borgam.'));
    expect([weapons.length, armor.length, recipes.length]).toEqual([33, 15, 48]);
    expect(new Set(weapons.map((w) => w.name)).size).toBe(33);
    expect(new Set(armor.map((a) => a.name)).size).toBe(15);
    for (const r of [1, 2, 3]) {
      for (const fam of FAMILIES) {
        const w = c.weapons.get(`weapon.${fam}.borgam.r${r}`)!;
        expect([w.family, w.rankId, w.element], w.id).toEqual([fam, `rank.${r}`, { type: 'thunder', value: [18, 26, 38][r - 1] }]);
        expect(gearRarity(c, w.id), w.id).toBe([3, 5, 7][r - 1]);
        // 攻撃は、同じ級・同じ系統のスパインゲイルの系列より 1 高い（会心は無いか、わずか）
        expect(w.attack - c.weapons.get(`weapon.${fam}.spinegale.r${r}`)!.attack, w.id).toBe(1);
      }
      for (const slot of SLOTS) {
        const a = c.armor.get(`armor.${slot}.borgam.r${r}`)!;
        expect([a.slot, a.resist, a.skill?.element], a.id).toEqual([slot, { thunder: 3, ice: -2, water: -1 }, 'thunder']);
        expect(a.skill?.id, a.id).toBe(slot === 'arms' || slot === 'legs' ? 'element_tuning' : 'element_resistance');
        expect(a.defense, a.id).toBeGreaterThan(c.armor.get(`armor.${slot}.frostald.r${r}`)!.defense);
      }
    }
    // 上の級ほど強い
    for (const fam of FAMILIES) expect([1, 2, 3].map((r) => c.weapons.get(`weapon.${fam}.borgam.r${r}`)!.attack), fam).toEqual([1, 2, 3].map((r) => c.weapons.get(`weapon.${fam}.borgam.r${r}`)!.attack).sort((a, b) => a - b));
  });

  it('初級は作る・上の級は 1 つ下からの強化。素材は、その級のボルガムの依頼で、どれも手に入る。素材 21 のどれにも、使い道がある', () => {
    const used = new Set<string>();
    for (const r of [...c.recipes.values()].filter((x) => x.id.includes('.borgam.'))) {
      const rank = Number(r.id.at(-1));
      expect(r.kind, r.id).toBe(rank === 1 ? (('resultWeaponId' in r) ? 'craft' : 'armor_craft') : (('resultWeaponId' in r) ? 'upgrade' : 'armor_upgrade'));
      const have = questMaterials(c, c.quests.get(q(rank))!);
      for (const it of r.cost.items) { expect(have.has(it.itemId), `${r.id}: ${it.itemId}`).toBe(true); used.add(it.itemId); }
    }
    expect([...c.materials.keys()].filter((id) => id.startsWith('mat.borgam.') && !used.has(id))).toEqual([]);
    expect(itemInfo(c, 'mat.borgam.crystal.r1').uses.join(' ')).toContain('雷腕断剣');
    // 作る: 級が開いていて（初級は最初から）、素材と通貨がそろえば、持ち物へ足される
    const r = c.recipes.get('recipe.craft.weapon.borgam.heavy_blade.r1')!;
    const base = newSave(c, { now: '2026-11-29T00:00:00Z', appVersion: 'test', contentVersion: 'test' });
    const doc: SaveDoc = { ...base, money: r.cost.money, items: Object.fromEntries(r.cost.items.map((x) => [x.itemId, x.count])) };
    expect(craftRankOpen(doc, c, r)).toBe(true);
    const next = craft(doc, r);
    expect(next.weapons).toContain('weapon.heavy_blade.borgam.r1');
    expect(next.money).toBe(0);
  });

  it('雷は、フロストアルドとヴェノルカの弱点（部位の属性の係数が上がる）で、ボルガム自身には効きにくい', () => {
    const zone = (id: string, part: string): number => { const d = c.monsters.get(id)!; return typedElementZone(c, d, d.parts.find((p) => p.id === part)!, 'thunder'); };
    const plain = (id: string, part: string): number => c.monsters.get(id)!.parts.find((p) => p.id === part)!.elementZone ?? 0;
    expect(zone('monster.frostald', 'head')).toBeGreaterThan(plain('monster.frostald', 'head'));
    expect(zone('monster.venolka', 'head')).toBeGreaterThan(plain('monster.venolka', 'head'));
    expect(zone('monster.borgam', 'head')).toBeLessThan(plain('monster.borgam', 'head'));
  });
});

describe('狩りの通し: 初級のボルガム（体力 2100）', () => {
  // tests/huntBot.ts の狩人（防具は輝殻、武器は最初の物）。体の前が長いので、近接は、いちばん近い低い部位（腕・後脚）を狙う
  it('銃槍・軽弩・重弩で、制限時間（15 分）の内に討伐する。力尽きるのは 1 度まで。被弾して、回復液を飲んでいる', () => {
    for (const f of ['gunlance', 'light_bowgun', 'heavy_bowgun']) {
      const l = hunt(c, f, { questId: q(1) });
      expect([l.phase, l.reason], f).toEqual(['success', 'slay']);
      expect(l.monsterMaxHp, f).toBe(2100);
      expect(l.faints, f).toBeLessThanOrEqual(1);
      expect(l.ticks, f).toBeLessThan(54000);
      expect(l.hurt, f).toBeGreaterThan(5);
      expect(l.healed, f).toBeGreaterThan(0);
    }
  }, 120000);
});
