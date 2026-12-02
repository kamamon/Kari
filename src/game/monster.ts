// モンスターの状態と行動選択（訓練標的とガルドロスで共通）。
// 技は開始時に一度だけ抽選し、攻撃中に毎 tick 選び直さない。旋回は turning.untilTick まで。
// 本体 HP・部位の耐久・切断の蓄積・怯みの蓄積・怒りは、それぞれ別の値として持つ。
import { followShape, staggerFollowTick } from './follow';
import { DEG, angleDiff, forwardOf, fromArr, toWorld, turnToward, v3, yawOf, type V3 } from '../core/math';
import type { SeededRng } from '../core/seededRng';
import type { ActionDef, DamageType, MonsterAiChoice, MonsterDef, PoolDef } from '../data/schemas';
import { newRun, type ActionRun } from './action';
import { activeControl, ailmentRules, clearAilments, freshAilments, stepAilments, type MonsterAilments } from './ailment';
import { shapeToWorld, type WorldShape } from './combat';
import { stepHerdMember, type HerdMember } from './herd';
import type { PlayerState, SimCtx } from './player';
import { headingTo, stepFlightGuard, stepRoam, wakeMonster, type RoamState } from './roam';
import { sampleCurve } from './tracks';

/** 壊すと出さなくなる技 → 部位（v0.124.0。tools/beast6/species/*.py の locks と同じ。tests/beast6.test.ts が照合する） */
export const BREAK_LOCKS: Readonly<Record<string, string>> = {
  'monster.lamelzard.discharge': 'mantle', // 鱗の外套を壊すと、外套の放電を出さない
  'monster.lamelzard.fan_slam': 'fan', // 尾扇を壊すと、尾扇の叩きつけを出さない
  'monster.organos.resonance': 'crest', // 頭の管を壊すと、共鳴の大轟きを出さない
  'monster.organos.blast_triple': 'sac', // 喉袋を壊すと、轟きの三連を出さない
};

export type StaggerKind = 'break' | 'flinch' | 'topple' | 'sever';

export interface MonsterPartState {
  durability: number;
  broken: boolean;
  severed: boolean;
  severAcc: number;
  flinchAcc: number;
  flinchThreshold: number;
}

export interface MonsterState {
  spinegale?: { stamina: number; remaining: number; max: number; restTicks: number; rank: number };
  frostald?: { charge:number; capacity:number; rank:number };
  venolka?: { charge:number; capacity:number; rank:number };
  /** ボルガムの帯電（v0.86.0。雷の技で減り、少なくなると溜め直す。背の結晶を壊すと上限が下がる）。 */
  borgam?: { charge:number; capacity:number; rank:number };
  /**
   * アルヴォーダの貯水（v0.89.0。docs/spec.md の 37 章）。charge = いまの水、retry = 次に潜れるまでの tick、seek = 岸へ向かっている tick、
   * limit = いまの給水で、岸へ向かってよい tick（v0.93.0。歩き出した時の岸までの遠さで決める。向かっていない間は 0）
   */
  alvoda?: { charge: number; capacity: number; retry: number; seek: number; limit: number };
  /** フィールドでの移動と休息（フィールドでなければ null） */
  roam: RoamState | null;
  /** 巣で眠っている（攻撃されると起きる） */
  asleep: boolean;
  /** 群れの 1 頭（幼体。v0.18.0）。群れで暮らさなければ null */
  herd: HerdMember | null;
  id: string;
  def: MonsterDef;
  pos: V3;
  prevPos: V3;
  yaw: number;
  prevYaw: number;
  hp: number;
  parts: MonsterPartState[];
  action: ActionRun | null;
  attackEval: { run: ActionRun; t: number } | null;
  cooldown: number;
  moveCooldowns: Record<string, number>;
  staggerTicks: number;
  staggerTotal: number;
  staggerKind: StaggerKind | null;
  /** 怯みから立ち直った直後は、次の怯みを受け付けない */
  flinchImmune: number;
  hitstop: number;
  dead: boolean;
  deadTicks: number;
  aiEnabled: boolean;
  /** プレイヤーに気付いているか（発見前は動かない） */
  aware: boolean;
  enraged: boolean;
  enragedTicks: number;
  rageAcc: number;
  pendingRoar: boolean;
  lastActionId: string | null;
  spawn: { x: number; z: number; yaw: number };
  /** 罠にかかっている残り時間。この間は動けない（攻撃は受ける）。 */
  trapTicks: number;
  /** 罠にかかった回数（2 回目からは止まる時間が短くなる） */
  trapCount: number;
  /** たまっている鎮静玉の数と、効き目が消えるまでの時間 */
  tranq: number;
  tranqTicks: number;
  /** 捕獲された（終端。以後は動かず、ダメージも受けない） */
  captured: boolean;
  /** 状態異常（v0.33.0。毒・麻痺・睡眠・気絶のためた量と、効いている残り。src/game/ailment.ts） */
  ailments: MonsterAilments;
  /** 突進の制動（v0.41.0）: 前へ進めなかった tick が続いた数（技を始めるたびに 0） */
  stall: number;
  /** 目印（v0.42.0。標識玉）の残り tick。0 なら印は無い */
  markTicks: number;
  /** 最後に狩人が見たエリア（同じエリアに居た時。フィールドの大型だけ。見ていなければ null） */
  seenAreaId: string | null;
}

/** 弱っているか（体力が捕獲できる割合以下）。見た目の合図と捕獲の条件が同じ値を使う。 */
export function isWeak(m: MonsterState): boolean {
  const c = m.def.capture;
  return !!c && !m.dead && m.hp <= m.def.hp * c.hpRatio;
}

const IMMUNE_AFTER_STAGGER = 90;

function freshParts(def: MonsterDef): MonsterPartState[] {
  return def.parts.map((p) => ({
    durability: p.breakDurability ?? 0,
    broken: false,
    severed: false,
    severAcc: 0,
    flinchAcc: 0,
    flinchThreshold: p.flinch?.threshold ?? 0,
  }));
}

export function createMonster(def: MonsterDef, spawn: { x: number; z: number; yaw: number }, id: string): MonsterState {
  const pos = v3(spawn.x, 0, spawn.z);
  return {
    id,
    def,
    ...(def.id === 'monster.frostald' ? { frostald: frostaldState(def.frostaldRank ?? 1) } : {}),
    ...(def.id === 'monster.venolka' ? { venolka: venolkaState(def.venolkaRank ?? 1) } : {}),
    ...(def.id === 'monster.borgam' ? { borgam: borgamState(def.borgamRank ?? 1) } : {}),
    ...(def.id === 'monster.alvoda' ? { alvoda: { charge: AV_FULL, capacity: AV_FULL, retry: 0, seek: 0, limit: 0 } } : {}),
    ...(isSpinegaleKind(def.id) ? { spinegale: spinegaleState(def.spinegaleRank ?? 1) } : {}),
    pos,
    prevPos: { ...pos },
    yaw: spawn.yaw,
    prevYaw: spawn.yaw,
    hp: def.hp,
    parts: freshParts(def),
    action: null,
    attackEval: null,
    cooldown: def.ai.cooldownTicks[0],
    moveCooldowns: {},
    staggerTicks: 0,
    staggerTotal: 0,
    staggerKind: null,
    flinchImmune: 0,
    hitstop: 0,
    dead: false,
    deadTicks: 0,
    aiEnabled: true,
    aware: !def.discover,
    enraged: false,
    enragedTicks: 0,
    rageAcc: 0,
    pendingRoar: false,
    lastActionId: null,
    trapTicks: 0,
    trapCount: 0,
    tranq: 0,
    tranqTicks: 0,
    captured: false,
    roam: null,
    asleep: false,
    herd: null,
    spawn,
    ailments: freshAilments(),
    stall: 0,
    markTicks: 0,
    seenAreaId: null,
  };
}

export function resetMonster(m: MonsterState): void {
  const fresh = createMonster(m.def, m.spawn, m.id);
  fresh.aiEnabled = m.aiEnabled;
  fresh.herd = m.herd;
  Object.assign(m, fresh);
}

/** 砂に潜っているか（v0.88.0）: 潜る技（技データの burrow）の、from〜to の tick の間。技が途切れれば（怯み・討伐・捕獲）、すぐ地上の扱いへ戻る */
export function monsterSubmerged(m: MonsterState): boolean {
  const b = m.action?.def.burrow;
  return !!b && !b.exposed && !m.dead && m.action!.tick >= b.from && m.action!.tick < b.to;
}

/**
 * 砂に体を沈めて休んでいるか（v0.107.0。D-216）: 技データの buried の from〜to の間。返すのは、その区間の定め（出ている部位・押し合いの円）。
 * 技が途切れれば（怯み・討伐・捕獲）、すぐ地上の扱いへ戻る
 */
export function monsterBuried(m: MonsterState): NonNullable<ActionDef['buried']> | null {
  const b = m.action?.def.buried;
  return b && !m.dead && m.action!.tick >= b.from && m.action!.tick < b.to ? b : null;
}

/** 砂・水の中に居るか（潜っている・砂に沈めて休んでいる）: 罠・鎮静玉・捕獲が効かず、体の下の影を出さない（v0.107.0） */
export function monsterInGround(m: MonsterState): boolean {
  return monsterSubmerged(m) || monsterBuried(m) !== null;
}

/**
 * 長く潜っているか（v0.89.0）: 潜っている区間が 2 秒（120 tick）以上の技（アルヴォーダの潜水 = 4.8 秒）の、潜っている間。
 * ロックオンは、この間だけ外れる。短い潜行（デルヴァスの砂中突進 = 0.7 秒）では外さない（出てくるたびに、ロックし直させない）
 */
export function monsterHidden(m: MonsterState): boolean {
  const b = m.action?.def.burrow;
  return !!b && b.to - b.from >= 120 && monsterSubmerged(m);
}

/** 部位の当たり形状（ワールド座標）。並び順が「同時接触の固定優先順」になる。切断済みの部位は短い形状へ替わる。 */
export function monsterShapes(m: MonsterState): WorldShape[] {
  const out: WorldShape[] = [];
  // 砂に潜っている間（技データの burrow）は、攻撃を受ける形が無い
  if (monsterSubmerged(m)) return out;
  // 部位の追従（v0.25.0。src/game/follow.ts）: 技の間と、眠っている間は、表のとおりに形を動かす。
  // v0.36.0（#12 の M3）: 転倒・怯み（部位破壊・切断を含む）・気絶の間も、戦闘の状態（経過・残りの tick）から引く。切断の後は、残った形の表
  const fol = m.def.follow;
  let grid: (Int16Array | null)[][] | null = null;
  let tick = 0, dur = 1;
  if (fol && !m.dead) {
    const st = fol.states;
    if (m.action) {
      grid = fol.actions.get(m.action.def.actionId) ?? null;
      tick = m.action.tick;
      dur = m.action.def.durationTicks;
    } else if (m.staggerTicks > 0 && m.staggerKind) {
      const s = m.staggerKind === 'topple' ? st.topple : st.flinch;
      if (s) {
        grid = s.grid;
        dur = s.ticks;
        tick = staggerFollowTick(m.staggerTotal - m.staggerTicks, m.staggerTotal, s.ticks);
      }
    } else if ((m.asleep || m.captured || m.ailments.ticks.sleep > 0) && fol.sleep) grid = fol.sleep;
    else if (m.ailments.ticks.stun > 0 && st.stun) {
      grid = st.stun.grid;
      dur = st.stun.ticks;
      tick = m.ailments.ticks.stun % st.stun.ticks;
    }
  }
  // 砂に沈めて休んでいる間（技データの buried）は、砂から出ている部位（背殻）だけが攻撃を受ける
  const buried = monsterBuried(m);
  m.def.parts.forEach((part, i) => {
    if (buried && !buried.parts.includes(part.id)) return;
    const severed = m.parts[i]!.severed && part.sever;
    const shapes = severed ? part.sever!.shapesAfter : part.shapes;
    shapes.forEach((s, j) => {
      const d = grid ? grid[i]?.[severed ? part.shapes.length + j : j] : null;
      out.push(shapeToWorld(d ? followShape(s, d, tick, dur, fol!.step) : s, i, m.pos, m.yaw));
    });
  });
  return out;
}

/** プレイヤーが通り抜けられない円（ワールド座標）。 */
export function monsterBlockers(m: MonsterState): { x: number; z: number; r: number }[] {
  // 飛んでいる間（地面から 2.5m より上。v0.111.0）は、押し合わない（下をくぐれる）
  if ((m.roam?.fly?.h ?? 0) > 2.5) return [];
  // 砂に潜っている間は、押し合わない（上を歩ける）
  if (monsterSubmerged(m)) return [];
  // 砂に沈めて休んでいる間は、砂から出ている背の分だけ
  const list = monsterBuried(m)?.collision ?? (monsterBuried(m) ? [] : m.def.collision ?? [{ z: 0, r: m.def.bodyRadius }]);
  const f = forwardOf(m.yaw);
  return list.map((c) => ({ x: m.pos.x + f.x * c.z, z: m.pos.z + f.z * c.z, r: c.r }));
}

const isSevered = (m: MonsterState, partId: string): boolean => {
  const i = m.def.parts.findIndex((p) => p.id === partId);
  return i >= 0 && m.parts[i]!.severed;
};

function clearAhead(m: MonsterState, dist: number, ctx: SimCtx): boolean {
  const area = ctx.world.areaAt(m.pos.x, m.pos.z);
  const f = forwardOf(m.yaw);
  const x = m.pos.x + f.x * dist;
  const z = m.pos.z + f.z * dist;
  const r = m.def.bodyRadius;
  // 深い水場（v0.89.0）: 行き先までの線が、水場にかからない
  for (const p of area.pools ?? []) {
    const u = Math.max(0, Math.min(1, ((p.x - m.pos.x) * f.x + (p.z - m.pos.z) * f.z) / Math.max(dist, 1e-6)));
    if (Math.hypot(m.pos.x + f.x * dist * u - p.x, m.pos.z + f.z * dist * u - p.z) < p.r + r) return false;
  }
  // 自然な形のエリア: 行き先が、外周から体の半径より内側で、そこまでの間も外周に遮られない
  const g = ctx.world.geo(area);
  if (g) return g.shape.signedDistance(x, z) > r && g.shape.clear(m.pos.x, m.pos.z, x, z, r * 0.8);
  const b = area.bounds;
  return x > b.minX + r && x < b.maxX - r && z > b.minZ + r && z < b.maxZ - r;
}

/** その個体の乱数。群れの幼体は、群れの乱数を使う（シミュレーションの乱数の並びを変えない） */
const rngOf = (m: MonsterState, ctx: SimCtx): SeededRng => m.herd?.group.rng ?? ctx.rng;

function chooseAction(m: MonsterState, player: PlayerState, ctx: SimCtx): MonsterAiChoice | null {
  const dx = player.pos.x - m.pos.x;
  const dz = player.pos.z - m.pos.z;
  const dist = Math.hypot(dx, dz);
  // rel > 0 ならプレイヤーはモンスターの左側（+X 側）
  const rel = angleDiff(m.yaw, yawOf(dx, dz)) / DEG;
  const ang = Math.abs(rel);
  let cands = m.def.ai.choices.filter(
    (c) =>
      (!m.frostald || (m.frostald.charge >= frostCost(c.actionId) && (m.frostald.rank > 1 || !c.actionId.includes('.ice_sweep_')) && (m.frostald.rank > 2 || !c.actionId.endsWith('.ice_burst')))) &&
      (!m.venolka || venolkaCan(m,c.actionId)) &&
      (!m.borgam || borgamCan(m, c.actionId)) &&
      (!m.alvoda || alvodaCan(m, c.actionId)) &&
      burrowOk(m, c.actionId, ctx) &&
      (!m.spinegale || m.spinegale.rank >= 2 || !c.actionId.endsWith('.triple_dash')) &&
      dist >= c.minDist &&
      dist <= c.maxDist &&
      ang <= c.maxAngleDeg &&
      ang >= (c.minAngleDeg ?? 0) &&
      (!c.side || (c.side === 'left' ? rel > 0 : rel <= 0)) &&
      !(m.moveCooldowns[c.actionId]! > 0) &&
      // 石鎧獣グラバンツ: 石角を壊すと、角の技（突き上げ・薙ぎ払い）を出さない（v0.106.0。ChatGPT の #62 の決まり）
      !(m.def.id === 'monster.gravants' && c.actionId.includes('.horn_') && borgamBroken(m, 'horn')) &&
      // 氷鬚獣ナルヴァーグ: 尾びれを壊すと、尾びれの叩きつけを出さない（v0.113.0）
      !(m.def.id === 'monster.narvarg' && c.actionId.endsWith('.fluke_slam') && borgamBroken(m, 'fluke')) &&
      // ★6 の雷套竜・轟管獣（v0.124.0）: 壊した部位の技を出さない（BREAK_LOCKS。tools/beast6/species の locks と同じ）
      !(BREAK_LOCKS[c.actionId] && borgamBroken(m, BREAK_LOCKS[c.actionId]!)) &&
      (!c.clearAhead || clearAhead(m, c.clearAhead, ctx)),
  );
  if (cands.length === 0) return null;
  if (cands.length > 1) {
    const others = cands.filter((c) => c.actionId !== m.lastActionId);
    if (others.length > 0) cands = others;
  }
  const total = cands.reduce((s, c) => s + c.weight, 0);
  let r = rngOf(m, ctx).next() * total;
  for (const c of cands) {
    r -= c.weight;
    if (r <= 0) return c;
  }
  return cands[cands.length - 1]!;
}

// スパインゲイル専用。描画ではなく60Hzの戦闘状態として持つ。
const SG_COST: Record<string, number> = {"bite":6,"double_bite":12,"dash":20,"pounce":22,"jump_kick":18,"tail_sweep_l":12,"tail_sweep_r":12,"turn_bite":10,"side_strike_l":12,"side_strike_r":12,"triple_dash":30,"pack_call":8,"tail_sweep_l_short":12,"tail_sweep_r_short":12};
function spinegaleState(rank: number) {
  const i = Math.max(0, Math.min(2, rank - 1));
  const max = [100,120,140][i]!;
  return { stamina: max, remaining: 0, max, restTicks: [600,540,480][i]!, rank: i+1 };
}
function sgFatigueAction(id: string | undefined): boolean { return !!id && SPINEGALE_KINDS.some((k) => id.startsWith(`${k}.fatigue_`)); }
/** スパインゲイルと、その亜種（v0.108.0。霜棘竜リムゲイル）: 同じ専用のスタミナと息切れ。技の id は「種の id.技」 */
export const SPINEGALE_KINDS = ['monster.spinegale', 'monster.rimegale'] as const;
export function isSpinegaleKind(id: string): boolean { return (SPINEGALE_KINDS as readonly string[]).includes(id); }
const FA_PREFIX='monster.frostald.';
const FA_COST:Record<string,number>={ice_breath:30,ice_sweep_l:35,ice_sweep_r:35,ice_burst:45,slide:8};
function frostCost(id:string):number { return FA_COST[id.slice(FA_PREFIX.length)]??0; }
function frostaldState(rank:number) { const i=Math.max(0,Math.min(2,rank-1));const capacity=[100,120,140][i]!;return {charge:capacity,capacity,rank:i+1}; }
function maneBroken(m:MonsterState):boolean { const i=m.def.parts.findIndex(p=>p.id==='mane');return i>=0 && !!m.parts[i]?.broken; }
const VN_PREFIX='monster.venolka.';
const VN_COST:Record<string,number>={poison_spit:26,poison_fan:39,poison_cloud:45,poison_tail_l:12,poison_tail_r:12};
function venomCost(id:string):number{return VN_COST[id.slice(VN_PREFIX.length)]??0;}
function venolkaState(rank:number){const i=Math.max(0,Math.min(2,rank-1));const capacity=[100,120,140][i]!;return {charge:capacity,capacity,rank:i+1};}
export function venolkaBroken(m:MonsterState,id:string):boolean {const i=m.def.parts.findIndex(p=>p.id===id);return i>=0&&!!m.parts[i]?.broken;}
export function venolkaCan(m:MonsterState,id:string):boolean{
  const v=m.venolka;if(!v)return true;
  const n=id.slice(VN_PREFIX.length);
  if(v.charge<venomCost(id))return false;
  if(n==='poison_fan'&&v.rank<2||n==='poison_cloud'&&v.rank<3)return false;
  if(n==='glide'&&(venolkaBroken(m,'wing_l')||venolkaBroken(m,'wing_r')))return false;
  if(n.startsWith('poison_tail_')&&venolkaBroken(m,'tail'))return false;
  return true;
}
// ---- 砂に潜る技（v0.88.0。デルヴァス。docs/spec.md の 36 章）
/**
 * 潜る技（技データの burrow）を選べるか: 砂地（モンスターのデータの burrowGrounds = フィールドの id・「フィールドの id/エリアの id」・1 つの狩場の地図の id）で、掘爪（部位 claw_l・claw_r）が残っている。
 * 片方の掘爪を壊すと、長く潜って進む技（移動が 4m より長い = 砂中突進）が出ない。両方壊すと、潜る技は出ない。潜らない技は、いつでも選べる。
 */
export function burrowOk(m: MonsterState, actionId: string, ctx: SimCtx): boolean {
  const def = ctx.content.actions.get(actionId);
  if (!def?.burrow) return true;
  const grounds = m.def.burrowGrounds ?? [];
  const field = ctx.field;
  // 居るエリア: 大型は巡り方のエリア（sim の monsterArea と同じ）。無ければ、立っている所
  const at = field ? ctx.world.areaAt(m.pos.x, m.pos.z) : null;
  const areaId = field ? m.roam?.areaId ?? field.areas.find((a) => a === at)?.id ?? '' : '';
  const sand = field ? grounds.includes(field.id) || grounds.includes(`${field.id}/${areaId}`) : grounds.includes(ctx.world.map.id);
  if (!sand) return false;
  const broken = ['claw_l', 'claw_r'].filter((id) => { const i = m.def.parts.findIndex((p) => p.id === id); return i >= 0 && !!m.parts[i]?.broken; }).length;
  if (broken >= 2) return false;
  if (broken === 1) {
    const keys = def.rootMotion.curveId ? ctx.content.curves.get(def.rootMotion.curveId)?.keys : undefined;
    if (keys && Math.abs(keys[keys.length - 1]![1]) > 4) return false;
  }
  return true;
}

// ---- ボルガムの帯電（v0.86.0。docs/spec.md の 35 章。値は Kari の仮の値）
const BG_PREFIX = 'monster.borgam.';
/** 雷の技が使う帯電の量 */
const BG_COST: Record<string, number> = { thunder_burst: 45, thunder_slam: 34, shock_l: 22, shock_r: 22 };
/** これより少なくなると、技の合間に溜め直す */
const BG_LOW = 22;
function boltCost(id: string): number { return BG_COST[id.slice(BG_PREFIX.length)] ?? 0; }
function borgamState(rank: number) { const i = Math.max(0, Math.min(2, rank - 1)); const capacity = [100, 120, 140][i]!; return { charge: capacity, capacity, rank: i + 1 }; }
export function borgamBroken(m: MonsterState, id: string): boolean { const i = m.def.parts.findIndex((p) => p.id === id); return i >= 0 && !!m.parts[i]?.broken; }
/** その技を選べるか: 帯電が足りる・級で増える技（雷の叩きつけは中級から、二連の叩きつけは上級から）・腕の結晶を壊された側の地走りは出ない */
export function borgamCan(m: MonsterState, id: string): boolean {
  const b = m.borgam;
  if (!b) return true;
  const n = id.slice(BG_PREFIX.length);
  if (b.charge < boltCost(id)) return false;
  if ((n === 'thunder_slam' && b.rank < 2) || (n === 'double_slam' && b.rank < 3)) return false;
  if ((n === 'shock_l' && borgamBroken(m, 'arm_l')) || (n === 'shock_r' && borgamBroken(m, 'arm_r'))) return false;
  return true;
}
// ---- アルヴォーダの貯水と、水場へ潜る給水（v0.89.0。docs/spec.md の 37 章。量と tick は、ChatGPT の Pull Request #60 の案）
const AV_PREFIX = 'monster.alvoda.';
const AV_FULL = 100;
/** 貯水嚢を壊した後の上限 */
const AV_BROKEN = 55;
/** 水の技が使う水の量 */
const AV_COST: Record<string, number> = { water_jet: 30, water_sweep_l: 38, water_sweep_r: 38, water_burst: 45, back_splash: 15 };
/** これより少なくなると、同じエリアの水場へ給水に行く */
const AV_LOW = 25;
/**
 * 潜って給水する技（dive_refill。420 tick）の区切り: 岸で構える [0, enter)・水の中 [enter, shore)（深い所を回るのは [deep, rise)）・
 * 岸へ上がった後の隙 [shore, 420)。水の中に居る区間は、技データの burrow（= 当たらない・押し合わない。monsterSubmerged）と同じ。
 * retry = 上がってから次に潜れるまで、seekLimit = 岸へ向かってよい長さの余裕（向き直りと、水場を回る分。歩く分は、岸までの遠さから足す = seekTicks）。
 * 届かなければ retryBlocked の間あきらめる
 */
export const AV_DIVE = { enter: 30, deep: 120, rise: 246, shore: 318, retry: 1200, seekLimit: 360, retryBlocked: 600 } as const;
/** 岸へ歩く速さ（m/tick） */
const AV_WALK = 4.8 / 60;
/**
 * 岸まで dist（m）の所から歩き出す時に、向かってよい長さ（tick。v0.93.0）: 歩く分（岸までの遠さ + 水場の半径 = 回り込む分）と、seekLimit の余裕。
 * v0.92.0 までは、どこからでも seekLimit（6 秒 = 28.8m）だったので、広いエリアの遠い所からは、着く前にあきらめていた
 */
export const seekTicks = (pool: PoolDef, dist: number): number => AV_DIVE.seekLimit + Math.ceil((dist + pool.r) / AV_WALK);
const avCost = (id: string): number => AV_COST[id.slice(AV_PREFIX.length)] ?? 0;
/** いま居るエリアの深い水場（無ければ null）。潜っている間も、同じエリアの中 */
export function poolOf(m: MonsterState, ctx: SimCtx): PoolDef | null {
  return ctx.world.areaAt(m.pos.x, m.pos.z).pools?.[0] ?? null;
}
/** その技を出せるか: 水が足りる。背鰭を壊すと水流の薙ぎが、尾鰭を壊すと後ろへの飛沫が出ない */
export function alvodaCan(m: MonsterState, id: string): boolean {
  const av = m.alvoda;
  if (!av || !id.startsWith(AV_PREFIX)) return true;
  const n = id.slice(AV_PREFIX.length);
  if (av.charge < (AV_COST[n] ?? 0)) return false;
  if (n.startsWith('water_sweep_') && borgamBroken(m, 'fin')) return false;
  if (n === 'back_splash' && borgamBroken(m, 'tail')) return false;
  return true;
}
const ease01 = (v: number): number => { const u = Math.max(0, Math.min(1, v)); return u * u * (3 - 2 * u); };
/**
 * 潜っている間の位置と向き（技の tick から決まる。乱数を使わない）: 岸 → 水場の真ん中 → 深い所をひと回り → 同じ岸。
 * 入る時は水場を向き、上がる時は岸の外（来た方）を向く
 */
export function divePosition(pool: PoolDef, t: number): { x: number; z: number; yaw: number } {
  const s = pool.shore, D = AV_DIVE;
  const L = Math.hypot(pool.x - s.x, pool.z - s.z) || 1;
  // 岸から水場の真ん中への向き（in）と、その右手（side）
  const ix = (pool.x - s.x) / L, iz = (pool.z - s.z) / L, sx = iz, sz = -ix;
  const yawIn = yawOf(ix, iz), yawOut = yawIn + Math.PI;
  if (t < D.enter) return { x: s.x, z: s.z, yaw: yawIn };
  if (t < D.deep) { const u = ease01((t - D.enter) / (D.deep - D.enter)); return { x: s.x + (pool.x - s.x) * u, z: s.z + (pool.z - s.z) * u, yaw: yawIn }; }
  if (t < D.rise) {
    const u = (t - D.deep) / (D.rise - D.deep), a = u * 2 * Math.PI;
    const side = 2.1 * Math.sin(a), back = 1.1 * (1 - Math.cos(a));
    return { x: pool.x + sx * side - ix * back, z: pool.z + sz * side - iz * back, yaw: yawIn + Math.PI * ease01(u) };
  }
  if (t < D.shore) { const u = ease01((t - D.rise) / (D.shore - D.rise)); return { x: pool.x + (s.x - pool.x) * u, z: pool.z + (s.z - pool.z) * u, yaw: yawOut }; }
  return { x: s.x, z: s.z, yaw: yawOut };
}
/**
 * 水が少ない時に、同じエリアの水場の岸へ歩き、着いたら潜る。歩いている間は true（ほかの技を選ばない）。
 * 向きは、巡る時と同じ headingTo（v0.93.0）: 途中の岩・上がれない段は脇を回り、水場をはさんだ向こう側からは、水場の円の接線の向きへ回り込む。
 * v0.92.0 までは、水場の回り方だけを自分で決めて、まっすぐ歩いていた（途中の岩に当たると、回り方が入れ替わり続けて、着けない所があった）。
 * 歩き出した時に決めた長さ（seekTicks。岸までの遠さで決まる）の間に着けなければ、retryBlocked の間あきらめて、地上の技で戦う
 * （給水へ行こうとし続けて、動けなくならない）
 */
function seekWater(m: MonsterState, ctx: SimCtx): boolean {
  const av = m.alvoda!;
  const pool = av.charge < AV_LOW && av.retry === 0 ? poolOf(m, ctx) : null;
  if (!pool) { av.seek = 0; av.limit = 0; return false; }
  const s = pool.shore, dist = Math.hypot(s.x - m.pos.x, s.z - m.pos.z);
  if (av.seek === 0) av.limit = seekTicks(pool, dist);
  if (++av.seek > av.limit) { av.seek = 0; av.limit = 0; av.retry = AV_DIVE.retryBlocked; return false; }
  if (dist > 0.18) {
    const heading = headingTo(m, s.x, s.z, ctx);
    m.yaw = turnToward(m.yaw, heading, (110 * DEG) / 60);
    const f = forwardOf(m.yaw), d = Math.min(dist, AV_WALK);
    if (Math.abs(angleDiff(m.yaw, heading)) < 65 * DEG) ctx.world.move(m.pos, m.def.bodyRadius, f.x * d, f.z * d);
    return true;
  }
  m.yaw = turnToward(m.yaw, s.yaw, (120 * DEG) / 60);
  if (Math.abs(angleDiff(m.yaw, s.yaw)) > 0.05) return true;
  m.pos.x = s.x; m.pos.z = s.z; m.pos.y = ctx.world.groundHeight(s.x, s.z); m.yaw = s.yaw;
  av.seek = 0;
  av.limit = 0;
  av.retry = AV_DIVE.retry;
  begin(m, AV_PREFIX + 'dive_refill', ctx);
  return true;
}

function begin(m: MonsterState, actionId: string, ctx: SimCtx): void {
  if (m.borgam) m.borgam.charge = Math.max(0, m.borgam.charge - boltCost(actionId));
  if (m.alvoda) m.alvoda.charge = Math.max(0, m.alvoda.charge - avCost(actionId));
  if(m.venolka)m.venolka.charge=Math.max(0,m.venolka.charge-venomCost(actionId));
  if(m.frostald)m.frostald.charge=Math.max(0,m.frostald.charge-frostCost(actionId));
  if (m.spinegale) {
    const cost = SG_COST[actionId.slice(m.def.id.length + 1)] ?? 0;
    m.spinegale.stamina = Math.max(0, m.spinegale.stamina - cost * (m.enraged ? 1.2 : 1));
  }
  m.stall = 0;
  m.action = newRun(ctx.content.actions.get(actionId)!, ctx.newInstanceId(), m.yaw);
  ctx.emit({ type: 'action_start', actor: m.id, actionId, instanceId: m.action.instanceId });
}

export function stepMonster(m: MonsterState, player: PlayerState, ctx: SimCtx): void {
  m.prevPos = { ...m.pos };
  m.prevYaw = m.yaw;
  m.attackEval = null;
  const def = m.def;
  // 飛んでエリアを移る種（v0.111.0。D-220）: 高い所では飛ぶことだけ。低い所で怯む・倒れると落ちる
  if (m.roam?.fly && stepFlightGuard(m, !m.dead && activeControl(m.ailments) !== null, ctx)) return;

  if (m.dead) {
    m.deadTicks++;
    if (def.respawnTicks !== null && m.deadTicks >= def.respawnTicks) {
      resetMonster(m);
      ctx.emit({ type: 'monster_respawn', target: m.id });
    }
    return;
  }
  if (m.hitstop > 0) {
    m.hitstop--;
    if (m.action) m.action.advanced = false;
    return;
  }

  // 時間で減るもの（怯み中も進む）
  if (m.flinchImmune > 0) m.flinchImmune--;
  for (const k in m.moveCooldowns) if (m.moveCooldowns[k]! > 0) m.moveCooldowns[k]!--;
  if (m.enraged) {
    m.enragedTicks--;
    if (m.enragedTicks <= 0) {
      m.enraged = false;
      ctx.emit({ type: 'monster_rage', target: m.id, on: false });
    }
  }

  if (m.captured) return;
  const fa = m.frostald;
  const vn=m.venolka;
  if(vn&&venolkaBroken(m,'sac')){vn.capacity=Math.min(vn.capacity,[50,60,70][vn.rank-1]!);vn.charge=Math.min(vn.charge,vn.capacity);}
  const bg = m.borgam;
  if (bg && borgamBroken(m, 'back')) { bg.capacity = Math.min(bg.capacity, [55, 65, 75][bg.rank - 1]!); bg.charge = Math.min(bg.charge, bg.capacity); }
  const av = m.alvoda;
  if (av) {
    if (av.retry > 0) av.retry--;
    av.capacity = borgamBroken(m, 'sac') ? AV_BROKEN : AV_FULL;
    av.charge = Math.min(av.charge, av.capacity);
  }
  const diving = !!av && m.action?.def.actionId === AV_PREFIX + 'dive_refill';
  if(fa && maneBroken(m)){fa.capacity=Math.min(fa.capacity,[55,65,75][fa.rank-1]!);fa.charge=Math.min(fa.charge,fa.capacity);}
  const sg = m.spinegale;
  if (sg && sg.remaining === 0 && sgFatigueAction(m.action?.def.actionId)) m.action = null;
  if (sg && sg.remaining === 0 && sg.stamina <= 20 && !m.action && m.aware && m.aiEnabled) sg.remaining = sg.restTicks;
  const sgResting = !!sg && sg.remaining > 0;
  const sgElapsed = sgResting ? sg!.restTicks - sg!.remaining : 0;
  if (sgResting && --sg!.remaining === 0) sg!.stamina = sg!.max;
  if (m.tranqTicks > 0 && --m.tranqTicks === 0) m.tranq = 0;

  // 状態異常（v0.33.0）: 効き目の残り・毒・猶予・ためた量の減り。毒で倒れることもある
  const at = stepAilments(m.ailments, ailmentRules(ctx.content));
  for (const k of at.ended) ctx.emit({ type: 'monster_ailment', target: m.id, kind: k, on: false });
  if (at.poison > 0) {
    ctx.emit({ type: 'ailment_damage', target: m.id, kind: 'poison', damage: at.poison, pos: { x: m.pos.x, y: m.pos.y + 1.2, z: m.pos.z } });
    applyStatusDamage(m, at.poison, ctx);
    if (m.dead) return;
  }

  if (m.staggerTicks > 0) {
    m.staggerTicks--;
    if (m.staggerTicks === 0) {
      m.staggerKind = null;
      m.flinchImmune = IMMUNE_AFTER_STAGGER;
    }
    if (m.trapTicks > 0) m.trapTicks--;
    return;
  }
  if (m.trapTicks > 0) {
    m.trapTicks--;
    m.action = null;
    return;
  }
  // 麻痺・睡眠・気絶（v0.33.0）: 効いている間は動かない（技も止まる）
  if (activeControl(m.ailments) !== null) {
    m.action = null;
    return;
  }

  // 疲労の残りは罠・怯み・状態異常と同時に進む。新規攻撃・移動は発生しない。
  if (sgResting && sg) {
    if (!sgFatigueAction(m.action?.def.actionId)) begin(m, `${m.def.id}.` + (sg.rank === 1 ? 'fatigue_full' : 'fatigue_r' + sg.rank), ctx);
    if (m.action) { m.action.tick = sgElapsed + 1; m.action.advanced = true; }
    return;
  }
  // 群れの幼体: ふだんは群れの動き。反撃する間（fight）と技の途中だけ、下のふつうの技の選び方へ進む
  if (m.herd && stepHerdMember(m, player, ctx)) return;

  // 別のエリアに居る相手には、気づかないし、向かっていかない（エリアが 1 つの狩場では、いつも同じエリア）
  const sameArea = ctx.world.areaAt(player.pos.x, player.pos.z) === ctx.world.areaAt(m.pos.x, m.pos.z);
  // フィールド: エリアを移る・巣で眠る（その間は、気づく・技を選ぶ、をしない）
  // 潜って給水している間は、エリアを移らない（上がってから）
  if (m.roam && !diving && stepRoam(m, sameArea, ctx)) return;

  const dx = player.pos.x - m.pos.x;
  const dz = player.pos.z - m.pos.z;
  const dist = Math.hypot(dx, dz);
  const toPlayer = yawOf(dx, dz);
  const ang = Math.abs(angleDiff(m.yaw, toPlayer)) / DEG;
  const rage = m.enraged ? def.rage : undefined;

  // 発見: 視界に入るか、すぐ近くまで寄られたら気付く
  if (!m.aware) {
    const d = def.discover!;
    if (m.aiEnabled && sameArea && player.mode !== 'dead' && (dist <= d.closeRange || (dist <= d.range && ang <= d.fovDeg / 2))) {
      m.aware = true;
      ctx.emit({ type: 'monster_aware', target: m.id });
      begin(m, d.actionId, ctx);
    } else return;
  }

  const active = m.aiEnabled && sameArea && player.mode !== 'dead' && dist <= def.ai.aggroRange;

  if (!m.action) {
    if (av && active && !m.pendingRoar && seekWater(m, ctx)) {
      // 岸へ歩いている（着いた tick は、潜る技が始まっている）
      if (!m.action) return;
    } else if(vn&&active&&vn.charge<26){
      begin(m,VN_PREFIX+'refill',ctx);
    } else if (bg && active && bg.charge < BG_LOW) {
      begin(m, BG_PREFIX + 'recharge', ctx);
    } else if (fa && active && fa.charge < 25) {
      begin(m,FA_PREFIX+'recharge',ctx);
    } else if (m.pendingRoar && def.rage) {
      m.pendingRoar = false;
      begin(m, def.rage.actionId, ctx);
    } else {
      if (!active) return;
      const ts = def.turnSteps;
      // 足を踏み替える向き直り（v0.41.0。#19 の M01）: 正面の外に居る相手には、待ち時間の間は決まった角度だけ回る。
      // 待ち時間が明けていれば、まずその位置へ出せる技（横・後ろへの技）を選び、無ければ回る。回っている間は相手を追わない
      const outside = !!ts && ang > ts.faceDeg;
      if (!outside) {
        m.yaw = turnToward(m.yaw, toPlayer, (def.turnDegPerSec * (rage ? rage.speedScale : 1) * DEG) / 60);
        // 間合い取り: 正面に捉えていて遠ければ歩いて近づく
        if (def.moveSpeed && def.approach && dist > def.approach.stopDist && ang < def.approach.faceDeg) {
          const sprint = !!sg && dist >= 6;
          const speed = sprint ? [7.2,7.8,8.5][sg!.rank-1]! : def.moveSpeed;
          const step = (speed * (rage ? rage.speedScale : 1)) / 60;
          const f = forwardOf(m.yaw);
          const x0=m.pos.x,z0=m.pos.z;
          ctx.world.move(m.pos, def.bodyRadius, f.x * step, f.z * step);
          if (sprint && Math.hypot(m.pos.x-x0,m.pos.z-z0) > .01) {
            sg!.stamina=Math.max(0,sg!.stamina-(4/60)*(m.enraged?1.2:1));
            if (sg!.stamina <= 20) return;
          }
        }
      }
      // 相手が左（rel > 0）なら左回り。backDeg より後ろなら 180°
      const turn = (): void => {
        const rel = angleDiff(m.yaw, toPlayer) / DEG;
        const back = ang > ts!.backDeg;
        begin(m, rel > 0 ? (back ? ts!.backLeft : ts!.left) : back ? ts!.backRight : ts!.right, ctx);
      };
      if (m.cooldown > 0) {
        m.cooldown--;
        if (!outside) return;
        turn();
      } else {
        const choice = chooseAction(m, player, ctx);
        if (choice) {
          const actionId = choice.ifSevered && isSevered(m, choice.ifSevered.partId) ? choice.ifSevered.actionId : choice.actionId;
          m.lastActionId = choice.actionId;
          if (choice.cooldownTicks) m.moveCooldowns[choice.actionId] = choice.cooldownTicks;
          begin(m, actionId, ctx);
          // 開始した tick に行動の 0 tick 目を処理する（プレイヤーと同じ数え方）
        } else if (outside) turn();
        else return;
      }
    }
  }

  const run = m.action!;
  const adef = run.def;
  const t = run.tick;
  // アルヴォーダの潜水（v0.89.0）: 岸から入って、同じ岸へ上がるまでが 1 つの技。位置と向きは tick から決まる。岸へ上がった tick に、水が満ちる
  if (av && adef.actionId === AV_PREFIX + 'dive_refill') {
    const pool = poolOf(m, ctx);
    if (pool) {
      const p = divePosition(pool, t);
      m.pos.x = p.x; m.pos.z = p.z; m.pos.y = ctx.world.groundHeight(pool.shore.x, pool.shore.z);
      m.yaw = Math.atan2(Math.sin(p.yaw), Math.cos(p.yaw));
    }
    if (t === AV_DIVE.shore) av.charge = av.capacity;
  }
  if (active && adef.turning && t < adef.turning.untilTick) {
    m.yaw = turnToward(m.yaw, toPlayer, (adef.turning.maxDegreesPerSecond * DEG) / 60);
  }
  // 体ごと回る（v0.41.0。向き直りの技）: ゆっくり始まってゆっくり止まる
  const sp = adef.spin;
  if (sp && t >= sp.from && t < sp.to) {
    const ease = (u: number): number => (u <= 0 ? 0 : u >= 1 ? 1 : u * u * (3 - 2 * u));
    const n = sp.to - sp.from;
    const y = m.yaw + sp.degrees * DEG * (ease((t + 1 - sp.from) / n) - ease((t - sp.from) / n));
    m.yaw = Math.atan2(Math.sin(y), Math.cos(y));
  }
  if (adef.rootMotion.mode === 'controller' && adef.rootMotion.curveId) {
    const curve = ctx.content.curves.get(adef.rootMotion.curveId)!;
    const d = sampleCurve(curve, t + 1) - sampleCurve(curve, t);
    if (d !== 0) {
      // dirDeg: 横・斜め・後ろへ跳ぶ技（v0.17.0）。体の向きは変えない
      const f = forwardOf(m.yaw + (adef.rootMotion.dirDeg ?? 0) * DEG);
      const x0 = m.pos.x, z0 = m.pos.z;
      ctx.world.move(m.pos, def.bodyRadius, f.x * d, f.z * d);
      // 突進の制動（v0.41.0。#19 の M02）: 走る間に前へ進めない（壁に沿って滑る時も、前への進みで見る）tick が 3 つ続いたら、減速の始めへ。
      // 浅い角度でかすめる時（40° より浅い）は、そのまま壁に沿って走る
      const br = adef.brake;
      if (br && t >= br.from && t < br.to && d > 0.02) {
        const ahead = (m.pos.x - x0) * f.x + (m.pos.z - z0) * f.z;
        // 前への進みが 6 割に届かない（壁へ斜め 40° より深く当たって滑る時を含む）
        m.stall = ahead < d * 0.6 ? m.stall + 1 : 0;
        if (m.stall >= 3) {
          m.stall = 0;
          run.tick = br.to - 1;
          ctx.emit({ type: 'monster_brake', target: m.id, tick: t });
        }
      }
    }
  }
  for (const hz of adef.hazards ?? []) {
    if (hz.tick === t) {
      const h = fa && maneBroken(m) ? {...hz, count:Math.max(1,Math.ceil(hz.count*.65)),radius:hz.radius*.85,baseDamage:Math.round(hz.baseDamage*.7)} : hz;
      const v=vn&&venolkaBroken(m,'sac')?{...h,count:Math.max(1,Math.ceil(h.count*.6)),radius:h.radius*.8,baseDamage:Math.round(h.baseDamage*.7),status:h.status?{...h.status,power:Math.ceil(h.status.power*.45)}:undefined}:h;
      // ボルガム: 背の結晶を壊すと、雷が弱まる（数・広さ・威力）
      const z = bg && borgamBroken(m, 'back') ? { ...v, count: Math.max(1, Math.ceil(v.count * 0.65)), radius: v.radius * 0.85, baseDamage: Math.round(v.baseDamage * 0.7) } : v;
      ctx.spawnHazards(z, player.pos, z.origin ? toWorld(fromArr(z.origin), m.pos, m.yaw) : undefined, def);
    }
  }
  for (const ev of adef.events) {
    if (ev.tick === t) ctx.emit({ type: 'action_event', actor: m.id, kind: ev.type, id: ev.id, pos: { ...m.pos } });
  }
  m.attackEval = { run, t };
  run.advanced = true;
  run.tick++;
  if (run.tick >= adef.durationTicks) {
    if(fa && adef.actionId===FA_PREFIX+'recharge')fa.charge=fa.capacity;
    if(vn&&adef.actionId===VN_PREFIX+'refill')vn.charge=vn.capacity;
    if (bg && adef.actionId === BG_PREFIX + 'recharge') bg.charge = bg.capacity;
    m.action = null;
    const [lo, hi] = def.ai.cooldownTicks;
    m.cooldown = Math.round((lo + rngOf(m, ctx).int(hi - lo + 1)) * (rage ? rage.cooldownScale : 1));
  }
}

/**
 * 反応の契約（v0.43.0。#19 の M03・M04。D-134）:
 * - 終端（死亡・捕獲）は、ほかのすべてより先（markDead・捕獲が動き・怯み・怒り・状態異常を止める。ここへは来ない）。
 * - 転倒は決まった長さを最後まで続ける。転倒の間の破壊・切断・怯みは、部位が壊れ・切れて知らせも出るが、反応（怯みの動き）は吸い込む
 *   （転倒の途中で起き上がって怯みへ替わる、を起こさない。倒れる向きと長さは、始めた tick で決まったまま）。
 * - それ以外は、残りの長い方（切断 110 > 破壊 80 > 怯み 46〜50。長さは Kari の仮の値）。怯みの蓄積は、何もしていない時だけたまる。
 */
function stagger(m: MonsterState, kind: StaggerKind, ticks: number, partIndex: number, ctx: SimCtx): void {
  if (m.staggerTicks > 0 && m.staggerKind === 'topple') return;
  if (ticks <= m.staggerTicks) return;
  m.action = null;
  m.staggerTicks = ticks;
  m.staggerTotal = ticks;
  m.staggerKind = kind;
  ctx.emit({ type: 'monster_stagger', target: m.id, kind, partIndex });
}

/**
 * ダメージを適用する。死亡（終端状態）を先に確定し、その後に破壊・切断・怯み・怒りを見る。
 * 切断の蓄積は切断属性（cut）のダメージだけ。
 */
/** 倒れた: 終端の状態を先に決める（動き・怯み・怒り・状態異常を止める） */
function markDead(m: MonsterState, ctx: SimCtx): void {
  // 水の中で倒れた時（潜る前に付いた毒など。v0.89.0）: 体を岸へ戻す（水場の中では、剥ぎ取りに行けない）
  if (m.alvoda && m.action?.def.actionId === AV_PREFIX + 'dive_refill') {
    const pool = poolOf(m, ctx);
    if (pool) {
      m.pos.x = pool.shore.x; m.pos.z = pool.shore.z; m.pos.y = ctx.world.groundHeight(pool.shore.x, pool.shore.z);
      m.prevPos = { ...m.pos };
      m.yaw = Math.atan2(Math.sin(pool.shore.yaw + Math.PI), Math.cos(pool.shore.yaw + Math.PI));
      m.prevYaw = m.yaw;
    }
  }
  m.dead = true;
  m.asleep = false;
  m.deadTicks = 0;
  m.action = null;
  m.staggerTicks = 0;
  m.staggerKind = null;
  if (m.enraged) m.enraged = false;
  clearAilments(m.ailments);
}

/**
 * 毒など、部位に当たらないダメージ（v0.33.0）。体力だけを減らす（部位・怯み・怒り・目覚め・気づきには関わらない）。
 */
export function applyStatusDamage(m: MonsterState, damage: number, ctx: SimCtx): void {
  if (m.dead || m.captured || damage <= 0) return;
  m.hp = Math.max(0, m.hp - damage);
  if (m.hp <= 0) {
    markDead(m, ctx);
    ctx.emit({ type: 'monster_dead', target: m.id });
  }
}

/**
 * 部位へのダメージ。partScale は部位破壊・切断のための蓄積だけに掛ける（防具の技能「砕き」。v0.33.0。体力・怯み・怒りは damage のまま）。
 */
export function applyDamageToMonster(m: MonsterState, partIndex: number, damage: number, type: DamageType, ctx: SimCtx, partScale = 1): void {
  if (m.dead || m.captured || damage <= 0) return;
  m.hp = Math.max(0, m.hp - damage);
  const part = m.parts[partIndex]!;
  const def = m.def.parts[partIndex]!;

  let broke = false;
  if (def.breakDurability !== null && !part.broken) {
    part.durability -= damage * partScale;
    if (part.durability <= 0) {
      part.durability = 0;
      part.broken = true;
      broke = true;
    }
  }
  let severed = false;
  if (def.sever && !part.severed && type === 'cut') {
    part.severAcc += damage * partScale;
    if (part.severAcc >= def.sever.threshold) {
      part.severed = true;
      severed = true;
    }
  }
  const emitChanges = (): void => {
    if (broke) ctx.emit({ type: 'part_break', target: m.id, partId: def.id, partIndex });
    if (severed) {
      // 切り落とした先端の落ちる位置（切断前の形状の先端）
      const tip = def.shapes[def.shapes.length - 1]!;
      const pos = toWorld(fromArr(tip.b ?? tip.a), m.pos, m.yaw);
      ctx.emit({ type: 'part_sever', target: m.id, partId: def.id, partIndex, pos: { x: pos.x, y: m.pos.y, z: pos.z }, yaw: m.yaw });
    }
  };

  if (m.hp <= 0) {
    markDead(m, ctx);
    emitChanges();
    ctx.emit({ type: 'monster_dead', target: m.id });
    return;
  }
  emitChanges();

  // 眠っていたら起きる
  if (m.asleep) wakeMonster(m, ctx, true);

  // 攻撃されたら気付く
  if (!m.aware && m.def.discover) {
    m.aware = true;
    ctx.emit({ type: 'monster_aware', target: m.id });
    m.pendingRoar = !!m.def.rage;
  }

  if (severed) stagger(m, 'sever', def.sever!.staggerTicks, partIndex, ctx);
  if (broke) stagger(m, 'break', m.def.breakStaggerTicks, partIndex, ctx);

  if (def.flinch && m.staggerTicks === 0 && m.flinchImmune === 0) {
    part.flinchAcc += damage;
    if (part.flinchAcc >= part.flinchThreshold) {
      part.flinchAcc = 0;
      part.flinchThreshold += def.flinch.growth;
      stagger(m, def.flinch.topple ? 'topple' : 'flinch', def.flinch.ticks, partIndex, ctx);
    }
  }

  const rage = m.def.rage;
  if (rage && !m.enraged) {
    m.rageAcc += damage;
    if (m.rageAcc >= rage.threshold) {
      m.rageAcc = 0;
      m.enraged = true;
      m.enragedTicks = rage.durationTicks;
      m.pendingRoar = true;
      ctx.emit({ type: 'monster_rage', target: m.id, on: true });
    }
  }
}
