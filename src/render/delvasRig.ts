// 砂潜蛇デルヴァスの体（v0.88.0。docs/spec.md の 36 章）。
// 体と動きは、ChatGPT のモデル V1（Pull Request #59。tools/delvas。npm run delvas:build が作る GLB。67 関節・42 の動き）。
// もとは ChatGPT の integration/delvasRig.ts（borgamRig.ts と同じ作り）。simulation の状態を読んで、動きと時刻を選ぶだけ（値を書き戻さない）。
// 足したもの（Claude）: 砂に潜る技（技データの burrow）の間の砂煙・砂の盛り上がりの筋（体が見えない間も、どこを進んでいるかが分かる）と、
// 地面を割って出る時の土ぼこり。どれも描画だけ（当たりは変えない）。
// v0.103.0（D-212。docs/spec.md の 36.9）から、体の形と絵は、利用者が Hi3D で作ったモデル（delvas_hi3d.glb。tools/delvas/hi3d_build.py が、
// 同じ骨 67・動き 42 へ付けたもの）。読めなければ、これまでの体（delvas_game.glb）で続ける。`?delvas=classic` で、これまでの体。
import { fixLocomotion, LEG_LAYER, LegLayer, LOCO_FIX } from './locoFix';
import { AnimationMixer, type AnimationAction, Color, Group, InstancedMesh, LoopOnce, Matrix4, Mesh, MeshStandardMaterial, type Object3D, Quaternion, SkinnedMesh, SphereGeometry, Vector3 } from 'three';
import { GLTFLoader, type GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { assetUrl } from '../core/assets';
import { renderTick } from '../game/action';
import { activeControl } from '../game/ailment';
import { monsterBuried, type MonsterState } from '../game/monster';
import type { MonsterRig, MonsterRigCtx } from './monsterRig';

export const DELVAS_MODEL = 'assets/models/monsters/delvas_game.glb';
/** 利用者の Hi3D のモデルを、同じ骨と動きへ付けたもの（npm run delvas:build が作る。v0.99.0） */
export const DELVAS_HI3D_MODEL = 'assets/models/monsters/delvas_hi3d.glb';
/** 歩き・走りの 1 周で進む距離 (m)。足が滑らないように、進んだ距離で動きを送る（ChatGPT の値） */
/** 歩幅は、直した動き（locoFix.ts）を測った値（足が地面で止まる。v0.116.0） */
const STRIDE: Record<string, number> = { dv_walk: 1.08, dv_run: 1.57, dv_limp: 0.59 };
/** 気絶の動きの長さ（tick。追従の表 states.stun と同じ） */
const STUN_TICKS = 144;
/** 砂煙を出す間隔（秒）。潜っている間と、潜る前・出る時 */
const SAND_EVERY = 0.07;
/** 砂の盛り上がり（潜って進む筋）: 数・残る秒・高さ (m)・足す間隔（秒）。体の前 4.2m（頭）と、体の真ん中の上に 1 つずつ */
const MOUNDS = 44;
const MOUND_LIFE = 1.5;
const MOUND_HEIGHT = 0.36;
const MOUND_EVERY = 0.08;
/** 潜る前・出た後の、盛り上がりを足す tick（潜る少し前から盛り上がり、出た後は足さない） */
const MOUND_LEAD = 8;
/**
 * 砂に体を沈めて休む間（技データの buried。v0.107.0。D-216）の、背のまわりに積もった砂（体の座標: 横・前・大きさ）。
 * 休む間は沈まずに残り、休み終わると、ふつうの盛り上がりと同じように沈む
 */
const REST_PILES: readonly (readonly [number, number, number])[] = [
  [0, 4.1, 1.0], [0.6, 3.3, 0.75], [-0.6, 3.3, 0.75],
  ...[2.6, 1.85, 1.1, 0.35, -0.4, -1.15, -1.9, -2.65].flatMap((z, i) => [[1.0 + 0.08 * (i % 2), z, 0.62], [-1.0 - 0.08 * ((i + 1) % 2), z, 0.62]] as [number, number, number][]),
  [0, -3.4, 0.8], [0.25, -4.3, 0.65], [-0.2, -5.1, 0.55],
];
/** 積もった砂の高さ（太さに掛ける）: 潜って進む時の盛り上がり（MOUND_HEIGHT）より平たい */
const PILE_HEIGHT = 0.2;
/** 積もった砂を保つ年齢（秒）: 盛り上がりきって、まだ沈み始めない所 */
const PILE_HOLD = 0.3;
/** 休む間から、技が途切れて（怯み・討伐）地上の姿へ移る時に、前の姿から混ぜる秒（一瞬で砂から跳ね出さない） */
const UNBURY_BLEND = 0.3;

/** どちらの体を使うか。`?delvas=classic` で、これまでの体（コードで作った形）。 */
export function delvasBody(): 'hi3d' | 'classic' {
  if (typeof window === 'undefined') return 'classic';
  return new URLSearchParams(window.location.search).get('delvas') === 'classic' ? 'classic' : 'hi3d';
}
/** 読めた体（検査と素材ビューア用）: 'none' = まだ */
export let delvasBodyLoaded: 'none' | 'hi3d' | 'classic' = 'none';

let cached: Promise<GLTF> | null = null;
function load(): Promise<GLTF> {
  if (!cached) {
    const loader = new GLTFLoader();
    const classic = (): Promise<GLTF> => loader.loadAsync(assetUrl(DELVAS_MODEL)).then((g) => { delvasBodyLoaded = 'classic'; return g; });
    cached = (delvasBody() === 'hi3d'
      ? loader.loadAsync(assetUrl(DELVAS_HI3D_MODEL)).then((g) => { delvasBodyLoaded = 'hi3d'; return g; }).catch((e: unknown) => {
        console.warn('デルヴァスの Hi3D モデルを読めません。これまでの体で続けます:', e);
        return classic();
      })
      : classic()).catch((e) => { cached = null; throw e; });
  }
  return cached;
}
/** モデルが読めなければ出発を始めない。 */
export async function preloadDelvas(): Promise<void> { await load(); }

/** 壊すと縮む骨（部位の id → 骨の名前）。頭 = 目の上の角、前脚 = 掘爪の先。
 *  背殻は、骨ではなく、形の入れ替え（v0.92.0）: 背の稜のとげ（材質 crest）を隠して、折れた切り株（crest_broken）を出し、背殻の上の鱗板（shell）を暗くする */
function breakBones(part: string): string[] {
  if (part === 'head') return ['brow_l', 'brow_r'];
  if (part === 'claw_l' || part === 'claw_r') return [1, 2, 3, 4].map((n) => `claw_${n}_${part.slice(-1)}`);
  return [];
}

/** 壊した背殻の鱗板の色（もとの色に掛ける）。表面がはがれて、暗い下地が出た感じ */
const BACK_BROKEN_TINT = 0.5;

const MOUND_M = new Matrix4();
const MOUND_P = new Vector3();
const MOUND_Q = new Quaternion();
const MOUND_S = new Vector3();

export class DelvasRig implements MonsterRig {
  readonly root = new Group();
  private readonly pending = new Mesh(new SphereGeometry(0.5, 12, 8), new MeshStandardMaterial({ color: 0x777777 }));
  private mixer: AnimationMixer | null = null;
  /** 突進などの間、脚を走りの動きへ寄せる（v0.116.0。locoFix.ts） */
  private legLayer: LegLayer | null = null;
  private clips = new Map<string, AnimationAction>();
  private current: AnimationAction | null = null;
  private readonly bones = new Map<string, Object3D>();
  private readonly mats = new Map<MeshStandardMaterial, Color>();
  /** 背殻の稜のとげ（壊す前）と、折れた切り株（壊した後）。モデルの材質の名前で見分ける */
  private readonly crest: Object3D[] = [];
  private readonly crestBroken: Object3D[] = [];
  /** 背殻の上の鱗板（材質 shell）と、もとの色。壊すと、暗くする */
  private shell: { mat: MeshStandardMaterial; color: Color } | null = null;
  /** Hi3D の体: 背殻を壊した形のモーフ（back_broken。鱗板を下げる）を持つ形と、その番号 */
  private readonly backMorph: { mesh: Mesh; index: number }[] = [];
  private last: Vector3 | null = null;
  private cycle = 0;
  private flash = 0;
  private sandClock = 0;
  private wasUnder = false;
  /** 砂の盛り上がり。体に付いて動かないので、シーンへ直に置く */
  readonly extras: Group[] = [];
  private readonly moundMesh: InstancedMesh;
  private readonly mounds: { x: number; y: number; z: number; r: number; age: number; hold?: boolean; h?: number }[] = [];
  /** 砂に沈めて休んでいたか（前のフレーム）と、休む間から外れた時に混ぜる前の動き */
  private wasBuried = false;
  private fadeFrom: { action: AnimationAction; left: number } | null = null;
  private moundClock = 0;
  private moundSeed = 0;

  constructor() {
    this.pending.position.y = 1;
    this.root.add(this.pending);
    // 砂の盛り上がり: 半球を平たくしたもの。1 回で描く
    this.moundMesh = new InstancedMesh(new SphereGeometry(1, 20, 7, 0, Math.PI * 2, 0, Math.PI / 2), new MeshStandardMaterial({ color: 0xb49b68, roughness: 1, metalness: 0 }), MOUNDS);
    this.moundMesh.name = 'delvas-sand-mound';
    this.moundMesh.count = 0;
    this.moundMesh.frustumCulled = false;
    this.moundMesh.receiveShadow = true;
    const trail = new Group();
    trail.add(this.moundMesh);
    this.extras.push(trail);
    // 読み込んだ場面を、この体のものにする（18 万三角形を複製しない）。次の個体は、あらためて読む
    const owned = load();
    cached = null;
    void owned.then((g) => {
      g.scene.traverse((o) => {
        if (o.name) this.bones.set(o.name, o);
        if (!(o instanceof Mesh)) return;
        o.castShadow = true;
        o.receiveShadow = true;
        if (o instanceof SkinnedMesh) o.frustumCulled = false;
        const bm = o.morphTargetDictionary?.back_broken;
        if (bm !== undefined && o.morphTargetInfluences) this.backMorph.push({ mesh: o, index: bm });
        for (const mat of Array.isArray(o.material) ? o.material : [o.material]) {
          if (mat instanceof MeshStandardMaterial && !this.mats.has(mat)) this.mats.set(mat, mat.emissive.clone());
          if (mat.name === 'shell' && mat instanceof MeshStandardMaterial && !this.shell) this.shell = { mat, color: mat.color.clone() };
          if (mat.name === 'crest') this.crest.push(o);
          if (mat.name === 'crest_broken') { this.crestBroken.push(o); o.visible = false; }
        }
      });
      this.root.remove(this.pending);
      this.pending.geometry.dispose();
      this.pending.material.dispose();
      this.root.add(g.scene);
      this.mixer = new AnimationMixer(g.scene); this.legLayer = new LegLayer(g.scene, g.animations, LEG_LAYER.delvas!);
      // v0.116.0（D-225）: 歩き・走りの足の運びを直す（地面の足が後ろへ下がる向きへ。src/render/locoFix.ts）
      fixLocomotion(g.animations, LOCO_FIX.delvas);
      for (const c of g.animations) this.clips.set(c.name, this.mixer.clipAction(c));
      this.root.userData.ready = true;
    }).catch((e) => { this.root.userData.assetError = String(e); console.error('Delvas model missing or invalid', e); });
  }

  hitFlash(_partIndex: number): void { this.flash = 0.12; }

  update(m: MonsterState, c: MonsterRigCtx): void {
    const p = new Vector3(m.pos.x, m.pos.y, m.pos.z);
    const moved = this.last ? Math.hypot(p.x - this.last.x, p.z - this.last.z) : 0;
    this.last = p;
    this.cycle += moved;
    if (!this.mixer) return;
    let name = 'dv_idle';
    let tick = c.time * 60;
    let loop = true;
    const ail = m.ailments.ticks;
    const control = String(activeControl(m.ailments));
    if (m.dead) { name = 'dv_death'; tick = m.deadTicks; loop = false; }
    else if (m.captured) { name = 'dv_capture'; tick = 139; loop = false; }
    else if (m.staggerTicks > 0 && m.staggerKind) {
      name = m.staggerKind === 'topple' ? 'dv_topple' : 'dv_flinch_body';
      const dur = this.clips.get(name)?.getClip().duration ?? 0.9;
      tick = (1 - m.staggerTicks / Math.max(1, m.staggerTotal)) * dur * 60;
      loop = false;
    } else if (m.trapTicks > 0) name = 'dv_trap';
    else if (control === 'para' || control === 'paralysis') name = 'dv_paralysis';
    else if (ail.stun > 0) { name = 'dv_stun'; tick = ail.stun % STUN_TICKS; }
    else if (m.asleep || ail.sleep > 0) name = 'dv_sleep';
    else if (m.action) { name = m.action.def.clip; tick = Math.max(0, renderTick(m.action, c.alpha)); loop = false; }
    else if (moved > 0.001) {
      const speed = moved / Math.max(c.dt, 0.001);
      name = m.roam?.limping ? 'dv_limp' : speed > 4 ? 'dv_run' : 'dv_walk';
      tick = (this.cycle / STRIDE[name]!) * (this.clips.get(name)?.getClip().duration ?? 1) * 60;
    }
    const action = this.clips.get(name) ?? this.clips.get('dv_idle');
    if (!action) return;
    if (this.current !== action) {
      // 砂に沈めて休む間に、技が途切れた（怯み・転倒・討伐）: 前の姿から、少しの間で混ぜる
      if (this.wasBuried && this.current && !monsterBuried(m)) {
        this.fadeFrom?.action.stop();
        this.fadeFrom = { action: this.current, left: UNBURY_BLEND };
      } else this.current?.stop();
      this.current = action;
      action.reset().setLoop(LoopOnce, 1);
      action.clampWhenFinished = true;
      action.play();
    }
    const duration = action.getClip().duration;
    action.enabled = true;
    action.paused = false;
    action.time = loop ? (tick / 60) % duration : Math.min(duration - 0.00001, Math.max(0, tick / 60));
    if (this.fadeFrom) {
      this.fadeFrom.left -= c.dt;
      if (this.fadeFrom.left <= 0) { this.fadeFrom.action.stop(); this.fadeFrom = null; action.setEffectiveWeight(1); }
      else {
        const w = this.fadeFrom.left / UNBURY_BLEND;
        this.fadeFrom.action.enabled = true;
        this.fadeFrom.action.setEffectiveWeight(w);
        action.setEffectiveWeight(1 - w);
      }
    } else action.setEffectiveWeight(1);
    this.mixer.update(0); this.legLayer?.apply(m.action?.def.clip ?? null, moved, c.dt, this.cycle);

    // 壊した所は縮む（骨。動きは、この骨の大きさを動かさないので、毎フレーム掛け直す）
    for (const [i, part] of m.def.parts.entries()) {
      const k = m.parts[i]?.broken ? 0.55 : 1;
      for (const n of breakBones(part.id)) this.bones.get(n)?.scale.setScalar(k);
      if (part.id === 'back') {
        const on = !!m.parts[i]?.broken;
        for (const o of this.crest) o.visible = !on;
        for (const o of this.crestBroken) o.visible = on;
        if (this.shell) this.shell.mat.color.copy(this.shell.color).multiplyScalar(on ? BACK_BROKEN_TINT : 1);
        for (const b of this.backMorph) b.mesh.morphTargetInfluences![b.index] = on ? 1 : 0;
      }
    }

    // 砂に潜る技: 潜る前から出るまで、頭の進む所に砂煙。出る時（潜っている区間の終わり）に、土ぼこりと揺れ
    const b = m.action?.def.burrow;
    const t = m.action?.tick ?? 0;
    const under = !!b && t >= b.from && t < b.to;
    if (b && c.fx && t >= Math.max(0, b.from - 30) && t < b.to + 10) {
      this.sandClock += c.dt;
      if (this.sandClock >= SAND_EVERY) {
        this.sandClock = 0;
        const fx = Math.sin(m.yaw), fz = Math.cos(m.yaw);
        // 頭（体の前 4m）と、胴（体の真ん中）の上に
        c.fx.puff(m.pos.x + fx * 4, m.pos.y + 0.15, m.pos.z + fz * 4, under ? 3 : 1.5);
        c.fx.puff(m.pos.x - fx * 1.5, m.pos.y + 0.15, m.pos.z - fz * 1.5, under ? 2 : 1);
      }
    }
    if (this.wasUnder && !under && c.fx && m.action) {
      const fx = Math.sin(m.yaw), fz = Math.cos(m.yaw);
      c.fx.footfall(m.pos.x + fx * 4, m.pos.y, m.pos.z + fz * 4, 1.6);
    }
    this.wasUnder = under;
    // 砂に沈めて休む（v0.107.0）: 沈む時と出る時に砂煙。休む間は、背のまわりに砂が積もっている
    const bu = m.action?.def.buried;
    const buried = monsterBuried(m) !== null;
    if (bu && c.fx && (Math.abs(t - bu.from) < 14 || Math.abs(t - bu.to) < 14)) {
      this.sandClock += c.dt;
      if (this.sandClock >= SAND_EVERY) {
        this.sandClock = 0;
        const fx = Math.sin(m.yaw), fz = Math.cos(m.yaw), lx = Math.cos(m.yaw), lz = -Math.sin(m.yaw);
        for (const [x, z] of [[0, 3.6], [1.2, 1], [-1.2, 1], [0, -2]] as const) c.fx.puff(m.pos.x + lx * x + fx * z, m.pos.y + 0.15, m.pos.z + lz * x + fz * z, 2);
      }
    }
    if (buried && !this.wasBuried) {
      const fx = Math.sin(m.yaw), fz = Math.cos(m.yaw), lx = Math.cos(m.yaw), lz = -Math.sin(m.yaw);
      for (const [x, z, r] of REST_PILES) {
        if (this.mounds.length >= MOUNDS) this.mounds.shift();
        this.mounds.push({ x: m.pos.x + lx * x + fx * z, y: m.pos.y, z: m.pos.z + lz * x + fz * z, r, age: 0, hold: true, h: PILE_HEIGHT });
      }
    }
    if (!buried) for (const q of this.mounds) q.hold = false;
    this.wasBuried = buried;
    this.updateMounds(m, c.dt, !!b && t >= Math.max(0, b.from - MOUND_LEAD) && t < b.to);

    this.flash = Math.max(0, this.flash - c.dt);
    for (const [mat, base] of this.mats) mat.emissive.setRGB(base.r + this.flash * 1.5, base.g + this.flash * 0.7, base.b + this.flash * 0.3);
  }

  /** 砂の盛り上がりを足して、古いものを沈める。digging = 潜っている（か、潜る直前） */
  private updateMounds(m: MonsterState, dt: number, digging: boolean): void {
    if (digging) {
      this.moundClock += dt;
      if (this.moundClock >= MOUND_EVERY) {
        this.moundClock = 0;
        const fx = Math.sin(m.yaw), fz = Math.cos(m.yaw);
        for (const [ahead, r] of [[4.2, 1.3], [0.6, 1.05]] as const) {
          // 左右へ少しずらす（同じ形が 1 列に並ばない）。見た目だけなので、決まった並びの数で足りる
          const k = Math.sin(++this.moundSeed * 12.9898) * 0.5;
          if (this.mounds.length >= MOUNDS) this.mounds.shift();
          this.mounds.push({ x: m.pos.x + fx * ahead + fz * k * 0.5, y: m.pos.y, z: m.pos.z + fz * ahead - fx * k * 0.5, r: r * (1 + k * 0.2), age: 0 });
        }
      }
    } else this.moundClock = MOUND_EVERY;
    let n = 0;
    for (const q of this.mounds) {
      q.age = q.hold ? Math.min(q.age + dt, PILE_HOLD) : q.age + dt;
      if (q.age >= MOUND_LIFE) continue;
      // すぐ盛り上がって、ゆっくり沈む
      const up = Math.min(1, q.age / 0.16);
      const down = 1 - Math.max(0, (q.age / MOUND_LIFE - 0.3) / 0.7);
      MOUND_M.compose(MOUND_P.set(q.x, q.y - 0.04, q.z), MOUND_Q, MOUND_S.set(q.r * (0.7 + 0.3 * up), (q.h ?? MOUND_HEIGHT) * q.r * up * down, q.r * (0.7 + 0.3 * up)));
      this.moundMesh.setMatrixAt(n++, MOUND_M);
    }
    for (let i = this.mounds.length - 1; i >= 0; i--) if (this.mounds[i]!.age >= MOUND_LIFE) this.mounds.splice(i, 1);
    this.moundMesh.count = n;
    this.moundMesh.visible = n > 0;
    if (n > 0) this.moundMesh.instanceMatrix.needsUpdate = true;
  }
}
