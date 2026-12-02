// 響笛・銃槍・軽弩・重弩（v0.80.0。ChatGPT の #39 の案を取り込んだ。D-180。docs/spec.md の 33 章）。
// 状態（演奏・砲弾・弾）の決まりと、simulation を通した動き（当たる・減る・装填・狙う・入力だけで決まる）。
import { beforeAll, describe, expect, it } from 'vitest';
import type { Content } from '../src/data/schemas';
import { newRun } from '../src/game/action';
import type { SimEvent } from '../src/game/events';
import { BIG_SHELL_COOLDOWN_TICKS, BRACE_SHOT_SCALE, EXTRA_FAMILIES, HORN_ATTACK_SCALE, HORN_BUFF_TICKS, changeAmmo, extraEvent, extraText, makeExtraWeapon, resolveExtra, tickExtra, type ExtraWeaponState } from '../src/game/extraWeapons';
import { Simulation, roundDistanceScale } from '../src/game/sim';
import { canSolve } from '../src/render/hunterAnim';
import { useMotionSet } from '../src/render/motionSet';
import { WEAPON_MOTIONS, WEAPON_STANCES } from '../src/render/weaponClipSpecs';
import { Btn, baseOptions, frame, loadContent, placeInFrontOfHead, press, run } from './helpers';

let content: Content;
beforeAll(async () => {
  content = await loadContent();
});

type Hit = Extract<SimEvent, { type: 'hit' }>;
const hits = (evs: SimEvent[]): Hit[] => evs.filter((e): e is Hit => e.type === 'hit');
const started = (evs: SimEvent[]): string[] => evs.flatMap((e) => (e.type === 'action_start' ? [e.actionId.split('.').pop()!] : []));
const sounds = (evs: SimEvent[]): string[] => evs.flatMap((e) => (e.type === 'action_event' && e.kind === 'sound' ? [e.id] : []));

function action(s: ExtraWeaponState, name: string): ReturnType<typeof newRun> {
  const def = content.actions.get(`player.${s.family}.${name}`);
  if (!def) throw new Error(`行動が無い: ${name}`);
  return newRun(def, 1, 0);
}
/** 行動の決まる tick（当たりの区間の始め。無ければ後隙の始め）の状態の変化を起こす */
function commit(s: ExtraWeaponState, name: string): { r: ReturnType<typeof newRun>; t: number } {
  const r = action(s, name);
  const t = r.def.phases.find((p) => p.id === 'active')?.from ?? r.def.phases.find((p) => p.id === 'recovery')!.from;
  extraEvent(s, r, t);
  return { r, t };
}
const sim = (family: string, dist: number): Simulation => {
  const s = new Simulation(content, baseOptions({ weaponId: `weapon.${family}.001` }));
  placeInFrontOfHead(s, dist);
  return s;
};
/** 行動が終わるまで待つ（立ちに戻るまで） */
const settle = (s: Simulation, max = 400): SimEvent[] => {
  const out: SimEvent[] = [];
  for (let i = 0; i < max && (s.player.mode !== 'free' || i === 0); i++) out.push(...run(s, 1));
  return out;
};

describe('11 の武器の系統（データ）', () => {
  it('系統は 11、最初から持つ武器も 11。足した 4 系統には、里鍛ち〜輝殻の 5 段と、採集の系列・8 種の系列の武器がある', () => {
    expect([...content.families.keys()]).toEqual(['heavy_blade', 'guard_blade', 'war_maul', 'twin_blades', 'long_blade', 'long_lance', 'ring_bow', ...EXTRA_FAMILIES]);
    expect([...content.weapons.values()].filter((w) => w.starter)).toHaveLength(11);
    for (const family of EXTRA_FAMILIES) {
      const own = [...content.weapons.values()].filter((w) => w.family === family);
      expect(own.filter((w) => !w.series).map((w) => w.id), family).toEqual([1, 2, 3, 4, 5].map((n) => `weapon.${family}.00${n}`));
      expect(own.filter((w) => w.series?.startsWith('gathering.')), family).toHaveLength(8);
      expect(own.filter((w) => w.series?.startsWith('series.')), family).toHaveLength(51); // v0.124.0: ★6 の 2 種 × 3 級。v0.123.0: ★5 の緊急のムルガント × 2 級。v0.118.0: ★4 の 4 種 × 2 級。v0.110.0: 10 種の系列 × 3 級。v0.112.0: アラグネルの系列 × 2 級（中級・上級）。v0.113.0: ナルヴァーグも 2 級。v0.114.0: 海戦の渦鰭竜（中級の 1 段）
    }
  });

  it('名前は Kari のもの（響笛・銃槍・軽弩・重弩）。原作の武器種の名前を、系統・武器の名前に使わない', () => {
    expect(EXTRA_FAMILIES.map((f) => content.families.get(f)!.name)).toEqual(['響笛', '銃槍', '軽弩', '重弩']);
    const borrowed = /狩猟笛|ガンランス|ボウガン|ランス|ハンマー|大剣|片手剣/;
    for (const f of content.families.values()) expect(borrowed.test(f.name), f.id).toBe(false);
    for (const w of content.weapons.values()) if ((EXTRA_FAMILIES as readonly string[]).includes(w.family)) expect(borrowed.test(w.name), w.id).toBe(false);
  });

  it('保留の組 v056 でも、4 系統は同じ行動・軌道で読み込める（この 4 系統に、作り直す前の動きは無い）', async () => {
    const held = await loadContent({ motionSet: 'v056' });
    for (const family of EXTRA_FAMILIES) {
      expect(held.families.get(family), family).toEqual(content.families.get(family));
      for (const a of content.actions.values()) if (a.actionId.startsWith(`player.${family}.`)) expect(held.actions.get(a.actionId), a.actionId).toEqual(a);
    }
    // これまでの 7 系統は、保留の組のもの
    expect(held.families.get('guard_blade')).not.toEqual(content.families.get('guard_blade'));
  });

  it('保留の組 v056 の描画: 4 系統の構えと動きは、いまの組のものを使う（保留の組のファイルは変えない）。断岳剣は、これまでどおりキー姿勢の方式', async () => {
    const now = { stances: { ...WEAPON_STANCES }, motions: { ...WEAPON_MOTIONS } };
    await useMotionSet('v056');
    try {
      expect(WEAPON_STANCES.heavy_blade).toBeUndefined();
      expect(WEAPON_STANCES.guard_blade).not.toEqual(now.stances.guard_blade);
      for (const family of EXTRA_FAMILIES) expect(WEAPON_STANCES[family], family).toBe(now.stances[family]);
      for (const a of content.actions.values()) {
        if (!(EXTRA_FAMILIES as readonly string[]).includes(a.actionId.split('.')[1]!)) continue;
        expect(WEAPON_MOTIONS[a.clip], a.clip).toBe(now.motions[a.clip]);
      }
    } finally {
      await useMotionSet('2g');
    }
    expect(Object.keys(WEAPON_STANCES).sort()).toEqual(Object.keys(now.stances).sort());
    expect(WEAPON_STANCES.heavy_blade).toBe(now.stances.heavy_blade);
  });

  it('軽弩・重弩は、固有を押している間は手で狙う（系統の aim）。固有の技・防御は持たない', () => {
    for (const family of ['light_bowgun', 'heavy_bowgun']) {
      const f = content.families.get(family)!;
      expect(f.aim, family).toEqual({ pitchMinDeg: -35, pitchMaxDeg: 55 });
      expect([f.actions.special, f.guard], family).toEqual([undefined, null]);
      expect(content.actions.has(`player.${family}.aim`), family).toBe(false);
    }
  });
});

describe('状態の決まり（src/game/extraWeapons.ts）', () => {
  it('砲弾は、当たりの始めの tick に 1 つだけ減る。空なら砲撃は装填になり、装填で 3 発に戻る。大砲撃は冷却の間は出ない', () => {
    const s = makeExtraWeapon('gunlance')!;
    const { r, t } = commit(s, 'shell');
    expect(s.loaded).toBe(2);
    extraEvent(s, r, t);
    expect(s.loaded).toBe(2);
    s.loaded = 0;
    expect(resolveExtra(s, 'player.gunlance.shell')).toBe('player.gunlance.reload');
    commit(s, 'reload');
    expect(s.loaded).toBe(3);
    commit(s, 'wyvern_fire');
    expect(s.cooldown).toBe(BIG_SHELL_COOLDOWN_TICKS);
    expect(resolveExtra(s, 'player.gunlance.wyvern_fire')).toBe('player.gunlance.guard');
    expect(extraText(s)).toBe('砲弾 3/3 / 冷却 75秒');
  });

  it('速射は弾を 1 つだけ使う。弾の種類を選び直すと、装填するまで射てず、装填しても弾の合計は変わらない。通常弾でなければ速射は 1 発', () => {
    const s = makeExtraWeapon('light_bowgun')!;
    const n = s.loaded;
    const { r, t } = commit(s, 'rapid_fire');
    expect(s.loaded).toBe(n - 1);
    extraEvent(s, r, t);
    expect(s.loaded).toBe(n - 1);
    // v0.85.0（D-186）: 通常弾は、予備の数に限りが無い（2G の Lv1 通常弾と同じ）。貫通弾・散弾は、数が決まっている
    expect(extraText(s)).toBe('通常弾 5/6 / 予備 ∞');
    expect(s.reserve).toEqual([0, 30, 24]);
    changeAmmo(s, 1);
    expect(resolveExtra(s, 'player.light_bowgun.fire')).toBe('player.light_bowgun.reload');
    commit(s, 'reload');
    expect(s.loadedKind).toBe(1);
    // 込めてあった通常弾は、予備へ戻さない（数えていない）。貫通弾は、込めた分だけ予備が減る
    expect([s.loaded, s.reserve]).toEqual([3, [0, 27, 24]]);
    expect(resolveExtra(s, 'player.light_bowgun.rapid_fire')).toBe('player.light_bowgun.fire');
    expect(extraText(s)).toBe('貫通弾 3/3 / 予備 27');
    // 通常弾へ戻すと、込めてあった貫通弾は予備へ戻り、通常弾は何度でも込められる
    changeAmmo(s, -1);
    commit(s, 'reload');
    expect([s.loadedKind, s.loaded, s.reserve]).toEqual([0, 6, [0, 30, 24]]);
    for (let i = 0; i < 40; i++) {
      commit(s, 'fire');
      if (s.loaded === 0) commit(s, 'reload');
    }
    expect(s.loaded).toBeGreaterThan(0);
    expect(s.reserve).toEqual([0, 30, 24]);
  });

  it('演奏の構えで音を 1・2・3 と並べると攻撃、2・3・1 で持久。納刀で構えが解け、力尽きると効き目も消える', () => {
    const s = makeExtraWeapon('hunting_horn')!;
    commit(s, 'play_note1');
    expect(s.notes).toEqual([]); // 構えていなければ、音にならない
    commit(s, 'recital_enter');
    expect(s.recital).toBe(true);
    for (const name of ['play_note1', 'play_note2', 'play_note3']) commit(s, name);
    expect([s.buffKind, s.buff, s.notes]).toEqual(['attack', HORN_BUFF_TICKS, []]);
    for (const name of ['play_note2', 'play_note3', 'play_note1']) commit(s, name);
    expect(s.buffKind).toBe('stamina');
    expect(extraText(s)).toBe('演奏 ― / 持久 60秒');
    tickExtra(s, false, 'free');
    expect(s.recital).toBe(false);
    expect(s.buff).toBe(HORN_BUFF_TICKS - 1);
    tickExtra(s, false, 'dead');
    expect([s.buff, s.buffKind]).toEqual([0, 'none']);
  });

  it('重弩の据え構えは、次の 1 発だけを強める。4 系統のほかの武器は、状態を持たない', () => {
    const s = makeExtraWeapon('heavy_bowgun')!;
    commit(s, 'charge_stance');
    expect(s.brace).toBe(true);
    expect(commit(s, 'fire').r.extraScale).toBe(BRACE_SHOT_SCALE);
    expect(s.brace).toBe(false);
    expect(commit(s, 'fire').r.extraScale).toBe(1);
    expect(makeExtraWeapon('heavy_blade')).toBeNull();
    expect(new Simulation(content, baseOptions()).player.extraWeapon).toBeNull();
  });
});

describe('simulation を通した動き', () => {
  it('響笛: 主の左振りが当たり、主をもう 1 度で右振り（打ち下ろし）へつながる。旋律「攻撃」の間は、同じ技の威力が 1.12 倍', () => {
    const s = sim('hunting_horn', 0.9);
    const edge0 = s.player.edge;
    const first = [...run(s, 1, () => press(Btn.Main)), ...run(s, 44), ...run(s, 1, () => press(Btn.Main)), ...settle(s)];
    expect(started(first)).toEqual(['swing_left', 'swing_right']);
    const plain = hits(first).find((h) => h.actionId.endsWith('swing_left'))!;
    expect(plain.damage).toBeGreaterThan(0);
    // 演奏: 固有で構え、主・副・同時押しで音 1・2・3
    const play = [...run(s, 1, () => press(Btn.Special)), ...settle(s)];
    for (const btn of [Btn.Main, Btn.Sub, Btn.Combo]) play.push(...run(s, 1, () => press(btn)), ...settle(s));
    expect(started(play)).toEqual(['recital_enter', 'play_note1', 'play_note2', 'play_note3']);
    expect(sounds(play).filter((x) => x.startsWith('xw_note'))).toEqual(['xw_note_1', 'xw_note_2', 'xw_note_3']);
    expect(hits(play)).toEqual([]);
    expect(s.player.extraWeapon).toMatchObject({ recital: true, buffKind: 'attack', notes: [] });
    // 構えを解いて、もう 1 度振る
    const exit = [...run(s, 1, () => press(Btn.Special)), ...settle(s)];
    // ぶん回しは踏み込む（v0.85.0）ので、1 度目と同じ所・同じ打面の状態へ戻してから、もう 1 度振る（同じ部位に当てて比べる）
    placeInFrontOfHead(s, 0.9);
    s.player.edge = edge0;
    const again = [...exit, ...run(s, 1, () => press(Btn.Main)), ...settle(s)];
    expect(started(again)).toEqual(['recital_exit', 'swing_left']);
    const buffed = hits(again).find((h) => h.actionId.endsWith('swing_left'))!;
    expect(buffed.partId).toBe(plain.partId);
    expect(buffed.damage / plain.damage).toBeCloseTo(HORN_ATTACK_SCALE, 1);
  });

  it('銃槍: 砲撃は、肉質に関わらない決まった力（会心なし）で、刃の状態を減らさない。3 発で空になり、4 発目は装填になる', () => {
    const s = sim('gunlance', 1.6);
    const edge0 = s.player.edge;
    const evs: SimEvent[] = [];
    for (let i = 0; i < 4; i++) evs.push(...run(s, 1, () => press(Btn.Sub)), ...settle(s));
    expect(started(evs)).toEqual(['shell', 'shell', 'shell', 'reload']);
    const shells = hits(evs);
    expect(shells).toHaveLength(3);
    const w = content.weapons.get('weapon.gunlance.001')!;
    for (const h of shells) expect([h.damage, h.crit]).toEqual([Math.round(w.attack * 0.37), 0]);
    expect(s.player.edge).toBe(edge0);
    expect(s.player.extraWeapon!.loaded).toBe(3);
    // 突きは刃を使う（減る）
    const thrust = [...run(s, 1, () => press(Btn.Main)), ...settle(s)];
    expect(hits(thrust)).toHaveLength(1);
    expect(s.player.edge).toBeLessThan(edge0);
  });

  it('銃槍: 防御を構えたままの同時押しで大砲撃。撃つと冷却に入り、冷却の間は構え直すだけ。構えたままの副は装填', () => {
    const s = sim('gunlance', 1.8);
    s.player.extraWeapon!.loaded = 1;
    const guard = (n: number, pressed = 0): SimEvent[] => run(s, n, (i) => frame({ held: Btn.Special, pressed: i === 0 ? pressed : 0 }));
    const evs = [...guard(12), ...guard(1, Btn.Combo), ...guard(200)];
    expect(started(evs)).toEqual(['wyvern_fire']);
    expect(hits(evs).map((h) => h.damage)).toEqual([Math.round(content.weapons.get('weapon.gunlance.001')!.attack * 2.5)]);
    expect(s.player.extraWeapon!.cooldown).toBeGreaterThan(BIG_SHELL_COOLDOWN_TICKS - 200);
    const more = [...guard(1, Btn.Combo), ...guard(60), ...guard(1, Btn.Sub), ...guard(120)];
    expect(started(more)).toEqual(['guard', 'reload']);
    expect(hits(more)).toEqual([]);
    expect(s.player.extraWeapon!.loaded).toBe(3);
  });

  it('銃槍（v0.83.0。D-183）: 砲撃の反動で、向きを変えずに後ろへ 0.28m 滑る。大砲撃は 1.1m 滑る', () => {
    const s = sim('gunlance', 1.6);
    const gap = (): number => s.monsters[0]!.pos.z - s.player.pos.z;
    const g0 = gap(), x0 = s.player.pos.x;
    run(s, 1, () => press(Btn.Sub));
    // 撃つ tick（18）までは動かない
    run(s, 16);
    expect(gap()).toBeCloseTo(g0, 5);
    settle(s);
    expect(gap() - g0).toBeCloseTo(0.28, 2);
    expect(s.player.pos.x).toBeCloseTo(x0, 5);
    expect(s.player.yaw).toBe(0);
    const g1 = gap();
    const guard = (n: number, pressed = 0): SimEvent[] => run(s, n, (i) => frame({ held: Btn.Special, pressed: i === 0 ? pressed : 0 }));
    const evs = [...guard(12), ...guard(1, Btn.Combo), ...guard(200)];
    expect(started(evs)).toEqual(['wyvern_fire']);
    expect(gap() - g1).toBeCloseTo(1.1, 2);
    // 下がった分だけ離れても、大砲撃（届く所 1.85〜3.6m）は当たっている
    expect(hits(evs)).toHaveLength(1);
  });

  it('銃槍（v0.83.0）: 斬り上げ（同時押し）の後の副は、上方砲撃。砲弾を 1 つ使う決まった力の命中で、空なら装填になる。続けて副で、もう 1 度上へ撃てる', () => {
    const fam = content.families.get('gunlance')!;
    expect(fam.cancelNames?.xw_gl_shell_up).toBe('player.gunlance.shell_up');
    expect(fam.cancelButtons?.xw_gl_shell_up).toBe('sub');
    const up = content.actions.get('player.gunlance.uppercut')!, shellUp = content.actions.get('player.gunlance.shell_up')!;
    expect(up.cancelWindows.flatMap((w) => w.into)).toEqual(['xw_gl_thrust', 'xw_gl_shell_up', 'roll']);
    expect(shellUp.cancelWindows.flatMap((w) => w.into)).toContain('xw_gl_shell_up');
    const s = sim('gunlance', 1.5);
    const cancelAt = up.cancelWindows[0]!.from;
    const evs = [...run(s, 1, () => press(Btn.Combo)), ...run(s, cancelAt), ...run(s, 1, () => press(Btn.Sub)), ...settle(s)];
    expect(started(evs)).toEqual(['uppercut', 'shell_up']);
    expect(s.player.extraWeapon!.loaded).toBe(2);
    expect(sounds(evs)).toContain('xw_shell');
    // 状態の決まり: 上方砲撃も砲弾を使い、空なら装填
    const st = makeExtraWeapon('gunlance')!;
    commit(st, 'shell_up');
    expect(st.loaded).toBe(2);
    st.loaded = 0;
    expect(resolveExtra(st, 'player.gunlance.shell_up')).toBe('player.gunlance.reload');
  });

  it('銃槍（v0.83.0）の動き: 斬り上げは穂先を下から頭の上まで振り上げる。上方砲撃は斜め上へ、砲撃は正面へ撃ち、撃った後に銃口が跳ねる。装填は穂先を立てる。大砲撃は腰を深く落として溜める', () => {
    const track = (id: string) => content.tracks.get(content.actions.get(`player.gunlance.${id}`)!.weaponTrack!)!;
    const dirY = (id: string, t: number): number => track(id).keys.find((k) => k.t === t)!.dir[1];
    const up = content.actions.get('player.gunlance.uppercut')!;
    // 斬り上げ: 引いた時は穂先が下（6）、当たりの終わり（22）には、ほぼ真上
    expect(dirY('uppercut', 6)).toBeLessThan(-0.2);
    expect(dirY('uppercut', 22)).toBeGreaterThan(0.8);
    expect(up.hitWindows[0]!.damageType).toBe('cut');
    expect([up.hitWindows[0]!.from, up.hitWindows[0]!.to]).toEqual([13, 22]);
    // 砲撃: 撃つ時（18）は水平、反動（23）で上へ跳ねる。上方砲撃: 撃つ時（20）は 40〜55° 上
    expect(Math.abs(dirY('shell', 18))).toBeLessThan(0.05);
    expect(dirY('shell', 23)).toBeGreaterThan(0.1);
    const upAngle = (Math.asin(dirY('shell_up', 20)) * 180) / Math.PI;
    expect(upAngle).toBeGreaterThan(40);
    expect(upAngle).toBeLessThan(55);
    // 装填: 込める時（53）は、穂先が 55° より上
    expect(dirY('reload', 53)).toBeGreaterThan(0.8);
    // 大砲撃: 溜めの間（30〜86）、腰は構えより 0.12m 以上低く、銃口は水平
    const wf = WEAPON_MOTIONS.xw_gunlance_wyvern_fire!, idleHip = WEAPON_STANCES.gunlance!.idle!.ctl.hip![1]!;
    const hipKeys = wf.ch.hip!.filter((k) => k[0]! >= 30 && k[0]! <= 86);
    expect(hipKeys.length).toBeGreaterThanOrEqual(3);
    for (const k of hipKeys) expect(k[2]!).toBeLessThanOrEqual(idleHip - 0.12);
    expect(Math.abs(dirY('wyvern_fire', 86))).toBeLessThan(0.05);
    // 反動で滑る曲線は、負（向いている方の逆）。撃つ tick までは 0
    const curve = (id: string) => content.curves.get(id)!.keys;
    expect(curve('xw_gunlance_shell').at(-1)![1]).toBeCloseTo(-0.28, 5);
    expect(curve('xw_gunlance_shell').filter((k) => k[0]! <= 17).every((k) => k[1] === 0)).toBe(true);
    expect(curve('xw_gunlance_wyvern_fire').at(-1)![1]).toBeCloseTo(-1.1, 5);
  });

  it('軽弩: 主で 1 発射つと、弾（round）が銃口から出て標的に当たり、込めた弾が 1 つ減る。空になると主は装填になる', () => {
    const s = sim('light_bowgun', 6);
    const n = s.player.extraWeapon!.loaded;
    const evs = [...run(s, 1, () => press(Btn.Main)), ...run(s, 16)];
    expect(s.projectiles).toHaveLength(1);
    expect(s.projectiles[0]).toMatchObject({ kind: 'round', actionId: 'player.light_bowgun.fire' });
    // 銃口は、体の前・胸の高さ
    expect(s.projectiles[0]!.pos.y).toBeGreaterThan(0.9);
    evs.push(...settle(s), ...run(s, 30));
    expect(hits(evs)).toHaveLength(1);
    expect(hits(evs)[0]!.windowId).toBe('arrow');
    expect(s.player.extraWeapon!.loaded).toBe(n - 1);
    s.player.extraWeapon!.loaded = 0;
    const empty = [...run(s, 1, () => press(Btn.Main)), ...settle(s)];
    expect(started(empty)).toEqual(['reload']);
    expect(sounds(empty)).toEqual(['xw_reload']);
    expect(s.player.extraWeapon!.loaded).toBe(n);
  });

  it('軽弩: 同時押しの速射は、弾 1 つで 3 発。抜いている間の道具の送りで弾の種類を選び、散弾は 3 つに分かれる', () => {
    const s = sim('light_bowgun', 5);
    const n = s.player.extraWeapon!.loaded;
    const rapid = [...run(s, 1, () => press(Btn.Combo)), ...settle(s), ...run(s, 30)];
    expect(started(rapid)).toEqual(['rapid_fire']);
    expect(sounds(rapid).filter((x) => x === 'xw_shot')).toHaveLength(3);
    expect(hits(rapid)).toHaveLength(3);
    expect(s.player.extraWeapon!.loaded).toBe(n - 1);
    // 道具の送り 2 回で散弾（道具の欄は動かない）
    const item0 = s.player.itemIndex;
    run(s, 1, () => press(Btn.ItemNext));
    run(s, 1, () => press(Btn.ItemNext));
    expect([s.player.extraWeapon!.ammo, s.player.itemIndex]).toEqual([2, item0]);
    const spread = [...run(s, 1, () => press(Btn.Main)), ...settle(s)];
    expect(started(spread)).toEqual(['reload']);
    run(s, 1, () => press(Btn.Main));
    run(s, 15);
    expect(s.projectiles).toHaveLength(3);
    expect(new Set(s.projectiles.map((a) => Math.round(Math.atan2(a.vel.x, a.vel.z) * 100))).size).toBe(3);
    // 納刀している間は、道具の送りは道具を選ぶ
    settle(s);
    s.player.drawn = false;
    run(s, 1, () => press(Btn.ItemNext));
    expect(s.player.extraWeapon!.ammo).toBe(2);
  });

  it('軽弩・重弩: 固有を押して狙うと、体が狙いの向きを向いて止まり、射っている間も狙いが続く。弾は狙いの線の当たる所へ飛ぶ', () => {
    for (const family of ['light_bowgun', 'heavy_bowgun']) {
      const s = sim(family, 9);
      const aim = { aimYaw: 0.05, aimPitch: 0.04 };
      run(s, 5, () => frame({ held: Btn.Special, moveX: 1, ...aim }));
      expect(s.player.aim, family).toEqual({ yaw: 0.05, pitch: 0.04 });
      run(s, 1, () => frame({ held: Btn.Special | Btn.Main, pressed: Btn.Main, ...aim }));
      let seen = false;
      for (let i = 0; i < 60 && s.player.mode === 'action'; i++) {
        run(s, 1, () => frame({ held: Btn.Special, ...aim }));
        expect(s.player.aim, `${family} ${i}`).not.toBeNull();
        if (s.projectiles.length && !seen) {
          seen = true;
          const a = s.projectiles[0]!;
          // 右上を狙ったので、弾は右（+X の向きは左なので x が増える側）・上へ向かう
          expect(a.vel.y, family).toBeGreaterThan(0);
          expect(Math.atan2(a.vel.x, a.vel.z), family).toBeGreaterThan(0);
        }
      }
      expect(seen, family).toBe(true);
    }
  });

  it('重弩: 同時押しの据え構えの次の 1 発は 1.12 倍。構えている間は歩みが遅い。弾の威力は 12m までそのまま、遠いと下がる', () => {
    const shot = (brace: boolean): number => {
      const s = sim('heavy_bowgun', 7);
      if (brace) {
        run(s, 1, () => press(Btn.Combo));
        settle(s);
        expect(s.player.extraWeapon!.brace).toBe(true);
      }
      const evs = [...run(s, 1, () => press(Btn.Main)), ...settle(s), ...run(s, 30)];
      expect(s.player.extraWeapon!.brace).toBe(false);
      return hits(evs)[0]!.damage;
    };
    const plain = shot(false), braced = shot(true);
    expect(braced / plain).toBeCloseTo(BRACE_SHOT_SCALE, 1);
    const walk = (brace: boolean): number => {
      const s = sim('heavy_bowgun', 12);
      s.player.extraWeapon!.brace = brace;
      const z0 = s.player.pos.z;
      run(s, 60, () => frame({ moveZ: -1 }));
      return Math.abs(s.player.pos.z - z0);
    };
    expect(walk(true) / walk(false)).toBeCloseTo(0.55, 1);
    expect([roundDistanceScale(3), roundDistanceScale(12), roundDistanceScale(24), roundDistanceScale(60)]).toEqual([1, 1, 0.5, 0.35]);
  });

  it('響笛（v0.85.0。D-185）の動き: ぶん回しは、頭の上へ担ぎ上げてから振り下ろし、左は左下・右は右下へ抜ける。踏み込む。柄の突きは前へ', () => {
    const track = (id: string) => content.tracks.get(content.actions.get(`player.hunting_horn.${id}`)!.weaponTrack!)!;
    const dirAt = (id: string, t: number) => track(id).keys.find((k) => k.t === t)!.dir;
    // 担ぎ上げた所（左 13・右 16）は、笛がほぼ真上〜後ろ。振り抜いた所（左 31・右 35）は、下を向く
    expect(dirAt('swing_left', 13)[1]).toBeGreaterThan(0.7);
    expect(dirAt('swing_right', 16)[1]).toBeGreaterThan(0.7);
    expect(dirAt('swing_left', 31)[1]).toBeLessThan(-0.2);
    expect(dirAt('swing_right', 35)[1]).toBeLessThan(-0.2);
    // 左ぶん回しは左（+X）へ、右ぶん回しは右（-X）へ抜ける
    expect(dirAt('swing_left', 31)[0]).toBeGreaterThan(0.3);
    expect(dirAt('swing_right', 35)[0]).toBeLessThan(-0.3);
    // 踏み込み: 左 0.32m・右 0.26m 進む
    const curve = (id: string) => content.curves.get(id)!.keys.at(-1)![1];
    expect(curve('xw_hunting_horn_swing_left')).toBeCloseTo(0.32, 5);
    expect(curve('xw_hunting_horn_swing_right')).toBeCloseTo(0.26, 5);
    // 当たり・係数・連係は、これまでと同じ
    const left = content.actions.get('player.hunting_horn.swing_left')!, right = content.actions.get('player.hunting_horn.swing_right')!;
    expect([left.durationTicks, left.hitWindows[0]!.damageCoefficient, left.hitWindows[0]!.damageType]).toEqual([56, 0.32, 'blunt']);
    expect([right.durationTicks, right.hitWindows[0]!.damageCoefficient]).toEqual([64, 0.34]);
    expect(left.cancelWindows.flatMap((w) => w.into)).toEqual(['xw_hh_right', 'xw_hh_slam', 'roll']);
    // 柄の突き: 突き出した所（17）で、笛は前（+Z）を向く
    expect(dirAt('poke', 14)[2]).toBeGreaterThan(0.8);
  });

  it('演奏の構え・狙い・据え構え（v0.85.0）: 構えたままの姿（hold）を、その系統だけが持つ。音の動きは、演奏の構えから始まって構えへ戻る', () => {
    const ST = WEAPON_STANCES;
    expect(ST.hunting_horn!.recital).toBeDefined();
    expect([ST.light_bowgun!.aim, ST.heavy_bowgun!.aim, ST.heavy_bowgun!.brace].every(Boolean)).toBe(true);
    expect([ST.light_bowgun!.brace, ST.gunlance!.aim, ST.gunlance!.recital, ST.hunting_horn!.aim].every((x) => x === undefined)).toBe(true);
    expect(canSolve('hunting_horn', { kind: 'hold', stance: 'recital' })).toBe(true);
    expect(canSolve('heavy_bowgun', { kind: 'hold', stance: 'brace' })).toBe(true);
    expect(canSolve('light_bowgun', { kind: 'hold', stance: 'aim' })).toBe(true);
    expect(canSolve('light_bowgun', { kind: 'hold', stance: 'brace' })).toBe(false);
    expect(canSolve('gunlance', { kind: 'hold', stance: 'aim' })).toBe(false);
    // 演奏の構え: 笛は、ほぼ真上を向く（胸の座標）。立ちの構えより立っている
    const rec = ST.hunting_horn!.recital!.ctl, idle = ST.hunting_horn!.idle.ctl;
    expect(rec.dir![1]!).toBeGreaterThan(0.9);
    expect(rec.dir![1]!).toBeGreaterThan(idle.dir![1]! + 0.1);
    for (const n of [1, 2, 3]) {
      const m = WEAPON_MOTIONS[`xw_hunting_horn_play_note${n}`]!;
      expect(m.base.grip, `音 ${n} の始まり`).toEqual(rec.grip);
      expect(m.ch.grip!.at(-1)!.slice(1), `音 ${n} の終わり`).toEqual(rec.grip);
    }
    // 構えに入る動きは構えで終わり、解く動きは構えから始まる
    expect(WEAPON_MOTIONS.xw_hunting_horn_recital_enter!.ch.grip!.at(-1)!.slice(1)).toEqual(rec.grip);
    expect(WEAPON_MOTIONS.xw_hunting_horn_recital_exit!.base.grip).toEqual(rec.grip);
    // 音 1 は左へ・音 2 は右へ傾け、音 3 は持ち上げる（3 つの音の姿が違う）
    const peak = (n: number, t: number) => WEAPON_MOTIONS[`xw_hunting_horn_play_note${n}`]!.ch;
    const dx = (n: number, t: number): number => peak(n, t).dir!.find((k) => k[0] === t)![1]!;
    expect(dx(1, 28)).toBeGreaterThan(rec.dir![0]! + 0.2);
    expect(dx(2, 30)).toBeLessThan(rec.dir![0]! - 0.2);
    expect(peak(3, 32).grip!.find((k) => k[0] === 32)![2]!).toBeGreaterThan(rec.grip![1]! + 0.08);
    // 据え構え: 腰が、立ちより 0.15m 以上低い
    expect(ST.heavy_bowgun!.brace!.ctl.hip![1]!).toBeLessThan(ST.heavy_bowgun!.idle.ctl.hip![1]! - 0.15);
  });

  it('軽弩・重弩（v0.85.0。D-186）の動き: 射つと銃口が跳ねる（重弩のほうが大きい）。重弩は反動で 0.12m 滑り、軽弩は滑らない。速射は 1 発ごとに銃口が上がる', () => {
    const dirY = (fam: string, id: string, t: number): number => content.tracks.get(content.actions.get(`player.${fam}.${id}`)!.weaponTrack!)!.keys.find((k) => k.t === t)!.dir[1];
    const lightKick = dirY('light_bowgun', 'fire', 17) - dirY('light_bowgun', 'fire', 13);
    const heavyKick = dirY('heavy_bowgun', 'fire', 28) - dirY('heavy_bowgun', 'fire', 23);
    expect(lightKick).toBeGreaterThan(0.1);
    expect(heavyKick).toBeGreaterThan(lightKick);
    expect(dirY('light_bowgun', 'rapid_fire', 45)).toBeGreaterThan(dirY('light_bowgun', 'rapid_fire', 31));
    expect(dirY('light_bowgun', 'rapid_fire', 31)).toBeGreaterThan(dirY('light_bowgun', 'rapid_fire', 17));
    expect(content.curves.get('xw_heavy_bowgun_fire')!.keys.at(-1)![1]).toBeCloseTo(-0.12, 5);
    expect(content.actions.get('player.light_bowgun.fire')!.rootMotion.mode).toBe('none');
    // 装填: 軽弩は銃口を上へ立て、重弩は下げる
    expect(dirY('light_bowgun', 'reload', 40)).toBeGreaterThan(0.5);
    expect(dirY('heavy_bowgun', 'reload', 62)).toBeLessThan(-0.3);
    // simulation: 重弩の射撃で、向きを変えずに後ろへ 0.12m
    const s = sim('heavy_bowgun', 8);
    const z0 = s.player.pos.z;
    const evs = [...run(s, 1, () => press(Btn.Main)), ...settle(s)];
    expect(started(evs)).toEqual(['fire']);
    expect(z0 - s.player.pos.z).toBeCloseTo(0.12, 2);
    expect(s.player.yaw).toBe(0);
  });

  it('重弩（v0.85.0）: 据え構えの次の射撃は、低い姿のまま射つ動き（fire_braced）で、1.12 倍。滑らない。向きを入れた回避は、ほかの武器と同じ前転（短い身かわしは、入力なしの回避）', () => {
    const fam = content.families.get('heavy_bowgun')!;
    expect(fam.actions.dodge).toBeUndefined();
    expect(fam.actions.dodgeIdle).toBe('player.heavy_bowgun.dodge');
    const s = sim('heavy_bowgun', 8);
    const plain = hits([...run(s, 1, () => press(Btn.Main)), ...settle(s)])[0]!;
    placeInFrontOfHead(s, 8);
    const z0 = s.player.pos.z;
    const evs = [...run(s, 1, () => press(Btn.Combo)), ...settle(s), ...run(s, 1, () => press(Btn.Main)), ...settle(s)];
    expect(started(evs)).toEqual(['charge_stance', 'fire_braced']);
    expect(hits(evs)[0]!.damage / plain.damage).toBeCloseTo(BRACE_SHOT_SCALE, 1);
    expect(s.player.extraWeapon!.brace).toBe(false);
    expect(s.player.pos.z).toBeCloseTo(z0, 5);
    // 向きを入れた回避は前転、入れなければ短い身かわし
    const roll = [...run(s, 1, () => frame({ pressed: Btn.Dodge, held: Btn.Dodge, moveX: 1 })), ...settle(s)];
    expect(started(roll)).toEqual(['roll']);
    const hop = [...run(s, 1, () => press(Btn.Dodge)), ...settle(s)];
    expect(started(hop)).toEqual(['dodge']);
    // 状態の決まり: 据え構えの間だけ、射撃が fire_braced へ替わる（軽弩は替わらない）
    const st = makeExtraWeapon('heavy_bowgun')!;
    expect(resolveExtra(st, 'player.heavy_bowgun.fire')).toBe('player.heavy_bowgun.fire');
    st.brace = true;
    expect(resolveExtra(st, 'player.heavy_bowgun.fire')).toBe('player.heavy_bowgun.fire_braced');
  });

  it('同じ入力なら、4 系統とも同じ結果になる（状態は入力と tick だけで決まる）', () => {
    for (const family of EXTRA_FAMILIES) {
      const play = (): string => {
        const s = sim(family, family.endsWith('bowgun') ? 6 : 1.4);
        const script = [Btn.Main, Btn.Sub, Btn.Combo, Btn.Special, Btn.Main, Btn.ItemNext, Btn.Sub, Btn.Main, Btn.Dodge, Btn.Combo];
        for (const btn of script) {
          run(s, 1, () => press(btn));
          run(s, 70);
        }
        return s.hash();
      };
      expect(play(), family).toBe(play());
    }
  });
});
