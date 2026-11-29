// 狩りの通しの検査の道具（v0.85.0。D-186。docs/spec.md の 33.11）: 決まった手順で動く狩人（bot）が、依頼を始めから終わりまで遊ぶ。
// 足した 4 系統（響笛・銃槍・軽弩・重弩）で、大型（初級のガルドロス）を、最初から持つ装備で狩り切れることを確かめる。
// bot は上手ではない（技の当たりの始まりを見て、防御・回避・間合いを取るだけ）。入力は InputFrame だけで、simulation の中の値は読むが書かない。
import { ARMOR_SLOTS, type Content } from '../src/data/schemas';
import { Btn, type InputFrame } from '../src/game/inputFrame';
import { AMMO_UNLIMITED } from '../src/game/extraWeapons';
import { monsterBlockers, monsterShapes, type MonsterState } from '../src/game/monster';
import { distPointSeg, distSegSeg, toWorld, v3, type V3 } from '../src/core/math';
import type { SimEvent } from '../src/game/events';
import { Simulation } from '../src/game/sim';
import { frame } from './helpers';

export interface HuntLog {
  phase: string;
  reason: string | null;
  ticks: number;
  faints: number;
  /** 当てた回数と、与えたダメージの合計 */
  hits: number;
  damage: number;
  /** 始めた行動の回数（id の最後のことば） */
  started: Record<string, number>;
  /** 防御で受けた回数・被弾の回数・回復液を飲んだ回数 */
  guarded: number;
  hurt: number;
  healed: number;
  /** 被弾した時に、標的が出していた技（技の名前 → 回数。検査の読み解き用） */
  hurtBy?: Record<string, number>;
  monsterHp: number;
  monsterMaxHp: number;
  /** 終わった時の、砲弾・弾・旋律などの状態（その系統が持つ時） */
  extra: unknown;
}

const wrap = (a: number): number => Math.atan2(Math.sin(a), Math.cos(a));

/** いまの技の、次の当たりの始まりまでの tick（当たっている間は 0、もう当たりが無ければ Infinity） */
function dangerOf(m: MonsterState): number {
  const a = m.action;
  if (!a) return Infinity;
  let best = Infinity;
  for (const h of a.def.hitWindows ?? []) if (a.tick <= h.to) best = Math.min(best, Math.max(0, h.from - a.tick));
  return best;
}
/** いまの技が終わるまでの tick（技の外は 0） */
const restOf = (m: MonsterState): number => (m.action ? m.action.def.durationTicks - m.action.tick : 0);

/** 体の円の、前の端（m）。これが長い種（ボルガム。前腕が 4m 先まである）は、中心ではなく、いちばん近い低い部位を狙う */
const frontOf = (m: MonsterState): number => Math.max(m.def.bodyRadius, ...(m.def.collision ?? []).map((c) => c.z + c.r));
/** いちばん近い、低い部位（下の端が 1.2m より下 = 腕・後脚）の上の点。無ければ中心 */
function lowPart(m: MonsterState, px: number, pz: number): { x: number; z: number } {
  let best = { x: m.pos.x, z: m.pos.z }, bd = Infinity;
  for (const sh of monsterShapes(m)) {
    const b = sh.b ?? sh.a;
    if (Math.min(sh.a.y, b.y) - sh.r > 1.2) continue;
    const ax = sh.a.x, az = sh.a.z, vx = b.x - ax, vz = b.z - az, L = vx * vx + vz * vz;
    const t = L > 0 ? Math.max(0, Math.min(1, ((px - ax) * vx + (pz - az) * vz) / L)) : 0;
    const x = ax + vx * t, z = az + vz * t, d = Math.hypot(px - x, pz - z) - sh.r;
    if (d < bd) { bd = d; best = { x, z }; }
  }
  return best;
}

/**
 * 銃槍の技の、当たっている間の線（狩人から見た座標 m。tools/weapons/extra_classes.mjs の軌道の、当たりの区間を、1 本の線で代表させたもの。v0.93.0）。
 * 突きは、高さ 1.14m・体の中心から横へ 0.2m・前へ 1.15〜2.85m の、太さ 0.1m の水平の線: 地面に近い細い形（足先・尾の先・伏せた頭）の上を通り過ぎる。
 * 砲撃は、前へ 2.0〜3.1m・高さ 1.25〜1.4m の、太さ 0.36m: 上の端が 0.9m より高い形に掛かる。斬り上げは、高さ 1.0m から上へ振り上げる
 */
const LANCE_LINES = {
  thrust: { a: v3(-0.2, 1.14, 1.15), b: v3(-0.2, 1.15, 2.85), r: 0.1 },
  shell: { a: v3(-0.23, 1.25, 2.0), b: v3(-0.23, 1.4, 3.1), r: 0.36 },
  uppercut: { a: v3(-0.22, 1.25, 1.2), b: v3(-0.22, 2.9, 2.2), r: 0.1 },
} as const;
/** 槍の線の、体の中心からの横のずれ（m） */
const LANCE_SIDE = 0.2;
/** いまの立つ所から、yaw を向いて出した時に、その技の線が、標的の形に掛かるか（縁をかすめるだけ（5cm より浅い）は、数えない） */
function lanceReaches(m: MonsterState, pos: V3, yaw: number, kind: keyof typeof LANCE_LINES): boolean {
  const l = LANCE_LINES[kind], a = toWorld(l.a, pos, yaw), b = toWorld(l.b, pos, yaw);
  return monsterShapes(m).some((sh) => (sh.b ? distSegSeg(a, b, sh.a, sh.b) : distPointSeg(sh.a, a, b)) < sh.r + l.r - 0.05);
}

/**
 * 銃槍（v0.93.0）: 体の前が長い種で、突く点（q）と、そこを突く時に立つ所（s）。無ければ null。
 * ・突く点は、形の芯のうち、突きの高さ（1.14m）が形に掛かる区間の上。地面に近い細い形（足先・尾の先・伏せた頭 = 上の端が 0.5〜1.0m）は、
 *   突きが上を通り過ぎるので選ばない（v0.92.0 までは、いちばん近い低い部位を狙い、地を這う種 = アルヴォーダ・デルヴァスで、7 割が空振りだった）
 * ・立つ所は、突く点から間合い（芯まで reach − 0.25m）だけ離れた、16 方向のうち、体の円（押し合いの円 + 狩人の半径）の外で、歩ける所。
 *   いちばん近い所を選ぶ（途中で体の円を横切る所は、2.5m 遠いとして数える = 頭の円の向こうの胴は、正面から押さずに、横へ回って突く）
 */
function lanceSpot(m: MonsterState, px: number, pz: number, reach: number, pr: number, standable: (x: number, z: number) => boolean): { q: { x: number; z: number }; s: { x: number; z: number } } | null {
  const H = LANCE_LINES.thrust.a.y;
  const circles = monsterBlockers(m).map((c) => ({ x: c.x, z: c.z, r: c.r + pr + 0.08 }));
  const crosses = (ax: number, az: number, bx: number, bz: number): boolean => circles.some((c) => {
    const dx = bx - ax, dz = bz - az, L = dx * dx + dz * dz, u = L > 0 ? Math.max(0, Math.min(1, ((c.x - ax) * dx + (c.z - az) * dz) / L)) : 0;
    return Math.hypot(c.x - (ax + dx * u), c.z - (az + dz * u)) < c.r - 0.2;
  });
  let best: { q: { x: number; z: number }; s: { x: number; z: number } } | null = null, bc = Infinity;
  for (const sh of monsterShapes(m)) {
    const b = sh.b ?? sh.a;
    // 芯の上の、突きの高さが掛かる区間 [t0, t1]。狙いが横へ 0.3m ずれても掛かる高さの幅で見る
    const v = Math.sqrt(Math.max(0, (sh.r + 0.1) ** 2 - 0.3 ** 2)) - 0.08;
    if (v <= 0) continue;
    const lo = H - v, hi = H + v, dy = b.y - sh.a.y;
    let t0 = 0, t1 = 1;
    if (Math.abs(dy) < 1e-6) { if (sh.a.y < lo || sh.a.y > hi) continue; }
    else {
      const u0 = (lo - sh.a.y) / dy, u1 = (hi - sh.a.y) / dy;
      t0 = Math.max(0, Math.min(u0, u1));
      t1 = Math.min(1, Math.max(u0, u1));
      if (t0 > t1) continue;
    }
    // 区間の真ん中と、長い形（胴）は、その間も
    const span = Math.hypot(b.x - sh.a.x, b.z - sh.a.z) * (t1 - t0);
    for (const t of span < 0.6 ? [(t0 + t1) / 2] : [t0 + (t1 - t0) * 0.15, t0 + (t1 - t0) * 0.5, t0 + (t1 - t0) * 0.85]) {
      const qx = sh.a.x + (b.x - sh.a.x) * t, qz = sh.a.z + (b.z - sh.a.z) * t;
      for (let k = 0; k < 16; k++) {
        const a = (k * Math.PI) / 8, sx = qx + Math.sin(a) * (reach - 0.25), sz = qz + Math.cos(a) * (reach - 0.25);
        if (circles.some((c) => Math.hypot(sx - c.x, sz - c.z) < c.r) || !standable(sx, sz)) continue;
        const cost = Math.hypot(px - sx, pz - sz) + (crosses(px, pz, sx, sz) ? 2.5 : 0);
        if (cost < bc) { bc = cost; best = { q: { x: qx, z: qz }, s: { x: sx, z: sz } }; }
      }
    }
  }
  return best;
}

interface Bot {
  /** 押した後、次に同じボタンを押せるまでの待ち（連打で先行入力を汚さない） */
  wait: number;
  /** 手順のある動き（演奏・大砲撃・回復）の進み */
  script: { kind: string; step: number; t: number } | null;
  engage: number;
  buffed: boolean;
}

const QUEST = 'quest.basin.003';

/** 依頼「岩場の足音」（初級のガルドロス。訓練場の地図）を、その系統の最初の武器と防具で、終わるまで遊ぶ */
export function hunt(content: Content, family: string, opts: { seed?: number; maxTicks?: number; armorTier?: string; questId?: string; /** 検査の読み解き用: 毎 tick、その tick の出来事と一緒に呼ぶ（読むだけ） */ probe?: (sim: Simulation, events: readonly SimEvent[]) => void } = {}): HuntLog {
  const sim = new Simulation(content, {
    seed: opts.seed ?? 7,
    mapId: content.quests.get(opts.questId ?? QUEST)!.mapId,
    weaponId: `weapon.${family}.001`,
    monsterId: null,
    monsterAttacks: true,
    questId: opts.questId ?? QUEST,
    // 防具は、段の道のいちばん上（輝殻）。bot は上手に避けられないので、最初の防具では 3 度力尽きる（武器は、最初の物のまま）
    armorIds: ARMOR_SLOTS.map((s) => `armor.${s}.${opts.armorTier ?? '005'}`),
  });
  const p = sim.player;
  const hp0 = p.hp;
  const log: HuntLog = { phase: 'active', reason: null, ticks: 0, faints: 0, hits: 0, damage: 0, started: {}, guarded: 0, hurt: 0, healed: 0, monsterHp: 0, monsterMaxHp: 0, extra: null };
  const bot: Bot = { wait: 0, script: null, engage: 0, buffed: false };
  const target = (): MonsterState | undefined => sim.monsters.find((m) => !m.dead);
  log.monsterMaxHp = target()?.hp ?? 0;
  const max = opts.maxTicks ?? 60 * 60 * 16;
  const melee = family === 'gunlance' || family === 'hunting_horn';
  // 体の前が長い種は、近い低い部位（の芯）までの距離で測る。芯までなので、間合いは 1m 短く（部位の太さの分）
  const long = (m: MonsterState): boolean => frontOf(m) > 2.5;
  const reachOf = (m: MonsterState): number => (family === 'gunlance' ? 3.3 : 2.6) - (long(m) ? 1.0 : 0);

  /** 立てる所: エリアの中で、岩・深い水場の外 */
  const standable = (x: number, z: number): boolean => {
    const area = sim.world.areaAt(p.pos.x, p.pos.z), r = content.player.radius + 0.1;
    return sim.world.inArea(area, x, z, r) && area.rocks.every((c) => Math.hypot(x - c.x, z - c.z) >= c.r + r) && (area.pools ?? []).every((c) => Math.hypot(x - c.x, z - c.z) >= c.r + r);
  };

  const decide = (m: MonsterState): InputFrame => {
    if (bot.wait > 0) bot.wait--;
    const reach = reachOf(m);
    // 銃槍で、体の前が長い種（v0.93.0）: 槍は、体の中心から横へ LANCE_SIDE だけ離れた線を通る。狙う点が、その線の上に来る向き
    // = 狙う点から横へずらした点を向く（細い部位 = 腕・脚を、正面で外さない）。近すぎる時（1m の内）は、ずらさない
    const lance = family === 'gunlance' && long(m);
    const lanceAim = (q: { x: number; z: number }): { x: number; z: number } => {
      const qx = q.x - p.pos.x, qz = q.z - p.pos.z, qd = Math.hypot(qx, qz);
      return qd < 1 ? q : { x: q.x + (qz / qd) * LANCE_SIDE, z: q.z - (qx / qd) * LANCE_SIDE };
    };
    const low = melee && long(m) ? lowPart(m, p.pos.x, p.pos.z) : m.pos;
    // いちばん近い低い部位へ、いま届くか（間合いの内で、そちらを向けば、突きか砲撃の線が掛かる）。届くなら、そこを狙う（動かずに打てる）。
    // 届かなければ、突きの高さが掛かる点と、そこを突く時に立つ所を選ぶ（lanceSpot。無ければ、これまでどおり、いちばん近い低い部位）
    let spot: ReturnType<typeof lanceSpot> = null;
    if (lance) {
      const la = lanceAim(low), yaw = Math.atan2(la.x - p.pos.x, la.z - p.pos.z);
      const direct = Math.hypot(low.x - p.pos.x, low.z - p.pos.z) <= reach && (lanceReaches(m, p.pos, yaw, 'thrust') || lanceReaches(m, p.pos, yaw, 'shell'));
      if (!direct) spot = lanceSpot(m, p.pos.x, p.pos.z, reach, content.player.radius, standable);
    }
    const at = spot ? lanceAim(spot.q) : lance ? lanceAim(low) : low;
    const dx = at.x - p.pos.x, dz = at.z - p.pos.z;
    const d = Math.hypot(dx, dz), yawTo = Math.atan2(dx, dz), off = wrap(yawTo - p.yaw);
    const toward = (k = 1): Partial<InputFrame> => ({ moveX: (dx / (d || 1)) * k, moveZ: (dz / (d || 1)) * k });
    // 離れる・横へ外れるのは、体の中心から（狙っている部位からではなく。体の前が長い種のため。ほかの種では同じ）
    const cx = m.pos.x - p.pos.x, cz = m.pos.z - p.pos.z, cd = Math.hypot(cx, cz) || 1;
    const away = (k = 1): Partial<InputFrame> => ({ moveX: (-cx / cd) * k, moveZ: (-cz / cd) * k });
    /** 横へ（突進の線から外れる向き） */
    const side = (k = 1): Partial<InputFrame> => ({ moveX: (cz / cd) * k, moveZ: (-cx / cd) * k });
    /** 銃槍: 寄る。立つ所が決まっていれば、そこへ（突く点へまっすぐ、ではなく） */
    const approach = (): Partial<InputFrame> => {
      if (!spot) return toward();
      const sx = spot.s.x - p.pos.x, sz = spot.s.z - p.pos.z, sd = Math.hypot(sx, sz);
      return sd > 0.05 ? { moveX: sx / sd, moveZ: sz / sd } : {};
    };
    /** 斬りかかってよい時: モンスターが技の後隙にいる（もう当たりが無く、終わるまで間がある）か、次の当たりまで遠い */
    const rest = restOf(m);
    const danger = dangerOf(m), x = p.extraWeapon;
    const safe = m.action ? (danger === Infinity ? rest >= 16 : danger > 75) : false;
    const tap = (btn: number, wait = 8, more: Partial<InputFrame> = {}): InputFrame => {
      if (bot.wait > 0) return frame(more);
      bot.wait = wait;
      return frame({ pressed: btn, held: btn | (more.held ?? 0), ...more, ...(more.held ? { held: btn | more.held } : {}) });
    };
    if (p.mode === 'hurt' || p.mode === 'dead') {
      bot.script = null;
      return frame();
    }
    const tonic = p.items.find((i) => i.itemId === 'item.heal_tonic' && i.count > 0);
    // ---- 回復: 体力が半分を切ったら、離れて、納刀して、飲む ----
    if (p.hp < hp0 * 0.5 && tonic) {
      if (p.mode === 'free') {
        if (d < 9 && danger < 120) return frame({ ...away(), held: p.drawn ? 0 : Btn.Sprint });
        if (p.drawn) return tap(Btn.Item, 30);
        if (p.items[p.itemIndex]?.itemId !== 'item.heal_tonic') return tap(Btn.ItemNext, 6);
        if (bot.wait === 0) log.healed++;
        return tap(Btn.Item, 40);
      }
      return frame();
    }
    // ---- 手順のある動き ----
    const s = bot.script;
    if (s) {
      s.t++;
      if (s.kind === 'recital') {
        // 演奏の構え → 音 1・2・3（攻撃の旋律）→ 構えを解く。モンスターが寄ってきたら、やめて離れる
        const order = [Btn.Special, Btn.Main, Btn.Sub, Btn.Combo, Btn.Special];
        if (p.mode !== 'free') return frame();
        if (s.step >= order.length) {
          bot.script = null;
          bot.buffed = true;
          return frame();
        }
        if (bot.wait > 0) return frame();
        const b = order[s.step++]!;
        return tap(b, 10);
      }
      if (s.kind === 'wyvern') {
        // 防御を構えたまま（固有を押し続ける）、同時押しで大砲撃。終わるまで押し続ける
        if (s.step === 0 && p.mode === 'guard' && s.t > 12) {
          s.step = 1;
          return frame({ held: Btn.Special | Btn.Combo, pressed: Btn.Combo });
        }
        if (s.step === 1 && s.t > 30 && p.mode !== 'action') bot.script = null;
        if (s.t > 260) bot.script = null;
        return frame({ held: Btn.Special });
      }
    }
    // ---- 納刀している: 近づいて、抜く ----
    if (!p.drawn) {
      if (p.mode !== 'free') return frame();
      if (family === 'hunting_horn' && !bot.buffed && d > 10) return tap(Btn.Weapon, 20);
      const near = melee ? reach + 1.5 : 11;
      if (d > near) return frame({ ...toward(), held: d > near + 4 ? Btn.Sprint : 0 });
      return tap(Btn.Weapon, 20);
    }
    // ---- 響笛: 遠いうちに、攻撃の旋律を吹く ----
    if (family === 'hunting_horn' && !bot.buffed && p.mode === 'free' && d > 9 && danger > 60 && !x?.recital) {
      bot.script = { kind: 'recital', step: 0, t: 0 };
      return frame();
    }
    // ---- 近接（銃槍・響笛）----
    if (melee) {
      const id = p.action?.def.actionId.split('.').pop() ?? '';
      if (family === 'gunlance') {
        if (p.mode === 'action') {
          // 連係は、まだ安全な間だけ続ける
          if (!(danger > 70 || (danger === Infinity && rest > 30))) return frame();
          if (id === 'thrust' || id === 'thrust2') return tap(Btn.Main, 6);
          if (id === 'thrust3' || id === 'uppercut' || id === 'shell_up') return tap(Btn.Sub, 6);
          return frame();
        }
        if (p.mode !== 'free' && p.mode !== 'guard') return frame();
        // 斬りかかれない間は、正面を向いて防御を構え、構えたまま間合いを詰める
        if (!safe) {
          if (d > 10) return frame(toward());
          if (Math.abs(off) > 0.5 && p.mode === 'free') return frame(toward(0.3));
          return frame({ held: Btn.Special, ...(d > reach - 0.3 ? approach() : {}) });
        }
        if (p.mode !== 'free') return frame();
        if (d > reach) return frame(approach());
        if (Math.abs(off) > (lance ? 0.12 : 0.3)) return frame(toward(0.3));
        // 長い後隙の間に、大砲撃（冷却が明けていれば）
        if (x && x.cooldown === 0 && danger === Infinity && rest > 80 && d < 3.4) {
          bot.script = { kind: 'wyvern', step: 0, t: 0 };
          return frame({ held: Btn.Special });
        }
        bot.engage++;
        // 体の前が長い種（v0.93.0）: いまの向きで、突きの線が掛かるなら突き（3 回に 1 回は、掛かるなら斬り上げ）。突きが上を通り過ぎる時
        // （地を這う種の、伏せた頭や足先）は、砲撃が掛かるなら砲撃（砲弾が空なら、装填になる）、斬り上げだけが掛かるなら斬り上げ。
        // どれも掛からなければ、これまでどおり
        if (lance) {
          const hits = (kind: keyof typeof LANCE_LINES): boolean => lanceReaches(m, p.pos, p.yaw, kind);
          if (hits('thrust')) return tap(bot.engage % 3 === 0 && hits('uppercut') ? Btn.Combo : Btn.Main, 6);
          if (hits('shell')) return tap(Btn.Sub, 6);
          if (hits('uppercut')) return tap(Btn.Combo, 6);
        }
        return tap(bot.engage % 3 === 0 ? Btn.Combo : Btn.Main, 6);
      }
      // 響笛: 斬りかかれない間は、少し離れて横へ回る。当たりが近ければ、横へ転がる
      if (p.mode === 'action') {
        if (!(danger > 60 || (danger === Infinity && rest > 20))) return frame();
        if (id === 'swing_left') return tap(Btn.Main, 6);
        if (id === 'swing_right' && (danger > 130 || (danger === Infinity && rest > 90))) return tap(Btn.Combo, 6);
        return frame();
      }
      if (p.mode !== 'free') return frame();
      if (x?.recital) return tap(Btn.Special, 10);
      if (danger <= 14 && d < 9) return tap(Btn.Dodge, 20, side());
      // 当たりが近い（〜50 tick）間だけ、離れる。ほかは、寄って振る（上手ではないので、相打ちもする）
      if (danger <= 50) return frame(d < 5 ? away() : side());
      if (d > reach) return frame(toward());
      if (Math.abs(off) > 0.3) return frame(toward(0.3));
      return tap(Btn.Main, 6);
    }
    // ---- 射る（軽弩・重弩）: 間合いを取って、固有で狙いながら射つ。当たりが近ければ、横へ外れる ----
    const aim = { held: Btn.Special, aimYaw: yawTo, aimPitch: 0 };
    if (p.mode !== 'free') return frame(aim);
    const heavy = family === 'heavy_bowgun';
    if (danger <= 12 && d < 14) return tap(Btn.Dodge, 20, side());
    // 射つ動きの長さ（軽弩 42・重弩 74）より、次の当たりが近ければ、射たずに横へ外れる
    if (danger <= (heavy ? 80 : 50) && d < 14) return frame(side());
    if (d < (heavy ? 5 : 7)) return frame(away());
    if (d > 13) return frame(toward());
    if (x && !AMMO_UNLIMITED[x.ammo] && (x.reserve[x.ammo] ?? 0) === 0 && x.loaded === 0) return tap(Btn.ItemNext, 10);
    if (Math.abs(off) > 0.12) return frame(aim);
    bot.engage++;
    if (family === 'light_bowgun' && bot.engage % 3 === 0 && x?.ammo === 0 && x.loaded > 0) return tap(Btn.Combo, 8, aim);
    if (heavy && bot.engage % 4 === 0 && x && !x.brace && x.loaded > 0 && (danger === Infinity || danger > 160)) return tap(Btn.Combo, 8, aim);
    return tap(Btn.Main, 8, aim);
  };

  while (sim.hunt && sim.hunt.phase === 'active' && log.ticks < max) {
    const m = target();
    sim.step(m ? decide(m) : frame());
    log.ticks++;
    const events = sim.drainEvents();
    opts.probe?.(sim, events);
    for (const e of events) {
      if (e.type === 'hit') {
        log.hits++;
        log.damage += e.damage;
      } else if (e.type === 'guard') log.guarded++;
      else if (e.type === 'player_hurt') { log.hurt++; const k = (target()?.action?.def.actionId.split('.').pop() ?? 'none') + (('hazard' in e && e.hazard) ? '*' : ''); (log.hurtBy ??= {})[k] = (log.hurtBy[k] ?? 0) + 1; }
      else if (e.type === 'action_start' && e.actionId.startsWith('player.')) {
        const k = e.actionId.split('.').pop()!;
        log.started[k] = (log.started[k] ?? 0) + 1;
      }
    }
  }
  log.phase = sim.hunt?.phase ?? 'none';
  log.reason = sim.hunt?.reason ?? null;
  log.faints = sim.hunt?.faints ?? 0;
  log.monsterHp = sim.monsters[0]?.hp ?? 0;
  log.extra = p.extraWeapon ? { ...p.extraWeapon } : null;
  return log;
}
