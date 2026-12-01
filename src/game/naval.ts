// 海戦の simulation（v0.114.0。D-223。docs/spec.md の 49 章）。
// 船（速さの段と舵）・舷側の大砲・船首の槍・船尾の爆雷・応急修理と、海の大型（渦鰭竜アルドイド）の動き。
// 60Hz 固定 tick。DOM・Three.js・現在時刻・Math.random に触れない（乱数は seed 付き）。描画は状態を読むだけ。
import { SeededRng } from '../core/seededRng';
import type { NavalDef, NavalHuntDef, NavalShipDef, SeaMonsterDef } from '../data/naval';

export const NAVAL_TPS = 60;
const DT = 1 / NAVAL_TPS;
const G = 9.8;
/** 海の広さ（この円の外へは出られない）と、岩の小島 */
export const SEA_RADIUS = 210;
export const ISLETS: readonly { x: number; z: number; r: number }[] = [
  { x: -62, z: 48, r: 11 }, { x: 74, z: 26, r: 8 }, { x: 18, z: -88, r: 13 }, { x: -96, z: -40, r: 9 },
];
/** 船体の半分の長さと、太さ（当たり） */
export const SHIP_HALF = 8;
export const SHIP_BEAM = 3;
const SURFACE_Y = 0.4;
const DEEP_Y = -6.5;
/** 節が水面に出ているとみなす高さ（これより上の節にだけ、大砲と槍が当たる） */
export const EXPOSED_Y = -1.6;

export interface NavalInput {
  /** 舵（-1 = 左へ・+1 = 右へ） */
  rudder: number;
  /** 速さの段を 1 つ上げる / 下げる（押した tick だけ） */
  throttle: -1 | 0 | 1;
  cannon: boolean;
  harpoon: boolean;
  charge: boolean;
  repair: boolean;
  retire: boolean;
}
export const IDLE_INPUT: NavalInput = { rudder: 0, throttle: 0, cannon: false, harpoon: false, charge: false, repair: false, retire: false };

export type NavalWeapon = 'cannon' | 'spear' | 'charge';
export type NavalEvent =
  | { kind: 'cannon'; side: -1 | 1; x: number; z: number; yaw: number }
  | { kind: 'spear'; x: number; z: number; yaw: number }
  | { kind: 'chargeDrop'; x: number; z: number }
  | { kind: 'splash'; x: number; z: number; size: number }
  | { kind: 'blast'; x: number; z: number; under: boolean }
  | { kind: 'hit'; x: number; y: number; z: number; part: string | null; damage: number; weapon: NavalWeapon }
  | { kind: 'break'; part: string; name: string }
  | { kind: 'shipHit'; damage: number; x: number; z: number; cause: string }
  | { kind: 'roar' }
  | { kind: 'warn'; attack: SeaAttack }
  | { kind: 'dive' }
  | { kind: 'surface'; x: number; z: number }
  | { kind: 'stun' }
  | { kind: 'rage' }
  | { kind: 'repair' }
  | { kind: 'notice'; text: string }
  | { kind: 'end'; result: NavalResult };
export type NavalResult = 'success' | 'fail' | 'timeout' | 'retire';
export type SeaAttack = 'rise' | 'charge' | 'jet' | 'tail' | 'whirl';

export type SeaState =
  | 'patrol' | 'roar' | 'swim' | 'dive' | 'under' | 'riseWarn' | 'rise' | 'reared' | 'fall'
  | 'chargeWind' | 'chargeDash' | 'jetWind' | 'jet' | 'tailWind' | 'tailSlam' | 'whirlWind' | 'whirl'
  | 'flinch' | 'stun' | 'dead';

export interface ShipState {
  x: number; z: number; yaw: number;
  speed: number;
  /** 速さの段の番号（speeds の添字。1 = 停止） */
  gear: number;
  rudder: number;
  hull: number;
  maxHull: number;
  /** 撃てるようになる tick: [左舷, 右舷] */
  cannonAt: [number, number];
  spearAt: number;
  chargeAt: number;
  charges: number;
  repairs: number;
  repairUntil: number;
  /** 外から押される速さ（渦潮） */
  pushX: number; pushZ: number;
  lastHitTick: number;
}

export interface Shot {
  id: number;
  kind: NavalWeapon;
  x: number; y: number; z: number;
  vx: number; vy: number; vz: number;
  born: number;
  /** 爆雷が爆ぜる tick / 槍の届く残りの距離 */
  until: number;
  done: boolean;
}

export interface SeaNode { x: number; y: number; z: number; r: number; part: string | null }

export interface SeaMonster {
  def: SeaMonsterDef;
  x: number; y: number; z: number; yaw: number;
  speed: number;
  hp: number;
  maxHp: number;
  parts: Record<string, { hp: number; max: number; broken: boolean }>;
  state: SeaState;
  t: number;
  len: number;
  enraged: boolean;
  noticed: boolean;
  /** 技の的（警告の位置・向き） */
  ax: number; az: number; ayaw: number;
  /** 尾の持ち上がり（0〜1）と、首の持ち上がり（m） */
  tailLift: number;
  neck: number;
  /** 当たりを 1 回にする印 */
  struck: boolean;
  orbit: number;
  orbitDir: 1 | -1;
  whirlAt: number;
  lastAttack: SeaAttack | null;
  nodes: SeaNode[];
  /** 頭の通った道（節は、ここを後ろへたどって置く） */
  hist: Float32Array;
  histN: number;
  histHead: number;
}

const HIST = 6000;

export interface NavalOptions {
  def: NavalDef;
  huntId: string;
  seed: number;
}

const wrap = (a: number): number => {
  while (a > Math.PI) a -= Math.PI * 2;
  while (a < -Math.PI) a += Math.PI * 2;
  return a;
};
const fwd = (yaw: number): { x: number; z: number } => ({ x: Math.sin(yaw), z: Math.cos(yaw) });
/** 右舷の向き（+Z が前・Y が上の右手系） */
export const starboard = (yaw: number): { x: number; z: number } => ({ x: -Math.cos(yaw), z: Math.sin(yaw) });
const clamp = (v: number, lo: number, hi: number): number => (v < lo ? lo : v > hi ? hi : v);

/** 点 (px, pz) から、船の芯（艫から舳先の線分）までの距離 */
export function shipDistance(ship: Pick<ShipState, 'x' | 'z' | 'yaw'>, px: number, pz: number): number {
  const f = fwd(ship.yaw);
  const dx = px - ship.x, dz = pz - ship.z;
  const along = clamp(dx * f.x + dz * f.z, -SHIP_HALF, SHIP_HALF);
  return Math.hypot(dx - f.x * along, dz - f.z * along);
}

/** 節の太さ（頭 → 尾の割合 u から） */
function nodeRadius(u: number): number {
  if (u < 0.06) return 2.2;
  if (u < 0.3) return 2.2 + (u - 0.06) * 2;
  return Math.max(0.8, 2.68 - (u - 0.3) * 2.7);
}
/** 節の部位: 頭・背鰭・尾鰭（ほかは胴 = 部位なし） */
function nodePart(i: number, n: number): string | null {
  if (i <= 1) return 'head';
  if (i >= 3 && i <= Math.round(n * 0.55)) return 'fin';
  if (i >= n - 3) return 'tail';
  return null;
}

export class NavalSim {
  readonly def: NavalDef;
  readonly hunt: NavalHuntDef;
  readonly mdef: SeaMonsterDef;
  readonly tune: NavalShipDef;
  readonly rng: SeededRng;
  tick = 0;
  ship: ShipState;
  mon: SeaMonster;
  shots: Shot[] = [];
  result: NavalResult | null = null;
  endTick = -1;
  /** 壊した部位（壊した順） */
  broken: string[] = [];
  stats = { cannonHits: 0, spearHits: 0, chargeHits: 0, shots: 0, damageTaken: 0 };
  private events: NavalEvent[] = [];
  private nextShot = 1;

  constructor(readonly options: NavalOptions) {
    this.def = options.def;
    const hunt = this.def.hunts.find((h) => h.id === options.huntId);
    if (!hunt) throw new Error(`海の狩り ${options.huntId} が無い`);
    this.hunt = hunt;
    const mdef = this.def.monsters.find((m) => m.id === hunt.monsterId);
    if (!mdef) throw new Error(`海のモンスター ${hunt.monsterId} が無い`);
    this.mdef = mdef;
    this.tune = this.def.ship;
    this.rng = new SeededRng(options.seed);
    const t = this.tune;
    this.ship = {
      x: 0, z: -40, yaw: 0, speed: 0, gear: 1, rudder: 0, hull: t.hull, maxHull: t.hull,
      cannonAt: [0, 0], spearAt: 0, chargeAt: 0, charges: t.charge.stock, repairs: t.repair.uses, repairUntil: -1,
      pushX: 0, pushZ: 0, lastHitTick: -999,
    };
    const parts: SeaMonster['parts'] = {};
    for (const p of mdef.parts) parts[p.id] = { hp: p.hp, max: p.hp, broken: false };
    const startA = this.rng.range(-0.6, 0.6);
    this.mon = {
      def: mdef, x: Math.sin(startA) * 70, y: SURFACE_Y, z: 50 + Math.cos(startA) * 20, yaw: Math.PI / 2,
      speed: mdef.swim * 0.5, hp: mdef.hp, maxHp: mdef.hp, parts, state: 'patrol', t: 0, len: 0,
      enraged: false, noticed: false, ax: 0, az: 0, ayaw: 0, tailLift: 0, neck: 0, struck: false,
      orbit: 0, orbitDir: this.rng.next() < 0.5 ? 1 : -1, whirlAt: 0, lastAttack: null, nodes: [],
      hist: new Float32Array(HIST * 3), histN: 0, histHead: 0,
    };
    // 頭の後ろへ、まっすぐの道を敷いておく（最初の形）
    const back = fwd(this.mon.yaw);
    const steps = Math.ceil(mdef.length / 0.1) + 4;
    for (let i = steps; i >= 0; i--) this.pushHist(this.mon.x - back.x * i * 0.1, this.mon.y, this.mon.z - back.z * i * 0.1);
    this.layNodes();
  }

  get timeLeft(): number {
    return Math.max(0, this.hunt.timeLimitSec - this.tick / NAVAL_TPS);
  }

  drainEvents(): NavalEvent[] {
    const e = this.events;
    this.events = [];
    return e;
  }

  private emit(e: NavalEvent): void {
    this.events.push(e);
  }

  // ---- 1 tick ----
  step(input: NavalInput): void {
    if (this.result && this.tick >= this.endTick) return;
    this.tick++;
    if (!this.result) {
      if (input.retire) { this.finish('retire'); return; }
      this.stepShip(input);
      this.stepWeapons(input);
    } else {
      // 終わった後も、船は惰性で進み、体は沈む
      this.ship.gear = 1;
      this.stepShip(IDLE_INPUT);
    }
    this.stepShots();
    this.stepMonster();
    if (!this.result) {
      if (this.ship.hull <= 0) this.finish('fail');
      else if (this.timeLeft <= 0) this.finish('timeout');
    }
  }

  private finish(r: NavalResult): void {
    if (this.result) return;
    this.result = r;
    this.endTick = this.tick + (r === 'success' ? 5 * NAVAL_TPS : r === 'retire' ? 1 : 3 * NAVAL_TPS);
    this.emit({ kind: 'end', result: r });
  }

  // ---- 船 ----
  private stepShip(input: NavalInput): void {
    const s = this.ship, t = this.tune;
    const repairing = this.tick < s.repairUntil;
    if (input.throttle !== 0 && !repairing) s.gear = clamp(s.gear + input.throttle, 0, 4);
    const want = repairing ? 0 : t.speeds[s.gear]!;
    const rate = Math.abs(want) > Math.abs(s.speed) && Math.sign(want) !== -Math.sign(s.speed) ? t.accel : t.decel;
    s.speed += clamp(want - s.speed, -rate * DT, rate * DT);
    s.rudder += clamp(clamp(input.rudder, -1, 1) - s.rudder, -2.5 * DT, 2.5 * DT);
    const top = t.speeds[4]!;
    const k = Math.min(1, Math.abs(s.speed) / (top * 0.6));
    const turn = t.turnStill + (t.turn - t.turnStill) * k;
    // 右へ舵 = yaw が減る（+Z が前の右手系）。後進では逆に回る
    s.yaw = wrap(s.yaw - s.rudder * turn * DT * (s.speed < -0.2 ? -1 : 1));
    const f = fwd(s.yaw);
    s.x += (f.x * s.speed + s.pushX) * DT;
    s.z += (f.z * s.speed + s.pushZ) * DT;
    s.pushX *= 0.9;
    s.pushZ *= 0.9;
    // 海の外周と小島: 押し戻して、速さを落とす
    const d = Math.hypot(s.x, s.z);
    if (d > SEA_RADIUS - SHIP_HALF) {
      const k2 = (SEA_RADIUS - SHIP_HALF) / d;
      s.x *= k2;
      s.z *= k2;
      s.speed *= 0.9;
    }
    for (const isl of ISLETS) {
      const dx = s.x - isl.x, dz = s.z - isl.z;
      const dd = Math.hypot(dx, dz);
      const min = isl.r + SHIP_BEAM + 2;
      if (dd < min && dd > 0.01) {
        s.x = isl.x + (dx / dd) * min;
        s.z = isl.z + (dz / dd) * min;
        if (Math.abs(s.speed) > 2) this.emit({ kind: 'notice', text: '岩礁に乗り上げかけた' });
        s.speed *= 0.5;
      }
    }
    if (repairing && this.tick === s.repairUntil - 1) {
      s.hull = Math.min(s.maxHull, s.hull + t.repair.amount);
      this.emit({ kind: 'repair' });
    }
  }

  /** 船の速さの向き（爆雷・砲弾の見越しに使う） */
  shipVelocity(): { x: number; z: number } {
    const f = fwd(this.ship.yaw);
    return { x: f.x * this.ship.speed + this.ship.pushX, z: f.z * this.ship.speed + this.ship.pushZ };
  }

  /** (x, z) にいちばん近い、水面に出た節（無ければ null） */
  nearestExposed(x: number, z: number): SeaNode | null {
    if (this.mon.state === 'dead') return null;
    let best: SeaNode | null = null, bd = Infinity;
    for (const n of this.mon.nodes) {
      if (n.y < EXPOSED_Y) continue;
      const d = Math.hypot(n.x - x, n.z - z);
      if (d < bd) { bd = d; best = n; }
    }
    return best;
  }

  /** 大砲の向き: 相手が水面にいれば、相手のいる側。いなければ、撃てる側（右舷を先に） */
  cannonSide(): -1 | 1 {
    const s = this.ship;
    const near = this.nearestExposed(s.x, s.z);
    if (near) {
      const r = starboard(s.yaw);
      return (near.x - s.x) * r.x + (near.z - s.z) * r.z >= 0 ? 1 : -1;
    }
    return this.tick >= s.cannonAt[1] ? 1 : -1;
  }

  /** 舷側の射角の中に、水面に出た節があるか（照準の表示と、撃つ時の狙い） */
  cannonTarget(side: -1 | 1): SeaNode | null {
    const s = this.ship, c = this.tune.cannon;
    const r = starboard(s.yaw);
    const bx = r.x * side, bz = r.z * side;
    const cos = Math.cos((c.arcDeg * Math.PI) / 180);
    let best: SeaNode | null = null, bestD = Infinity;
    for (const n of this.mon.nodes) {
      if (n.y < EXPOSED_Y || this.mon.state === 'dead') continue;
      const dx = n.x - s.x, dz = n.z - s.z;
      const d = Math.hypot(dx, dz);
      if (d < c.minRange || d > c.maxRange) continue;
      if ((dx * bx + dz * bz) / d < cos) continue;
      if (d < bestD) { bestD = d; best = n; }
    }
    return best;
  }

  /** 船首の槍の狙い: 正面の細い筋に入っている、水面に出た節 */
  spearTarget(): SeaNode | null {
    const s = this.ship, h = this.tune.harpoon;
    const f = fwd(s.yaw);
    const ox = s.x + f.x * SHIP_HALF, oz = s.z + f.z * SHIP_HALF;
    let best: SeaNode | null = null, bestD = Infinity;
    for (const n of this.mon.nodes) {
      if (n.y < EXPOSED_Y || this.mon.state === 'dead') continue;
      const dx = n.x - ox, dz = n.z - oz;
      const along = dx * f.x + dz * f.z;
      if (along < 0 || along > h.range) continue;
      const side = Math.abs(dx * f.z - dz * f.x);
      if (side > n.r + 0.8) continue;
      if (along < bestD) { bestD = along; best = n; }
    }
    return best;
  }

  private stepWeapons(input: NavalInput): void {
    const s = this.ship, t = this.tune;
    const repairing = this.tick < s.repairUntil;
    if (input.repair && !repairing) {
      if (s.repairs <= 0) this.emit({ kind: 'notice', text: '応急修理の資材がもう無い' });
      else if (s.hull >= s.maxHull) this.emit({ kind: 'notice', text: '船体は傷んでいない' });
      else {
        s.repairs--;
        s.repairUntil = this.tick + Math.round(t.repair.seconds * NAVAL_TPS);
        this.emit({ kind: 'notice', text: '応急修理を始めた（その間は止まる）' });
      }
    }
    if (repairing) return;
    const f = fwd(s.yaw);
    if (input.cannon) {
      const side = this.cannonSide();
      const idx = side < 0 ? 0 : 1;
      if (this.tick < s.cannonAt[idx]) this.emit({ kind: 'notice', text: `${side < 0 ? '左舷' : '右舷'}の大砲は装填中` });
      else this.fireCannon(side);
    }
    if (input.harpoon) {
      if (this.tick < s.spearAt) this.emit({ kind: 'notice', text: '船首の槍は巻き上げ中' });
      else {
        s.spearAt = this.tick + Math.round(t.harpoon.reload * NAVAL_TPS);
        const ox = s.x + f.x * SHIP_HALF, oz = s.z + f.z * SHIP_HALF;
        this.shots.push({ id: this.nextShot++, kind: 'spear', x: ox, y: 2.4, z: oz, vx: f.x * t.harpoon.speed, vy: -0.6, vz: f.z * t.harpoon.speed, born: this.tick, until: t.harpoon.range, done: false });
        this.stats.shots++;
        this.emit({ kind: 'spear', x: ox, z: oz, yaw: s.yaw });
      }
    }
    if (input.charge) {
      if (s.charges <= 0) this.emit({ kind: 'notice', text: '爆雷はもう無い' });
      else if (this.tick >= s.chargeAt) {
        s.charges--;
        s.chargeAt = this.tick + Math.round(t.charge.interval * NAVAL_TPS);
        const ox = s.x - f.x * (SHIP_HALF + 0.5), oz = s.z - f.z * (SHIP_HALF + 0.5);
        this.shots.push({ id: this.nextShot++, kind: 'charge', x: ox, y: 1.2, z: oz, vx: -f.x * 1.5, vy: 0, vz: -f.z * 1.5, born: this.tick, until: this.tick + Math.round(t.charge.fuse * NAVAL_TPS), done: false });
        this.stats.shots++;
        this.emit({ kind: 'chargeDrop', x: ox, z: oz });
      }
    }
  }

  private fireCannon(side: -1 | 1): void {
    const s = this.ship, c = this.tune.cannon;
    s.cannonAt[side < 0 ? 0 : 1] = this.tick + Math.round(c.reload * NAVAL_TPS);
    const r = starboard(s.yaw);
    const bx = r.x * side, bz = r.z * side;
    const target = this.cannonTarget(side);
    const sv = this.shipVelocity();
    for (let i = 0; i < c.balls; i++) {
      const along = (i - (c.balls - 1) / 2) * 2.6;
      const f = fwd(s.yaw);
      const ox = s.x + bx * SHIP_BEAM + f.x * along, oz = s.z + bz * SHIP_BEAM + f.z * along;
      let tx: number, tz: number;
      if (target) {
        const d = Math.hypot(target.x - ox, target.z - oz);
        const fly = 0.7 + d / 70;
        // 相手の泳ぐ向きを見越す（半分だけ）。3 発は前後へ少し散らす
        const mv = fwd(this.mon.yaw);
        tx = target.x + mv.x * this.mon.speed * fly * 0.5 + f.x * along * 0.6 + this.rng.range(-1.2, 1.2);
        tz = target.z + mv.z * this.mon.speed * fly * 0.5 + f.z * along * 0.6 + this.rng.range(-1.2, 1.2);
      } else {
        const d = c.maxRange * 0.7 + this.rng.range(-4, 4);
        tx = ox + bx * d + f.x * along * 0.6;
        tz = oz + bz * d + f.z * along * 0.6;
      }
      const dx = tx - ox, dz = tz - oz;
      const d = Math.hypot(dx, dz);
      const fly = 0.7 + d / 70;
      const y0 = 2.0;
      this.shots.push({
        id: this.nextShot++, kind: 'cannon', x: ox, y: y0, z: oz,
        vx: dx / fly - sv.x * 0, vy: (0.5 * G * fly * fly - y0 + 0.6) / fly, vz: dz / fly,
        born: this.tick + i * 4, until: 0, done: false,
      });
      this.stats.shots++;
    }
    this.emit({ kind: 'cannon', side, x: s.x, z: s.z, yaw: s.yaw });
  }

  // ---- 弾 ----
  private stepShots(): void {
    for (const sh of this.shots) {
      if (sh.done || this.tick < sh.born) continue;
      if (sh.kind === 'cannon') {
        sh.vy -= G * DT;
        sh.x += sh.vx * DT; sh.y += sh.vy * DT; sh.z += sh.vz * DT;
        const hit = this.touch(sh.x, sh.y, sh.z, 0.7, EXPOSED_Y);
        if (hit) {
          sh.done = true;
          this.stats.cannonHits++;
          this.damage(hit, this.tune.cannon.damage, this.tune.cannon.partDamage, 'cannon', sh.x, sh.y, sh.z);
        } else if (sh.y < 0) {
          sh.done = true;
          this.emit({ kind: 'splash', x: sh.x, z: sh.z, size: 1 });
        }
      } else if (sh.kind === 'spear') {
        const stepLen = Math.hypot(sh.vx, sh.vz) * DT;
        sh.x += sh.vx * DT; sh.y += sh.vy * DT; sh.z += sh.vz * DT;
        sh.until -= stepLen;
        const hit = this.touch(sh.x, sh.y, sh.z, 1.0, EXPOSED_Y - 0.6);
        if (hit) {
          sh.done = true;
          this.stats.spearHits++;
          const h = this.tune.harpoon;
          const st = this.mon.state;
          this.damage(hit, h.damage, h.partDamage, 'spear', sh.x, sh.y, sh.z);
          if (!this.dead()) {
            // 突進の溜めと突進の最中に当てると、気絶（大きな隙）。ほかは怯む
            if (st === 'chargeWind' || st === 'chargeDash') this.setStun(this.tune.harpoon.stunSec);
            else if (st !== 'stun' && st !== 'reared') this.setMon('flinch', 1.2);
          }
        } else if (sh.until <= 0) {
          sh.done = true;
          this.emit({ kind: 'splash', x: sh.x, z: sh.z, size: 1.4 });
        }
      } else {
        // 爆雷: 少し流れて沈み、時間で爆ぜる
        sh.vx *= 0.97; sh.vz *= 0.97;
        sh.x += sh.vx * DT; sh.z += sh.vz * DT;
        sh.y = Math.max(-4, sh.y - 2.4 * DT);
        if (this.tick >= sh.until) {
          sh.done = true;
          this.blast(sh.x, sh.z);
        }
      }
    }
    this.shots = this.shots.filter((s) => !s.done || this.tick - s.born < 2);
  }

  /** (x, y, z) の玉が当たる、いちばん近い節（minY より上の節だけ） */
  private touch(x: number, y: number, z: number, pad: number, minY: number): SeaNode | null {
    if (this.mon.state === 'dead') return null;
    let best: SeaNode | null = null, bd = Infinity;
    for (const n of this.mon.nodes) {
      if (n.y < minY) continue;
      const d = Math.hypot(n.x - x, n.y - y, n.z - z) - n.r - pad;
      if (d < 0 && d < bd) { bd = d; best = n; }
    }
    return best;
  }

  private blast(x: number, z: number): void {
    const c = this.tune.charge, m = this.mon;
    const under = m.y < EXPOSED_Y;
    this.emit({ kind: 'blast', x, z, under });
    // 自分の船も、近ければ傷む
    if (shipDistance(this.ship, x, z) < c.selfRadius) this.hurtShip(c.selfDamage, x, z, '爆雷の爆発に巻き込まれた');
    if (m.state === 'dead') return;
    let best: SeaNode | null = null, bd = Infinity;
    for (const n of m.nodes) {
      const d = Math.hypot(n.x - x, (n.y - -4) * 0.6, n.z - z) - n.r;
      if (d < bd) { bd = d; best = n; }
    }
    if (!best || bd > c.radius) return;
    const submerged = best.y < EXPOSED_Y;
    const k = submerged ? 1 : c.surfaceFactor;
    this.stats.chargeHits++;
    const was = m.state;
    this.damage(best, Math.round(c.damage * k), Math.round(c.partDamage * k), 'charge', best.x, Math.min(0, best.y), best.z);
    // 突き上げの溜め（船の下で構えている）に当てると、浮き上がって気絶
    if (!this.dead() && (was === 'riseWarn' || was === 'under')) {
      if (was === 'riseWarn') this.setStun(4.5);
      else if (this.rng.next() < 0.35) this.setMon('flinch', 1);
    }
  }

  private damage(n: SeaNode, dmg: number, partDmg: number, weapon: NavalWeapon, x: number, y: number, z: number): void {
    const m = this.mon;
    if (m.state === 'dead') return;
    // 首を持ち上げている時（突き上げの後）は、頭がよく通る
    const mult = m.state === 'reared' || m.state === 'stun' ? 1.25 : 1;
    const d = Math.round(dmg * mult);
    m.hp = Math.max(0, m.hp - d);
    this.emit({ kind: 'hit', x, y, z, part: n.part, damage: d, weapon });
    if (!m.noticed) this.notice();
    if (n.part) {
      const p = m.parts[n.part];
      if (p && !p.broken) {
        p.hp -= Math.round(partDmg * mult);
        if (p.hp <= 0) {
          p.broken = true;
          this.broken.push(n.part);
          const name = this.mdef.parts.find((x) => x.id === n.part)?.name ?? n.part;
          this.emit({ kind: 'break', part: n.part, name });
          if (m.state !== 'stun') this.setMon('flinch', 1.6);
        }
      }
    }
    if (m.hp <= 0) {
      this.setMon('dead', 99999);
      this.finish('success');
      return;
    }
    if (!m.enraged && m.hp < m.maxHp * this.mdef.rageAt) {
      m.enraged = true;
      this.emit({ kind: 'rage' });
      if (m.y > EXPOSED_Y && (m.state === 'swim' || m.state === 'patrol')) this.setMon('roar', 1.6);
    }
  }

  private hurtShip(dmg: number, x: number, z: number, cause: string): void {
    if (this.result) return;
    const s = this.ship;
    s.hull = Math.max(0, s.hull - dmg);
    s.lastHitTick = this.tick;
    this.stats.damageTaken += dmg;
    // 揺さぶられて、速さが落ちる
    s.speed *= 0.55;
    if (this.tick < s.repairUntil) s.repairUntil = this.tick;
    this.emit({ kind: 'shipHit', damage: dmg, x, z, cause });
  }

  // ---- モンスター ----
  /** 討伐済みか（技の途中で状態が変わるので、関数で読む） */
  private dead(): boolean {
    return this.mon.state === 'dead';
  }

  private notice(): void {
    const m = this.mon;
    if (m.noticed) return;
    m.noticed = true;
    if (m.y > EXPOSED_Y) this.setMon('roar', 1.8);
    else this.setMon('swim', 1);
  }

  private setMon(state: SeaState, sec: number): void {
    const m = this.mon;
    m.state = state;
    m.t = 0;
    m.len = Math.max(1, Math.round(sec * NAVAL_TPS));
    m.struck = false;
    if (state === 'roar') this.emit({ kind: 'roar' });
    if (state === 'dive') this.emit({ kind: 'dive' });
  }

  private setStun(sec: number): void {
    this.setMon('stun', sec);
    this.emit({ kind: 'stun' });
  }

  /** 怒っている時の速さ・間の倍率 */
  private get pace(): number {
    return this.mon.enraged ? 1.18 : 1;
  }

  private steer(tx: number, tz: number, speed: number, turnRate: number): void {
    const m = this.mon;
    const want = Math.atan2(tx - m.x, tz - m.z);
    m.yaw = wrap(m.yaw + clamp(wrap(want - m.yaw), -turnRate * DT, turnRate * DT));
    m.speed += clamp(speed - m.speed, -6 * DT, 4 * DT);
    const f = fwd(m.yaw);
    m.x += f.x * m.speed * DT;
    m.z += f.z * m.speed * DT;
    const d = Math.hypot(m.x, m.z);
    if (d > SEA_RADIUS - 6) {
      m.x *= (SEA_RADIUS - 6) / d;
      m.z *= (SEA_RADIUS - 6) / d;
    }
  }

  private toward(target: number, rate: number): void {
    const m = this.mon;
    m.y += clamp(target - m.y, -rate * DT, rate * DT);
  }

  private stepMonster(): void {
    const m = this.mon, s = this.ship, A = this.mdef.attacks;
    m.t++;
    const done = m.t >= m.len;
    const dShip = Math.hypot(s.x - m.x, s.z - m.z);
    const sv = this.shipVelocity();
    // 尾と首は、技の外ではゆっくり戻る
    if (m.state !== 'tailWind' && m.state !== 'tailSlam') m.tailLift = Math.max(0, m.tailLift - DT * 1.5);
    if (m.state !== 'jetWind' && m.state !== 'jet' && m.state !== 'chargeWind' && m.state !== 'roar') m.neck = Math.max(0, m.neck - DT * 3);
    switch (m.state) {
      case 'patrol': {
        // 気づく前: ゆったり大きく回る。近づくか、撃たれると気づく
        m.orbit += DT * 0.08 * m.orbitDir;
        this.steer(Math.sin(m.orbit) * 70, 40 + Math.cos(m.orbit) * 60, this.mdef.swim * 0.5, 0.5);
        this.toward(SURFACE_Y - 0.2, 2);
        if (dShip < 62) this.notice();
        break;
      }
      case 'roar':
        m.speed *= 0.95;
        this.steer(s.x, s.z, m.speed, 1.2);
        this.toward(SURFACE_Y, 3);
        m.neck = Math.min(3.5, m.neck + DT * 6);
        if (done) this.setMon('swim', this.rng.range(6, 9) / this.pace);
        break;
      case 'swim': {
        // 船の周りを回りながら、間合いを測る
        const ang = Math.atan2(m.x - s.x, m.z - s.z) + m.orbitDir * 0.35;
        const R = 34 + 8 * Math.sin(this.tick * 0.004);
        this.steer(s.x + Math.sin(ang) * R, s.z + Math.cos(ang) * R, this.mdef.swim * this.pace, 0.9);
        this.toward(SURFACE_Y, 3);
        if (done) this.think(dShip);
        break;
      }
      case 'dive':
        this.steer(m.x + Math.sin(m.yaw) * 5, m.z + Math.cos(m.yaw) * 5, this.mdef.swim, 0.6);
        this.toward(DEEP_Y, 7);
        if (done) this.setMon('under', this.rng.range(2.5, 4.5) / this.pace);
        break;
      case 'under': {
        // 潜ったまま船へ寄る（水面の泡の筋だけが見える）
        this.steer(s.x + sv.x * 1.5, s.z + sv.z * 1.5, this.mdef.dive * this.pace, 1.5);
        this.toward(DEEP_Y, 7);
        if (done || (dShip < 14 && m.t > 60)) {
          if (dShip < 45 && this.rng.next() < 0.75) {
            m.ax = s.x;
            m.az = s.z;
            this.setMon('riseWarn', A.rise.warnSec / (m.enraged ? 1.12 : 1));
            m.lastAttack = 'rise';
            this.emit({ kind: 'warn', attack: 'rise' });
          } else {
            this.setMon('fall', 0.8);
            this.emit({ kind: 'surface', x: m.x, z: m.z });
          }
        }
        break;
      }
      case 'riseWarn':
        // 構えた所の真下へ。泡が立つ
        this.steer(m.ax, m.az, this.mdef.dive * 1.2, 4);
        this.toward(DEEP_Y - 1.5, 4);
        if (done) {
          m.x = m.ax; m.z = m.az;
          this.setMon('rise', 0.55);
          this.emit({ kind: 'surface', x: m.x, z: m.z });
        }
        break;
      case 'rise':
        m.speed = 0;
        m.y += (10 - m.y) * Math.min(1, DT * 9);
        // 首の向きの道ができるよう、少しだけ前へ
        m.x += Math.sin(m.yaw) * 0.02; m.z += Math.cos(m.yaw) * 0.02;
        if (!m.struck && m.t >= 10) {
          m.struck = true;
          if (shipDistance(s, m.ax, m.az) < A.rise.radius) this.hurtShip(A.rise.damage, m.ax, m.az, '真下から突き上げられた');
          this.emit({ kind: 'splash', x: m.ax, z: m.az, size: 4 });
        }
        if (done) this.setMon('reared', 2.4);
        break;
      case 'reared':
        m.speed = 0;
        m.y += (9 - m.y) * Math.min(1, DT * 3);
        m.x += Math.sin(m.yaw) * 0.03; m.z += Math.cos(m.yaw) * 0.03;
        if (done) this.setMon('fall', 0.9);
        break;
      case 'fall':
        m.speed = Math.max(m.speed, 4);
        this.steer(m.x + Math.sin(m.yaw) * 6, m.z + Math.cos(m.yaw) * 6, 6, 0.3);
        m.y += (SURFACE_Y - m.y) * Math.min(1, DT * 4);
        if (done) {
          this.emit({ kind: 'splash', x: m.x, z: m.z, size: 3 });
          this.setMon('swim', this.rng.range(5.5, 8.5) / this.pace);
        }
        break;
      case 'chargeWind': {
        // 溜めの前半は、船の少し先（0.5 秒）を狙って向きを合わせ、後半は向きを固める（警告の線が止まる）
        m.speed *= 0.94;
        if (m.t < m.len * 0.6) {
          this.steer(s.x + sv.x * 0.5, s.z + sv.z * 0.5, m.speed, 2.6);
          m.ayaw = m.yaw;
        } else this.steer(m.x + Math.sin(m.ayaw) * 10, m.z + Math.cos(m.ayaw) * 10, m.speed, 0.2);
        this.toward(SURFACE_Y + 0.3, 3);
        m.neck = Math.min(2, m.neck + DT * 3);
        if (done) {
          this.setMon('chargeDash', A.charge.dashSec);
        }
        break;
      }
      case 'chargeDash': {
        m.yaw = m.ayaw;
        m.speed = A.charge.speed * this.pace;
        const f = fwd(m.yaw);
        m.x += f.x * m.speed * DT;
        m.z += f.z * m.speed * DT;
        this.toward(SURFACE_Y, 3);
        if (!m.struck && shipDistance(s, m.x + f.x * 2, m.z + f.z * 2) < SHIP_BEAM + 2.4) {
          m.struck = true;
          this.hurtShip(A.charge.damage, m.x, m.z, '体当たりを受けた');
          s.pushX += f.x * 6; s.pushZ += f.z * 6;
        }
        const d = Math.hypot(m.x, m.z);
        if (done || d > SEA_RADIUS - 8) this.setMon('swim', this.rng.range(5, 8) / this.pace);
        break;
      }
      case 'jetWind': {
        m.speed *= 0.93;
        const locking = m.t < m.len * 0.45;
        if (locking) {
          this.steer(s.x + sv.x * 0.15, s.z + sv.z * 0.15, m.speed, 2.2);
          m.ayaw = m.yaw;
        } else this.steer(m.x + Math.sin(m.ayaw) * 10, m.z + Math.cos(m.ayaw) * 10, m.speed, 0.3);
        this.toward(SURFACE_Y + 0.4, 3);
        m.neck = Math.min(3, m.neck + DT * 3);
        if (done) {
          this.setMon('jet', 0.75);
        }
        break;
      }
      case 'jet': {
        m.speed = 0;
        const broken = m.parts.head?.broken;
        const range = broken ? A.jet.brokenRange : A.jet.range;
        const f = fwd(m.ayaw);
        const hx = m.x + f.x * 2, hz = m.z + f.z * 2;
        if (!m.struck) {
          // 水流の筋（頭から range）と、船の芯の近さ
          const dx = s.x - hx, dz = s.z - hz;
          const along = dx * f.x + dz * f.z;
          const side = Math.abs(dx * f.z - dz * f.x);
          if (along > -SHIP_HALF && along < range + SHIP_HALF * 0.5 && side < A.jet.width / 2 + SHIP_BEAM) {
            m.struck = true;
            this.hurtShip(broken ? A.jet.brokenDamage : A.jet.damage, s.x, s.z, '水流の砲撃を受けた');
          }
        }
        if (done) this.setMon('swim', this.rng.range(5.5, 8.5) / this.pace);
        break;
      }
      case 'tailWind': {
        m.speed *= 0.9;
        this.steer(m.x + Math.sin(m.yaw) * 5, m.z + Math.cos(m.yaw) * 5, m.speed, 0.4);
        m.tailLift = Math.min(1, m.tailLift + DT / (A.tail.windSec * 0.8));
        if (done) this.setMon('tailSlam', 0.6);
        break;
      }
      case 'tailSlam': {
        m.speed *= 0.9;
        m.tailLift = Math.max(0, m.tailLift - DT * 5);
        if (!m.struck && m.t >= 8) {
          m.struck = true;
          this.emit({ kind: 'splash', x: m.ax, z: m.az, size: 3.2 });
          if (shipDistance(s, m.ax, m.az) < A.tail.radius) this.hurtShip(A.tail.damage, m.ax, m.az, '尾鰭で叩きつけられた');
        }
        if (done) this.setMon('swim', this.rng.range(5, 8) / this.pace);
        break;
      }
      case 'whirlWind':
        this.steer(m.ax + Math.sin(this.tick * 0.05) * 14, m.az + Math.cos(this.tick * 0.05) * 14, this.mdef.swim * 1.3, 1.6);
        this.toward(SURFACE_Y, 3);
        if (done) {
          const broken = m.parts.fin?.broken;
          this.setMon('whirl', broken ? A.whirl.brokenSeconds : A.whirl.seconds);
          m.orbit = Math.atan2(m.x - m.ax, m.z - m.az);
        }
        break;
      case 'whirl': {
        // 渦の芯の周りを回り、船を芯へ引き寄せる。芯の近くは削られる
        m.orbit += DT * 0.95 * m.orbitDir;
        this.steer(m.ax + Math.sin(m.orbit) * 14, m.az + Math.cos(m.orbit) * 14, 15, 3);
        this.toward(SURFACE_Y, 3);
        const dx = m.ax - s.x, dz = m.az - s.z;
        const d = Math.hypot(dx, dz);
        if (d < A.whirl.radius && d > 0.1) {
          const k = 1 - d / A.whirl.radius;
          const pull = A.whirl.pull * (0.4 + k);
          s.pushX += ((dx / d) * pull + (-dz / d) * pull * 0.8 * m.orbitDir) * DT * 6;
          s.pushZ += ((dz / d) * pull + (dx / d) * pull * 0.8 * m.orbitDir) * DT * 6;
          if (d < A.whirl.core && m.t % 30 === 0) this.hurtShipSoft(Math.round(A.whirl.damagePerSec / 2));
        }
        if (done) this.setMon('swim', 2.5);
        break;
      }
      case 'flinch':
        m.speed *= 0.92;
        this.steer(m.x + Math.sin(m.yaw) * 4, m.z + Math.cos(m.yaw) * 4, m.speed, 0.2);
        if (m.y < EXPOSED_Y) this.toward(SURFACE_Y, 2);
        if (done) this.setMon(m.y > EXPOSED_Y ? 'swim' : 'under', 1.5);
        break;
      case 'stun':
        m.speed *= 0.95;
        this.steer(m.x + Math.sin(m.yaw) * 4, m.z + Math.cos(m.yaw) * 4, m.speed, 0.1);
        m.y += (SURFACE_Y + 0.2 - m.y) * Math.min(1, DT * 4);
        if (done) this.setMon('swim', 1.5);
        break;
      case 'dead':
        m.speed *= 0.97;
        this.steer(m.x + Math.sin(m.yaw) * 4, m.z + Math.cos(m.yaw) * 4, m.speed, 0.05);
        m.y += (-0.2 - m.y) * DT;
        break;
    }
    this.pushHist(m.x, m.y + m.neck * 0.3, m.z);
    this.layNodes();
  }

  /** 渦潮の削り（揺さぶらない） */
  private hurtShipSoft(dmg: number): void {
    if (this.result) return;
    this.ship.hull = Math.max(0, this.ship.hull - dmg);
    this.stats.damageTaken += dmg;
    this.ship.lastHitTick = this.tick;
    this.emit({ kind: 'shipHit', damage: dmg, x: this.ship.x, z: this.ship.z, cause: '渦潮に削られた' });
  }

  /** 次の技を選ぶ（水面を泳いでいる時） */
  private think(dShip: number): void {
    const m = this.mon, s = this.ship, A = this.mdef.attacks;
    const opts: [SeaState | 'dive', number][] = [];
    opts.push(['dive', 3]);
    if (dShip > 16 && dShip < 58) opts.push(['chargeWind', 2]);
    const jetRange = m.parts.head?.broken ? A.jet.brokenRange : A.jet.range;
    if (dShip > 18 && dShip < jetRange - 4) opts.push(['jetWind', 3]);
    const tail = m.nodes[m.nodes.length - 1]!;
    if (!m.parts.tail?.broken && shipDistance(s, tail.x, tail.z) < A.tail.reach) opts.push(['tailWind', 6]);
    if (m.enraged && this.tick >= m.whirlAt && dShip < 50) opts.push(['whirlWind', 3]);
    // 同じ技を続けにくく
    for (const o of opts) if (o[0] === (m.lastAttack === 'rise' ? 'dive' : m.lastAttack === 'charge' ? 'chargeWind' : m.lastAttack === 'jet' ? 'jetWind' : m.lastAttack === 'tail' ? 'tailWind' : '')) o[1] *= 0.4;
    const total = opts.reduce((n, o) => n + o[1], 0);
    let pick = this.rng.next() * total;
    let choice: SeaState | 'dive' = 'dive';
    for (const [st, w] of opts) {
      pick -= w;
      if (pick < 0) { choice = st; break; }
    }
    const fast = m.enraged ? 1.12 : 1;
    switch (choice) {
      case 'dive':
        this.setMon('dive', 1.0);
        break;
      case 'chargeWind':
        m.lastAttack = 'charge';
        this.setMon('chargeWind', A.charge.windSec / fast);
        this.emit({ kind: 'warn', attack: 'charge' });
        break;
      case 'jetWind':
        m.lastAttack = 'jet';
        this.setMon('jetWind', A.jet.windSec / fast);
        this.emit({ kind: 'warn', attack: 'jet' });
        break;
      case 'tailWind':
        m.lastAttack = 'tail';
        m.ax = tail.x; m.az = tail.z;
        this.setMon('tailWind', A.tail.windSec / fast);
        this.emit({ kind: 'warn', attack: 'tail' });
        break;
      case 'whirlWind': {
        m.lastAttack = 'whirl';
        const f = fwd(s.yaw);
        m.ax = s.x + f.x * 6; m.az = s.z + f.z * 6;
        m.whirlAt = this.tick + 40 * NAVAL_TPS;
        this.setMon('whirlWind', 1.6);
        this.emit({ kind: 'warn', attack: 'whirl' });
        break;
      }
      default:
        this.setMon('swim', 2);
    }
  }

  // ---- 体の節 ----
  private pushHist(x: number, y: number, z: number): void {
    const m = this.mon;
    if (m.histN > 0) {
      const i = m.histHead * 3;
      if (Math.hypot(m.hist[i]! - x, m.hist[i + 1]! - y, m.hist[i + 2]! - z) < 0.08) {
        // 動いていない時は、最後の点だけを替える（体は形を保つ）
        m.hist[i] = x; m.hist[i + 1] = y; m.hist[i + 2] = z;
        return;
      }
    }
    m.histHead = (m.histHead + 1) % HIST;
    m.hist[m.histHead * 3] = x; m.hist[m.histHead * 3 + 1] = y; m.hist[m.histHead * 3 + 2] = z;
    m.histN = Math.min(HIST, m.histN + 1);
  }

  private layNodes(): void {
    const m = this.mon, def = this.mdef;
    const n = def.nodes;
    const seg = def.length / (n - 1);
    const out: SeaNode[] = [];
    let k = m.histHead;
    let px = m.hist[k * 3]!, py = m.hist[k * 3 + 1]!, pz = m.hist[k * 3 + 2]!;
    let walked = 0;
    let used = 1;
    out.push({ x: px, y: py, z: pz, r: nodeRadius(0), part: nodePart(0, n) });
    for (let i = 1; i < n; i++) {
      const want = i * seg;
      while (used < m.histN) {
        const kk = (k - 1 + HIST) % HIST;
        const qx = m.hist[kk * 3]!, qy = m.hist[kk * 3 + 1]!, qz = m.hist[kk * 3 + 2]!;
        const l = Math.hypot(qx - px, qy - py, qz - pz);
        if (walked + l >= want) {
          const t = (want - walked) / (l || 1);
          px += (qx - px) * t; py += (qy - py) * t; pz += (qz - pz) * t;
          walked = want;
          break;
        }
        walked += l;
        px = qx; py = qy; pz = qz;
        k = kk;
        used++;
      }
      if (used >= m.histN && walked < want) {
        // 道が足りない（始まり）: 後ろへまっすぐ伸ばす
        const b = fwd(m.yaw);
        const extra = want - walked;
        px -= b.x * extra; pz -= b.z * extra;
        walked = want;
      }
      const u = i / (n - 1);
      // 尾の持ち上げ（尾の叩きつけの溜め）
      const lift = m.tailLift * 8 * Math.max(0, u - 0.55) / 0.45;
      out.push({ x: px, y: py + lift, z: pz, r: nodeRadius(u), part: nodePart(i, n) });
    }
    m.nodes = out;
  }

  /** 状態の要約（検査・リプレイの照合） */
  hash(): string {
    const s = this.ship, m = this.mon;
    const r = (v: number): number => Math.round(v * 1000);
    return [this.tick, r(s.x), r(s.z), r(s.yaw), r(s.speed), s.hull, r(m.x), r(m.z), r(m.y), m.hp, m.state, this.rng.state].join(',');
  }
}

/** 操縦の自動化（検査用）: 相手を横腹に捉えて大砲、正面なら槍、潜ったら爆雷。警告を見たら全速で離れる */
export function navalBot(sim: NavalSim): NavalInput {
  const s = sim.ship, m = sim.mon;
  const input: NavalInput = { ...IDLE_INPUT };
  const dx = m.x - s.x, dz = m.z - s.z;
  const d = Math.hypot(dx, dz);
  const toMon = Math.atan2(dx, dz);
  const danger = m.state === 'riseWarn' || m.state === 'chargeWind' || m.state === 'jetWind' || m.state === 'whirlWind' || m.state === 'whirl' || m.state === 'tailWind';
  // 突進の溜め: 止まると、船の先を狙った筋が舳先の前を抜ける
  const wantGear = m.state === 'chargeWind' ? 1 : danger ? 4 : 3;
  if (s.gear < wantGear) input.throttle = 1;
  else if (s.gear > wantGear) input.throttle = -1;
  // 舷側を向ける: 相手へ向かう角から 80° ずらす（離れすぎたら寄る・近すぎたら離れる）
  const off = d > 50 ? 0.6 : d < 28 ? 2.1 : 1.5;
  let want = toMon + off;
  // 突き上げの泡: 舵はそのまま全速で抜ける。渦潮: 芯から離れる。水流: 筋から横へ逃げる
  if (m.state === 'riseWarn') want = s.yaw;
  if (m.state === 'whirl' || m.state === 'whirlWind') want = Math.atan2(s.x - m.ax, s.z - m.az);
  if (m.state === 'jetWind' || m.state === 'chargeWind') {
    const aim = m.state === 'jetWind' ? m.ayaw : m.yaw;
    // 筋に直角の 2 つの向きのうち、いまの向きに近い方（大きく回ると、筋を横切ってしまう）
    want = Math.abs(wrap(aim + Math.PI / 2 - s.yaw)) < Math.PI / 2 ? aim + Math.PI / 2 : aim - Math.PI / 2;
    if (m.state === 'chargeWind' && sim.tick >= s.spearAt && Math.abs(wrap(toMon - s.yaw)) < 0.3) want = toMon; // 正面に捉えていれば槍で止める
  }
  if (m.state === 'tailWind') want = Math.atan2(s.x - m.ax, s.z - m.az);
  // 海の外周と小島へ寄りすぎたら、内へ戻る
  const ahead = { x: s.x + Math.sin(s.yaw) * 30, z: s.z + Math.cos(s.yaw) * 30 };
  if (Math.hypot(ahead.x, ahead.z) > SEA_RADIUS - 20) want = Math.atan2(-s.x, -s.z);
  for (const isl of ISLETS) if (Math.hypot(ahead.x - isl.x, ahead.z - isl.z) < isl.r + 10) want = Math.atan2(s.x - isl.x, s.z - isl.z) + 0.8;
  const err = wrap(want - s.yaw);
  input.rudder = clamp(-err * 2, -1, 1);
  const side = sim.cannonSide();
  input.cannon = sim.tick >= s.cannonAt[side < 0 ? 0 : 1] && !!sim.cannonTarget(side);
  input.harpoon = sim.tick >= s.spearAt && !!sim.spearTarget();
  input.charge = (m.state === 'under' || m.state === 'riseWarn') && d < 16 && s.speed > 5 && sim.tick >= s.chargeAt && s.charges > 0;
  input.repair = s.hull < s.maxHull * 0.35 && s.repairs > 0 && !danger && d > 40;
  return input;
}
