// 大型モンスターの移動と休息（フィールドのエリアを渡り歩く。v0.11.0、docs/spec.md 18 章）。計算だけ。
// エリアは 1 つの座標の中に離して置いてあるので、モンスターは、誰も見ていないエリアでも、同じ処理で出口まで歩いて次のエリアへ移る。
import { DEG, angleDiff, forwardOf, turnToward, yawOf } from '../core/math';
import type { FieldDef, FieldExit } from '../data/schemas';
import { newRun } from './action';
import type { MonsterState } from './monster';
import type { SimCtx } from './player';
import { isWallStep } from './world';

/** stay = そのエリアに居る（ふつうに戦う）/ leave = 出口へ歩いている（戦わない）/ sleep = 巣で眠っている */
export interface RoamState {
  areaId: string;
  state: 'stay' | 'leave' | 'sleep';
  /** stay の残り、または sleep の残り */
  ticks: number;
  /** leave の時に向かっている出口 */
  via: FieldExit | null;
  /** 巡る順番（routes の roam）の、いま向かっている番号 */
  routeIndex: number;
  /** 弱って、巣へ向かっている */
  limping: boolean;
  /** 気づいていない間の、ぶらつき: 向かっている場所（無ければ立ち止まっている）と、立ち止まる残り */
  wander: { x: number; z: number } | null;
  idle: number;
  /** 気づいた相手が、同じエリアに居ない時間（長くなると、見失う） */
  lost: number;
  /** 離れる前の牽制（v0.43.0。#19 の M05）を、このエリアでもう見せた。エリアに着いた時と、起きた時に戻す */
  feinted: boolean;
}

/** 出口へ歩き出してから、これだけ経っても着かなければ、そのまま次のエリアへ移る（何かに引っかかって、いつまでも動けないことを避ける） */
const LEAVE_TIMEOUT_TICKS = 5400;

/** from から to へ、大型が通れる出口だけ（largeOnly が false なら、どの出口でも）を使って行く時の、最初の出口。行けなければ null。 */
export function nextHop(field: FieldDef, from: string, to: string, largeOnly = true): FieldExit | null {
  if (from === to) return null;
  const areas = new Map(field.areas.map((a) => [a.id, a]));
  const first = new Map<string, FieldExit>();
  const queue: string[] = [from];
  const seen = new Set([from]);
  while (queue.length > 0) {
    const id = queue.shift()!;
    for (const e of areas.get(id)?.exits ?? []) {
      if ((largeOnly && !e.large) || seen.has(e.to)) continue;
      seen.add(e.to);
      first.set(e.to, id === from ? e : first.get(id)!);
      if (e.to === to) return first.get(to)!;
      queue.push(e.to);
    }
  }
  return null;
}

export function createRoam(field: FieldDef, monsterId: string, ctx: SimCtx): RoamState | null {
  const route = field.routes[monsterId];
  if (!route) return null;
  const [lo, hi] = field.roam.stayTicks;
  return { areaId: route.start, state: 'stay', ticks: lo + ctx.rng.int(hi - lo + 1), via: null, routeIndex: Math.max(0, route.roam.indexOf(route.start)), limping: false, wander: null, idle: 120 + ctx.rng.int(240), lost: 0, feinted: false };
}

/** 眠りから起こす（攻撃された時と、眠り終えた時）。 */
export function wakeMonster(m: MonsterState, ctx: SimCtx, byHit: boolean): void {
  if (!m.roam || !m.asleep) return;
  m.asleep = false;
  m.roam.state = 'stay';
  m.roam.ticks = ctx.field?.roam.wakeStayTicks ?? 1800;
  m.roam.feinted = false;
  // 眠り終えて起きたら、もう巣へ向かう理由は無い（また弱れば、また向かう）。
  // 攻撃されて起きた時は、弱ったままなので、しばらく戦った後、また眠る
  if (!byHit) m.roam.limping = false;
  ctx.emit({ type: 'monster_wake', target: m.id, byHit });
}

/**
 * (tx, tz) へ向かう時の向き。まっすぐ行くと岩に当たるなら、いちばん手前の岩の脇を目指す。
 * 脇がエリアの外になる側は選ばない。自然な形のエリアで、外周に遮られて見えない時は、道しるべを伝う（v0.20.0）。
 * 深い水場（v0.93.0。歩いては入れない大きな円）も、岩と同じに避ける。水場は大きいので、脇の点ではなく、円（縁 + 体の半径 + 1.4m）の接線の向きへ進む
 * （脇の点を目指すと、近くから回る時に、体が縁をこする）。岩の脇が水場の中になる側は、選ばない。アルヴォーダが岸へ歩く時も、これを使う
 */
export function headingTo(m: MonsterState, tx: number, tz: number, ctx: SimCtx): number {
  const area = ctx.world.areaAt(m.pos.x, m.pos.z);
  const aim = ctx.world.steerTo(area, m.pos.x, m.pos.z, tx, tz, m.def.bodyRadius + 0.3, m);
  tx = aim.x;
  tz = aim.z;
  const dx = tx - m.pos.x, dz = tz - m.pos.z;
  const dist = Math.hypot(dx, dz);
  if (dist < 1e-6) return m.yaw;
  const ux = dx / dist, uz = dz / dist;
  let near: { t: number; lat: number; x: number; z: number; clear: number; pool: boolean } | null = null;
  const pools = area.pools ?? [];
  for (const c of pools.length ? [...area.rocks, ...pools] : area.rocks) {
    const rx = c.x - m.pos.x, rz = c.z - m.pos.z;
    const t = rx * ux + rz * uz;
    if (t <= 0 || t >= dist) continue;
    const lat = rz * ux - rx * uz;
    const clear = c.r + m.def.bodyRadius + 0.6;
    if (Math.abs(lat) >= clear) continue;
    if (!near || t < near.t) near = { t, lat, x: c.x, z: c.z, clear, pool: 'shore' in c };
  }
  // 歩いて上がれない段（登攀の棚・低い岩棚。v0.49.0）: 進む線が段（体の半径だけ広げた四角）を横切り、岩より手前なら、段の角（さらに外）を
  // 1 つか、となり合う 2 つを通る道のうち、どの区間も段にかからず、いちばん短い道の、最初の角へ向かう（角の上で迷わない）
  const e = m.def.bodyRadius + 0.6;
  let detour: { t: number; x: number; z: number } | null = null;
  for (const q of area.platforms) {
    // 段の重なりで上がれる段（訓練場の階段など）は、回り込まない
    if (!isWallStep(area, q, m.pos.y)) continue;
    const t = segmentRectEntry(m.pos.x, m.pos.z, tx, tz, q.minX - e, q.maxX + e, q.minZ - e, q.maxZ + e);
    if (t === null || (near && t * dist >= near.t) || (detour && t * dist >= detour.t)) continue;
    const pad = e + 0.8, h = e * 0.5;
    const clear = (ax: number, az: number, bx: number, bz: number): boolean => segmentRectEntry(ax, az, bx, bz, q.minX - h, q.maxX + h, q.minZ - h, q.maxZ + h) === null;
    const cs = ([[q.minX - pad, q.minZ - pad], [q.maxX + pad, q.minZ - pad], [q.maxX + pad, q.maxZ + pad], [q.minX - pad, q.maxZ + pad]] as const).map(([x, z]) => ({ x, z, ok: ctx.world.inArea(area, x, z, m.def.bodyRadius + 0.2) }));
    let best: { x: number; z: number; cost: number } | null = null;
    for (let k = 0; k < 4; k++) {
      const c = cs[k]!;
      if (!c.ok || !clear(m.pos.x, m.pos.z, c.x, c.z)) continue;
      const to = Math.hypot(c.x - m.pos.x, c.z - m.pos.z);
      if (clear(c.x, c.z, tx, tz)) {
        const cost = to + Math.hypot(tx - c.x, tz - c.z);
        if (!best || cost < best.cost) best = { x: c.x, z: c.z, cost };
      }
      for (const k2 of [(k + 1) % 4, (k + 3) % 4]) {
        const c2 = cs[k2]!;
        if (!c2.ok || !clear(c2.x, c2.z, tx, tz)) continue;
        const cost = to + Math.hypot(c2.x - c.x, c2.z - c.z) + Math.hypot(tx - c2.x, tz - c2.z);
        if (!best || cost < best.cost) best = { x: c.x, z: c.z, cost };
      }
    }
    if (best) detour = { t: t * dist, x: best.x, z: best.z };
  }
  if (detour) return yawOf(detour.x - m.pos.x, detour.z - m.pos.z);
  if (!near) return yawOf(dx, dz);
  const pad = m.def.bodyRadius + 0.2;
  const side = (s: number): { x: number; z: number; ok: boolean } => {
    const x = near!.x - uz * s * (near!.clear + 0.8), z = near!.z + ux * s * (near!.clear + 0.8);
    return { x, z, ok: ctx.world.inArea(area, x, z, pad) && !pools.some((p) => Math.hypot(x - p.x, z - p.z) < p.r + pad) };
  };
  // 岩が進む向きの左にあれば右へ、右にあれば左へ
  let w = side(near.lat >= 0 ? -1 : 1);
  if (!w.ok) {
    const o = side(near.lat >= 0 ? 1 : -1);
    if (o.ok) w = o;
  }
  if (near.pool) {
    // 水場: 選んだ脇の側の、接線の向き。円の中（縁のすぐ外）に居る時は、縁に沿って回る
    const cx = near.x - m.pos.x, cz = near.z - m.pos.z, d = Math.hypot(cx, cz), rho = near.clear + 0.8;
    const turn = (w.x - m.pos.x) * cz - (w.z - m.pos.z) * cx >= 0 ? 1 : -1;
    return yawOf(cx, cz) + turn * (d > rho ? Math.asin(rho / d) : Math.PI / 2);
  }
  return yawOf(w.x - m.pos.x, w.z - m.pos.z);
}

/** 線分 (a → b) が四角に入る所の、線分の上の割合（0〜1。a が中なら 0）。かからなければ null（Liang–Barsky） */
function segmentRectEntry(ax: number, az: number, bx: number, bz: number, x0: number, x1: number, z0: number, z1: number): number | null {
  const dx = bx - ax, dz = bz - az;
  let t0 = 0, t1 = 1;
  const clip = (p: number, q: number): boolean => {
    if (Math.abs(p) < 1e-12) return q >= 0;
    const r = q / p;
    if (p < 0) {
      if (r > t1) return false;
      if (r > t0) t0 = r;
    } else {
      if (r < t0) return false;
      if (r < t1) t1 = r;
    }
    return true;
  };
  if (!clip(-dx, ax - x0) || !clip(dx, x1 - ax) || !clip(-dz, az - z0) || !clip(dz, z1 - az)) return null;
  return t0;
}

/** 気づいていない間、エリアの中をゆっくり歩いては立ち止まる。 */
function wander(m: MonsterState, ctx: SimCtx): void {
  const r = m.roam!;
  const R = ctx.field!.roam;
  if (!r.wander) {
    if (r.idle > 0) {
      r.idle--;
      return;
    }
    const area = ctx.world.areaAt(m.pos.x, m.pos.z);
    const b = area.bounds;
    const inset = Math.min(R.wanderInset, (b.maxX - b.minX) / 3, (b.maxZ - b.minZ) / 3);
    // 自然な形のエリアでは、外周から離れた所を、乱数で選ぶ（四角のエリアは、これまでどおり）
    r.wander = ctx.world.geo(area)
      ? ctx.world.randomPoint(area, ctx.rng, Math.max(m.def.bodyRadius + 2, Math.min(R.wanderInset, 6)))
      : { x: b.minX + inset + ctx.rng.next() * (b.maxX - b.minX - inset * 2), z: b.minZ + inset + ctx.rng.next() * (b.maxZ - b.minZ - inset * 2) };
  }
  const dx = r.wander.x - m.pos.x, dz = r.wander.z - m.pos.z;
  const want = headingTo(m, r.wander.x, r.wander.z, ctx);
  m.yaw = turnToward(m.yaw, want, (m.def.turnDegPerSec * 0.6 * DEG) / 60);
  let moved = 0;
  if (Math.abs(angleDiff(m.yaw, want)) < 50 * DEG) {
    const step = ((m.def.moveSpeed ?? 3) * R.wanderSpeedScale) / 60;
    const f = forwardOf(m.yaw);
    const x0 = m.pos.x, z0 = m.pos.z;
    ctx.world.move(m.pos, m.def.bodyRadius, f.x * step, f.z * step);
    moved = Math.hypot(m.pos.x - x0, m.pos.z - z0);
    // 高い段などに当たって進めないなら、そこで立ち止まる
    if (moved < step * 0.3) r.wander = null;
  }
  if (r.wander && Math.hypot(dx, dz) <= m.def.bodyRadius + 1.5) r.wander = null;
  if (!r.wander) {
    const [lo, hi] = R.wanderIdleTicks;
    r.idle = lo + ctx.rng.int(hi - lo + 1);
  }
}

/** 巣の寝床（エリアの中央）へ、弱った足取りで歩く。着いたら true。 */
function walkToBed(m: MonsterState, ctx: SimCtx): boolean {
  const bed = ctx.world.centerOf(ctx.world.areaAt(m.pos.x, m.pos.z));
  const bx = bed.x, bz = bed.z;
  if (Math.hypot(bx - m.pos.x, bz - m.pos.z) <= m.def.bodyRadius + 1) return true;
  const want = headingTo(m, bx, bz, ctx);
  m.yaw = turnToward(m.yaw, want, (m.def.turnDegPerSec * DEG) / 60);
  if (Math.abs(angleDiff(m.yaw, want)) < 70 * DEG) {
    const step = ((m.def.moveSpeed ?? 3) * ctx.field!.roam.limpSpeedScale) / 60;
    const f = forwardOf(m.yaw);
    ctx.world.move(m.pos, m.def.bodyRadius, f.x * step, f.z * step);
  }
  return false;
}

/**
 * 移動と休息を 1 tick 進める。true を返した tick は、モンスターはほかのこと（気づく・向く・技を選ぶ）をしない。
 * 技の途中で立ち去り始めることは無い（いまの技が終わってから歩き出す）。
 */
export function stepRoam(m: MonsterState, playerHere: boolean, ctx: SimCtx): boolean {
  const field = ctx.field;
  const r = m.roam;
  if (!field || !r) return false;
  const R = field.roam;
  const route = field.routes[m.def.id]!;
  // 段を降りたら、地面の高さへ戻す
  m.pos.y = ctx.world.groundHeight(m.pos.x, m.pos.z);
  // 気づいた相手が別のエリアへ行ったまま戻らなければ、見失う（戻ってきた時に、また気づく所から始まる）
  if (m.aware && !playerHere) {
    if (++r.lost >= R.loseSightTicks && !m.action) {
      m.aware = false;
      r.lost = 0;
      ctx.emit({ type: 'monster_lost', target: m.id });
    }
  } else r.lost = 0;

  if (r.state === 'sleep') {
    r.ticks--;
    const cap = Math.round(m.def.hp * R.sleepHealCap);
    if (m.hp < cap && r.ticks % 60 === 0) m.hp = Math.min(cap, m.hp + Math.max(1, Math.round(m.def.hp * R.sleepHealPerSec)));
    if (r.ticks <= 0) wakeMonster(m, ctx, false);
    return true;
  }

  const weak = m.hp <= m.def.hp * R.limpHpRatio;
  if (r.state === 'stay') {
    if (weak && !r.limping) {
      // 弱ったら、巣へ向かう。巣に居るなら、寝床へ歩いて眠る
      r.limping = true;
      r.ticks = Math.min(r.ticks, 180);
    }
    // 弱って巣に居る（v0.41.0。#19 の M05）: 気づいている相手が居る間は眠らずに戦う（相手が別のエリアへ行って見失えば、寝床へ向かう）。
    // 相手が居なければ、寝床（巣の中央）まで歩き、着いたら眠る。v0.40.0 までは、戦っている最中でも、時間が過ぎるとその場で眠った
    if (r.limping && r.areaId === route.nest) {
      if (m.aware || m.action) return false;
      if (!walkToBed(m, ctx)) return true;
      r.state = 'sleep';
      r.ticks = R.sleepTicks;
      m.asleep = true;
      m.aware = false;
      ctx.emit({ type: 'monster_sleep', target: m.id, areaId: r.areaId });
      return true;
    }
    if (r.ticks > 0) {
      r.ticks--;
      if (!m.aware && !m.action) wander(m, ctx);
      if (r.ticks > 0) return false;
    }
    if (m.action) return false;
    let dest = route.nest;
    if (!r.limping) {
      // 目当てのエリアに着いていたら、次のエリアへ。途中のエリアなら、そのまま目当てへ向かう
      if (r.areaId === route.roam[r.routeIndex]) r.routeIndex = (r.routeIndex + 1) % route.roam.length;
      dest = route.roam[r.routeIndex]!;
    }
    const via = nextHop(field, r.areaId, dest);
    if (!via) {
      r.ticks = 600;
      return false;
    }
    // 離れる前の牽制（v0.43.0。#19 の M05。D-135）: 戦っている相手が同じエリアに居れば、1 度だけ、その種の威嚇（<id>.threat）を見せてから走り出す。
    // 牽制の後は必ず出る（牽制を繰り返して、いつまでも退かない、にしない）。走る速さはこれまでどおり（追いつかれない）
    const feint = `${m.def.id}.threat`;
    if (playerHere && m.aware && !r.feinted && ctx.content.actions.has(feint)) {
      r.feinted = true;
      m.stall = 0;
      m.action = newRun(ctx.content.actions.get(feint)!, ctx.newInstanceId(), m.yaw);
      ctx.emit({ type: 'action_start', actor: m.id, actionId: feint, instanceId: m.action.instanceId });
      ctx.emit({ type: 'monster_feint', target: m.id, actionId: feint });
      return false;
    }
    r.state = 'leave';
    r.via = via;
    r.wander = null;
    r.ticks = 0;
    ctx.emit({ type: 'monster_leave', target: m.id, from: r.areaId, to: via.to });
  }

  // leave: 出口へ歩く
  if (m.action) return false;
  const via = r.via!;
  const dx = via.x - m.pos.x, dz = via.z - m.pos.z;
  if (Math.hypot(dx, dz) <= m.def.bodyRadius + 2.5 || ++r.ticks >= LEAVE_TIMEOUT_TICKS) {
    const a = via.arriveLarge ?? via.arrive;
    m.pos = { x: a.x, y: 0, z: a.z };
    m.prevPos = { ...m.pos };
    m.yaw = a.yaw;
    m.prevYaw = a.yaw;
    m.aware = false;
    m.cooldown = 0;
    r.lost = 0;
    r.idle = 60 + ctx.rng.int(120);
    r.areaId = via.to;
    r.via = null;
    r.state = 'stay';
    r.feinted = false;
    const [lo, hi] = R.stayTicks;
    // 目当てのエリアに着いたら、しばらく居る。途中のエリアは、少し立ち止まって通り抜ける
    // （弱って巣に着いたら、寝床まで歩いて眠る。気づいて戦いになった時は、相手を見失うまで眠らない。v0.41.0）
    if (r.limping) r.ticks = r.areaId === route.nest ? 1500 : 60;
    else r.ticks = r.areaId === route.roam[r.routeIndex] ? lo + ctx.rng.int(hi - lo + 1) : 90;
    ctx.emit({ type: 'monster_move', target: m.id, areaId: r.areaId });
    return true;
  }
  // 出ていく時は、狩人が走っても追いつけない速さで（v0.20.0。出ていく間は攻撃してこないので、追いつかれると一方的に斬られる）。
  // 向きを変えるのも速く、少し曲がりながら走り出す
  const want = headingTo(m, via.x, via.z, ctx);
  m.yaw = turnToward(m.yaw, want, (m.def.turnDegPerSec * R.leaveTurnScale * DEG) / 60);
  // 大きく向きを変える間も止まらず、弧を描いて走り出す（その場で向きを変えている間に、追いつかれないように）
  const k = Math.abs(angleDiff(m.yaw, want)) < 100 * DEG ? 1 : 0.6;
  const step = ((r.limping ? R.limpLeaveSpeed : R.leaveSpeed) * k) / 60;
  const f = forwardOf(m.yaw);
  ctx.world.move(m.pos, m.def.bodyRadius, f.x * step, f.z * step);
  return true;
}
