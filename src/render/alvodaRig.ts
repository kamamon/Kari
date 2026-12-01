// 瀑鰭獣アルヴォーダの体（v0.89.0。docs/spec.md の 37 章）。
// 体と動きは、ChatGPT のモデル V1（Pull Request #60。tools/alvoda。npm run alvoda:build が作る GLB。106 関節・41 の動き）。
// もとは ChatGPT の integration/alvodaRig.ts（delvasRig.ts と同じ作り）。simulation の状態を読んで、動きと時刻を選ぶだけ（値を書き戻さない）。
// 水流の技は、当たりの判定と同じ軌道（技データの shapeTrack）の上に、水の柱を描く（見えている所と当たる所が同じ）。
// 足したもの（Claude）: 水流の柱の太さの揺れと先のしぶき・潜っている間の水面の波の輪と、入る時・出る時の水しぶき（どれも描画だけ）。
import { fixLocomotion, LEG_LAYER, LegLayer, LOCO_FIX } from './locoFix';
import { AnimationMixer, type AnimationAction, Color, CylinderGeometry, DoubleSide, Group, LoopOnce, Mesh, MeshBasicMaterial, MeshStandardMaterial, type Object3D, RingGeometry, SkinnedMesh, SphereGeometry, Vector3 } from 'three';
import { GLTFLoader, type GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { assetUrl } from '../core/assets';
import { renderTick } from '../game/action';
import { activeControl } from '../game/ailment';
import { monsterSubmerged, type MonsterState } from '../game/monster';
import { trackSegment } from '../game/tracks';
import type { MonsterRig, MonsterRigCtx } from './monsterRig';

export const ALVODA_MODEL = 'assets/models/monsters/alvoda_game.glb';
/** 歩き・走りの 1 周で進む距離 (m)。足が滑らないように、進んだ距離で動きを送る（ChatGPT の値） */
/** 歩幅は、直した動き（locoFix.ts）を測った値（足が地面で止まる。v0.116.0） */
const STRIDE: Record<string, number> = { av_walk: 1.56, av_run: 2.32, av_limp: 0.83 };
/** 気絶の動きの長さ（tick。追従の表 states.stun と同じ） */
const STUN_TICKS = 144;
/** 水の柱を描く技（動きの名前） */
const JETS = new Set(['av_water_jet', 'av_water_sweep_l', 'av_water_sweep_r']);
/** 潜っている間の水面の波の輪の数と、1 つが広がり切るまでの秒 */
const RIPPLES = 3;
const RIPPLE_SEC = 1.6;

let cached: Promise<GLTF> | null = null;
function load(): Promise<GLTF> {
  if (!cached) cached = new GLTFLoader().loadAsync(assetUrl(ALVODA_MODEL)).catch((e) => { cached = null; throw e; });
  return cached;
}
/** モデルが読めなければ出発を始めない。 */
export async function preloadAlvoda(): Promise<void> { await load(); }

const UP = new Vector3(0, 1, 0);

/** 壊すと縮む骨（部位の id → [骨の名前, 縮める割合]）。背鰭と尾鰭は、条ごとに違う割合 = 裂けて、ぎざぎざに低くなる */
const BREAK_SCALE: [string, [string, number][]][] = [
  ['fin', [0.92, 0.7, 0.5, 0.66, 0.4, 0.58, 0.46, 0.7, 0.56, 0.8, 0.95].map((k, i) => [`fin_${String(i + 1).padStart(2, '0')}`, k] as [string, number])],
  ['tail', [0.8, 0.52, 0.7, 0.42, 0.64, 0.5, 0.78].map((k, i) => [`caudal_${String(i + 1).padStart(2, '0')}`, k] as [string, number])],
  ['head', [['brow_l', 0.5], ['brow_r', 0.5]]],
  ['sac', [['sac_l', 0.72], ['sac_r', 0.72]]],
  ['claw_l', [1, 2, 3, 4].map((n) => [`fore_claw_${n}_l`, 0.58] as [string, number])],
  ['claw_r', [1, 2, 3, 4].map((n) => [`fore_claw_${n}_r`, 0.58] as [string, number])],
];

export class AlvodaRig implements MonsterRig {
  readonly root = new Group();
  private readonly pending = new Mesh(new SphereGeometry(0.5, 12, 8), new MeshStandardMaterial({ color: 0x777777 }));
  private mixer: AnimationMixer | null = null;
  /** 突進などの間、脚を走りの動きへ寄せる（v0.116.0。locoFix.ts） */
  private legLayer: LegLayer | null = null;
  private clips = new Map<string, AnimationAction>();
  private current: AnimationAction | null = null;
  private readonly mats = new Map<MeshStandardMaterial, { emissive: Color; color: Color }>();
  private readonly bones = new Map<string, Object3D>();
  private readonly beam = new Mesh(new CylinderGeometry(0.62, 0.22, 1, 18, 1, true), new MeshBasicMaterial({ color: 0xa9e7f9, transparent: true, opacity: 0.62, depthWrite: false, side: DoubleSide }));
  private readonly core = new Mesh(new CylinderGeometry(0.3, 0.12, 1, 14), new MeshBasicMaterial({ color: 0xe2f9ff, transparent: true, opacity: 0.85, depthWrite: false }));
  private readonly ripples: Mesh[] = [];
  private last: Vector3 | null = null;
  private cycle = 0;
  private flash = 0;
  private wasUnder = false;
  private sprayClock = 0;

  constructor() {
    this.pending.position.y = 1;
    this.root.add(this.pending);
    const fx = new Group();
    fx.name = 'alvoda-water-fx';
    this.beam.visible = this.core.visible = false;
    this.beam.frustumCulled = this.core.frustumCulled = false;
    fx.add(this.beam, this.core);
    for (let i = 0; i < RIPPLES; i++) {
      const r = new Mesh(new RingGeometry(0.92, 1, 48), new MeshBasicMaterial({ color: 0xd9fcff, transparent: true, opacity: 0, side: DoubleSide, depthWrite: false }));
      r.rotation.x = -Math.PI / 2;
      r.visible = false;
      r.renderOrder = 3;
      this.ripples.push(r);
      fx.add(r);
    }
    // 水の柱と波の輪は、体の座標（体からの位置 = 判定の軌道と同じ座標）で置く。動きの骨には付けない
    this.root.add(fx);
    // 読み込んだ場面を、この体のものにする（27 万三角形を複製しない）。次の個体は、あらためて読む
    const owned = load();
    cached = null;
    void owned.then((g) => {
      g.scene.traverse((o) => {
        if (o.name) this.bones.set(o.name, o);
        if (!(o instanceof Mesh)) return;
        o.castShadow = true;
        o.receiveShadow = true;
        if (o instanceof SkinnedMesh) o.frustumCulled = false;
        for (const mat of Array.isArray(o.material) ? o.material : [o.material]) {
          if (mat instanceof MeshStandardMaterial && !this.mats.has(mat)) this.mats.set(mat, { emissive: mat.emissive.clone(), color: mat.color.clone() });
        }
      });
      this.root.remove(this.pending);
      this.pending.geometry.dispose();
      this.pending.material.dispose();
      this.root.add(g.scene);
      this.mixer = new AnimationMixer(g.scene); this.legLayer = new LegLayer(g.scene, g.animations, LEG_LAYER.alvoda!);
      // v0.116.0（D-225）: 歩き・走りの足の運びを直す（地面の足が後ろへ下がる向きへ。src/render/locoFix.ts）
      fixLocomotion(g.animations, LOCO_FIX.alvoda);
      for (const c of g.animations) this.clips.set(c.name, this.mixer.clipAction(c));
      this.root.userData.ready = true;
    }).catch((e) => { this.root.userData.assetError = String(e); console.error('Alvoda model missing or invalid', e); });
  }

  hitFlash(_partIndex: number): void { this.flash = 0.12; }

  update(m: MonsterState, c: MonsterRigCtx): void {
    const p = new Vector3(m.pos.x, m.pos.y, m.pos.z);
    const moved = this.last ? Math.hypot(p.x - this.last.x, p.z - this.last.z) : 0;
    this.last = p;
    this.cycle += moved;
    if (!this.mixer) return;
    let name = 'av_idle';
    let tick = c.time * 60;
    let loop = true;
    const ail = m.ailments.ticks;
    const control = String(activeControl(m.ailments));
    if (m.dead) { name = 'av_death'; tick = m.deadTicks; loop = false; }
    else if (m.captured) { name = 'av_capture'; tick = 139; loop = false; }
    else if (m.staggerTicks > 0 && m.staggerKind) {
      name = m.staggerKind === 'topple' ? 'av_topple' : 'av_flinch_body';
      const dur = this.clips.get(name)?.getClip().duration ?? 0.9;
      tick = (1 - m.staggerTicks / Math.max(1, m.staggerTotal)) * dur * 60;
      loop = false;
    } else if (m.trapTicks > 0) name = 'av_trap';
    else if (control === 'para' || control === 'paralysis') name = 'av_paralysis';
    else if (ail.stun > 0) { name = 'av_stun'; tick = ail.stun % STUN_TICKS; }
    else if (m.asleep || ail.sleep > 0) name = 'av_sleep';
    else if (m.action) { name = m.action.def.clip; tick = Math.max(0, renderTick(m.action, c.alpha)); loop = false; }
    else if (moved > 0.001) {
      const speed = moved / Math.max(c.dt, 0.001);
      name = m.roam?.limping ? 'av_limp' : speed > 4 ? 'av_run' : 'av_walk';
      tick = (this.cycle / STRIDE[name]!) * (this.clips.get(name)?.getClip().duration ?? 1) * 60;
    }
    const action = this.clips.get(name) ?? this.clips.get('av_idle');
    if (!action) return;
    if (this.current !== action) {
      this.current?.stop();
      this.current = action;
      action.reset().setLoop(LoopOnce, 1);
      action.clampWhenFinished = true;
      action.play();
    }
    const duration = action.getClip().duration;
    action.enabled = true;
    action.paused = false;
    action.time = loop ? (tick / 60) % duration : Math.min(duration - 0.00001, Math.max(0, tick / 60));
    this.mixer.update(0); this.legLayer?.apply(m.action?.def.clip ?? null, moved, c.dt, this.cycle);

    // 水流: 当たりの判定が出ている間、その軌道（技データの shapeTrack）の上に、水の柱を描く
    this.beam.visible = this.core.visible = false;
    const run = m.action;
    if (run && !m.dead && JETS.has(name)) {
      const hw = run.def.hitWindows.find((w) => tick >= w.from && tick < w.to);
      const tr = hw ? c.content.tracks.get(hw.shapeTrack) : undefined;
      if (tr) {
        // 軌道は、体からの座標（+Z 前）。水の柱も、体の子として同じ座標で置く
        const seg = trackSegment(tr, tick);
        const a = new Vector3(seg.a.x, seg.a.y, seg.a.z), b = new Vector3(seg.b.x, seg.b.y, seg.b.z), d = b.clone().sub(a), len = d.length();
        if (len > 1e-5) {
          const wob = 1 + 0.08 * Math.sin(c.time * 37);
          for (const [mesh, k] of [[this.beam, wob], [this.core, 1]] as const) {
            mesh.position.copy(a).addScaledVector(d, 0.5);
            mesh.quaternion.setFromUnitVectors(UP, d.clone().normalize());
            mesh.scale.set(k, len, k);
            mesh.visible = true;
          }
          // 先に、しぶき
          this.sprayClock += c.dt;
          if (c.fx && this.sprayClock >= 0.06) {
            this.sprayClock = 0;
            const cs = Math.cos(m.yaw), sn = Math.sin(m.yaw);
            c.fx.puff(m.pos.x + b.x * cs + b.z * sn, m.pos.y + Math.max(0.2, b.y), m.pos.z - b.x * sn + b.z * cs, 2);
          }
        }
      }
    }

    // 潜っている間（技データの burrow）: 体の真上の水面に、波の輪。入る時・出る時に、水しぶき
    const under = monsterSubmerged(m);
    for (const [i, r] of this.ripples.entries()) {
      const u = (c.time / RIPPLE_SEC + i / RIPPLES) % 1;
      r.visible = under;
      if (!under) continue;
      r.position.set(0, 0.16, 0);
      r.scale.setScalar(0.8 + 2.6 * u);
      (r.material as MeshBasicMaterial).opacity = 0.7 * (1 - u);
    }
    if (under !== this.wasUnder && c.fx && m.action) {
      c.fx.footfall(m.pos.x, m.pos.y, m.pos.z, 1.6);
      c.fx.puff(m.pos.x, m.pos.y + 0.4, m.pos.z, 4);
    }
    this.wasUnder = under;

    // 壊した部位の見た目（v0.92.0）: 骨を縮める（動きは、回転と位置だけを動かすので、縮めたままになる）。当たりは変えない。
    //   背鰭 = 条が不ぞろいに折れて低くなる・尾鰭 = 条が折れて小さくなる・頭 = 目の上のとげが折れる・前脚 = 爪が欠ける・貯水嚢 = しぼむ
    // 鰭の膜は、色もくすむ（背鰭 = 素材 fin、尾鰭 = finblue）
    const broken = (id: string): boolean => { const i = m.def.parts.findIndex((q) => q.id === id); return i >= 0 && !!m.parts[i]?.broken; };
    const fin = broken('fin'), tail = broken('tail');
    for (const [id, list] of BREAK_SCALE) {
      const on = broken(id);
      for (const [bone, k] of list) this.bones.get(bone)?.scale.setScalar(on ? k : 1);
    }
    this.flash = Math.max(0, this.flash - c.dt);
    for (const [mat, base] of this.mats) {
      if (mat.name === 'fin') mat.color.copy(base.color).multiplyScalar(fin ? 0.62 : 1);
      else if (mat.name === 'finblue') mat.color.copy(base.color).multiplyScalar(tail ? 0.62 : 1);
      mat.emissive.setRGB(base.emissive.r + this.flash * 1.5, base.emissive.g + this.flash * 0.7, base.emissive.b + this.flash * 0.3);
    }
  }
}
