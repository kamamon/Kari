// 沼呑蛙グラボッグの体（v0.109.0。docs/spec.md の 45 章）。
// 体は、利用者が Hi3D で作ったモデルに、Claude が骨 33 本・34 の動きを付けたもの（tools/grabog。npm run grabog:build が作る GLB）。
// 作りは borgamRig.ts と同じで、simulation の状態を読んで、動き（clip）と時刻を選ぶだけ（値を書き戻さない）。
// 足したもの: 鳴き袋を壊すと、しぼんだ形（骨を縮める）。命中の光。
import { AnimationMixer, type AnimationAction, Color, Group, LoopOnce, Mesh, MeshStandardMaterial, type Object3D, SkinnedMesh, SphereGeometry, Vector3 } from 'three';
import { GLTFLoader, type GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { assetUrl } from '../core/assets';
import { renderTick } from '../game/action';
import { activeControl } from '../game/ailment';
import type { MonsterState } from '../game/monster';
import type { MonsterRig, MonsterRigCtx } from './monsterRig';

export const GRABOG_MODEL = 'assets/models/monsters/grabog_game.glb';
/** 歩き・跳ねの 1 周で進む距離 (m)。tools/grabog/build_grabog.py の STRIDE と同じ。足が滑らないように、進んだ距離で動きを送る */
const STRIDE: Record<string, number> = { gb_limp: 1.235, gb_walk: 1.765, gb_trot: 3.4, gb_sprint: 4.8 }; // v0.116.0: 足が地面で止まる歩み（tools/gaitkit.py）
/** 気絶の動きの長さ（tick。追従の表 states.stun と同じ） */
const STUN_TICKS = 144;
/** 壊した鳴き袋の大きさ（骨の倍率に掛ける） */
const BROKEN_SAC = 0.8;

let cached: Promise<GLTF> | null = null;
function load(): Promise<GLTF> {
  if (!cached) cached = new GLTFLoader().loadAsync(assetUrl(GRABOG_MODEL)).catch((err) => { cached = null; throw err; });
  return cached;
}
/** モデルが読めなければ出発を始めない。 */
export async function preloadGrabog(): Promise<void> { await load(); }

export class GrabogRig implements MonsterRig {
  readonly root = new Group();
  private readonly pending = new Mesh(new SphereGeometry(0.5, 12, 8), new MeshStandardMaterial({ color: 0x777777 }));
  private model: Group | null = null;
  private mixer: AnimationMixer | null = null;
  private clips = new Map<string, AnimationAction>();
  private active: AnimationAction | null = null;
  private cycle = 0;
  private lastPos: Vector3 | null = null;
  private flash = 0;
  private readonly mats: { mat: MeshStandardMaterial; base: Color }[] = [];
  private throat: Object3D | null = null;

  constructor() {
    this.pending.position.y = 1.6;
    this.root.add(this.pending);
    // 読み込んだ場面を、この体のものにする（20 万三角形を複製しない）。次の個体は、あらためて読む
    const owned = load();
    cached = null;
    void owned.then((g) => {
      const model = g.scene;
      model.traverse((o) => {
        if (o.name === 'throat') this.throat = o;
        if (!(o instanceof Mesh)) return;
        o.castShadow = true;
        o.receiveShadow = true;
        if (o instanceof SkinnedMesh) o.frustumCulled = false;
        for (const mat of Array.isArray(o.material) ? o.material : [o.material]) {
          if (!(mat instanceof MeshStandardMaterial) || this.mats.some((x) => x.mat === mat)) continue;
          this.mats.push({ mat, base: mat.emissive.clone() });
        }
      });
      this.root.remove(this.pending);
      this.pending.geometry.dispose();
      this.pending.material.dispose();
      this.model = model;
      this.root.add(model);
      this.mixer = new AnimationMixer(model);
      for (const clip of g.animations) this.clips.set(clip.name, this.mixer.clipAction(clip));
      this.root.userData.ready = true;
    }).catch((e) => { this.root.userData.assetError = String(e); console.error('Grabog model missing or invalid', e); });
  }

  hitFlash(_partIndex: number): void { this.flash = 0.12; }

  update(m: MonsterState, c: MonsterRigCtx): void {
    const p = new Vector3(m.pos.x, m.pos.y, m.pos.z);
    const moved = this.lastPos ? Math.hypot(p.x - this.lastPos.x, p.z - this.lastPos.z) : 0;
    this.lastPos = p;
    this.cycle += moved;
    if (!this.mixer || !this.model) return;
    let name = 'gb_idle';
    let tick = 0;
    let loop = true;
    const ail = m.ailments.ticks;
    const control = String(activeControl(m.ailments));
    if (m.dead) { name = 'gb_death'; tick = m.deadTicks; loop = false; }
    else if (m.captured) { name = 'gb_capture'; tick = 139; loop = false; }
    else if (m.staggerTicks > 0 && m.staggerKind) {
      name = m.staggerKind === 'topple' ? 'gb_topple' : 'gb_flinch_body';
      const dur = this.clips.get(name)?.getClip().duration ?? 0.9;
      tick = (1 - m.staggerTicks / Math.max(1, m.staggerTotal)) * dur * 60;
      loop = false;
    } else if (m.trapTicks > 0) { name = 'gb_trap'; tick = c.time * 60; }
    else if (control === 'para' || control === 'paralysis') { name = 'gb_paralysis'; tick = c.time * 60; }
    else if (ail.stun > 0) { name = 'gb_stun'; tick = ail.stun % STUN_TICKS; }
    else if (m.asleep || ail.sleep > 0) { name = 'gb_sleep'; tick = c.time * 60; }
    else if (m.action) { name = m.action.def.clip; tick = Math.max(0, renderTick(m.action, c.alpha)); loop = false; }
    else if (moved > 0.001) {
      const speed = moved / Math.max(c.dt, 0.001);
      name = m.roam?.limping ? 'gb_limp' : speed > 5.4 ? 'gb_sprint' : speed > 3.6 ? 'gb_trot' : 'gb_walk';
      tick = (this.cycle / STRIDE[name]!) * (this.clips.get(name)?.getClip().duration ?? 1) * 60;
    } else tick = c.time * 60;
    const action = this.clips.get(name) ?? this.clips.get('gb_idle');
    if (!action) return;
    if (this.active !== action) {
      this.active?.stop();
      this.active = action;
      action.reset().setLoop(LoopOnce, 1);
      action.clampWhenFinished = true;
      action.play();
    }
    const duration = action.getClip().duration;
    action.enabled = true;
    action.paused = false;
    action.time = loop ? (tick / 60) % duration : Math.min(duration - 0.00001, Math.max(0, tick / 60));
    this.throat?.scale.set(1, 1, 1); // 動きが鳴き袋の倍率を書かない時も、前のフレームの縮みを持ち越さない
    this.mixer.update(0);

    // 壊した鳴き袋は、しぼんだ形（動きの倍率に掛ける。動きが毎フレーム倍率を書くので、その後に掛ける）
    const sac = m.def.parts.findIndex((x) => x.id === 'throat');
    if (this.throat && sac >= 0 && m.parts[sac]?.broken) this.throat.scale.multiplyScalar(BROKEN_SAC);
    this.flash = Math.max(0, this.flash - c.dt);
    for (const { mat, base } of this.mats) mat.emissive.setRGB(base.r + this.flash * 2, base.g + this.flash * 0.8, base.b + this.flash * 0.35);
  }
}
