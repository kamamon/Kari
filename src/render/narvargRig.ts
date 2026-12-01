// ★4 の大型 = 氷鬚獣ナルヴァーグの体（v0.113.0。docs/spec.md の 48 章）。
// 体は、利用者が Hi3D で作ったモデル（A2.glb）に、Claude が骨 36 本・31 の動きを付けたもの（tools/narvarg。npm run narvarg:build が作る GLB）。
// 作りは wyvernRig.ts と同じで、simulation の状態を読んで、動き（clip）と時刻を選ぶだけ（値を書き戻さない）。
// 足したもの: 壊した尾びれは、尾びれの骨を縮めて欠けた形に。怒ると、体がうっすら青白く光る（冷気）。命中の光。
import { AnimationMixer, type AnimationAction, Color, Group, LoopOnce, Mesh, MeshStandardMaterial, type Object3D, SkinnedMesh, SphereGeometry, Vector3 } from 'three';
import { GLTFLoader, type GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { assetUrl } from '../core/assets';
import { renderTick } from '../game/action';
import { activeControl } from '../game/ailment';
import type { MonsterState } from '../game/monster';
import type { MonsterRig, MonsterRigCtx } from './monsterRig';

export const NARVARG_MODEL = 'assets/models/monsters/narvarg_game.glb';
const PRE = 'nv_';
/** 歩き・走りの 1 周で進む距離 (m)。tools/narvarg/build_narvarg.py の STRIDE と同じ。足が滑らないように、進んだ距離で動きを送る */
const STRIDE: Record<string, number> = { limp: 1.132, walk: 1.618, trot: 2.538, sprint: 3.85 };
/** 気絶の動きの長さ（tick。追従の表 states.stun と同じ） */
const STUN_TICKS = 144;
/** 壊した尾びれの骨の倍率（欠けて小さくなる） */
const BROKEN_FLUKE = 0.72;

let cached: Promise<GLTF> | null = null;
function load(): Promise<GLTF> {
  if (!cached) cached = new GLTFLoader().loadAsync(assetUrl(NARVARG_MODEL)).catch((err) => { cached = null; throw err; });
  return cached;
}
/** モデルが読めなければ出発を始めない。 */
export async function preloadNarvarg(): Promise<void> { await load(); }

export class NarvargRig implements MonsterRig {
  readonly root = new Group();
  private readonly pending = new Mesh(new SphereGeometry(0.6, 12, 8), new MeshStandardMaterial({ color: 0x777777 }));
  private model: Group | null = null;
  private mixer: AnimationMixer | null = null;
  private clips = new Map<string, AnimationAction>();
  private active: AnimationAction | null = null;
  private cycle = 0;
  private lastPos: Vector3 | null = null;
  private flash = 0;
  private glow = 0;
  private readonly mats: { mat: MeshStandardMaterial; base: Color }[] = [];
  private fluke: Object3D | null = null;

  constructor() {
    this.pending.position.y = 2.0;
    this.root.add(this.pending);
    // 読み込んだ場面を、この体のものにする（20 万三角形を複製しない）。次の個体は、あらためて読む
    const owned = load();
    cached = null;
    void owned.then((g) => {
      const model = g.scene;
      model.traverse((o) => {
        if (o.name === 'fluke') this.fluke = o;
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
    }).catch((e) => { this.root.userData.assetError = String(e); console.error('narvarg model missing or invalid', e); });
  }

  hitFlash(_partIndex: number): void { this.flash = 0.12; }

  update(m: MonsterState, c: MonsterRigCtx): void {
    const p = new Vector3(m.pos.x, m.pos.y, m.pos.z);
    const moved = this.lastPos ? Math.hypot(p.x - this.lastPos.x, p.z - this.lastPos.z) : 0;
    this.lastPos = p;
    this.cycle += moved;
    if (!this.mixer || !this.model) return;
    let name = PRE + 'idle';
    let tick = 0;
    let loop = true;
    const ail = m.ailments.ticks;
    const control = String(activeControl(m.ailments));
    if (m.dead) { name = PRE + 'death'; tick = m.deadTicks; loop = false; }
    else if (m.captured) { name = PRE + 'capture'; tick = 139; loop = false; }
    else if (m.staggerTicks > 0 && m.staggerKind) {
      name = PRE + (m.staggerKind === 'topple' ? 'topple' : 'flinch_body');
      const dur = this.clips.get(name)?.getClip().duration ?? 0.9;
      tick = (1 - m.staggerTicks / Math.max(1, m.staggerTotal)) * dur * 60;
      loop = false;
    } else if (m.trapTicks > 0) { name = PRE + 'trap'; tick = c.time * 60; }
    else if (control === 'para' || control === 'paralysis') { name = PRE + 'paralysis'; tick = c.time * 60; }
    else if (ail.stun > 0) { name = PRE + 'stun'; tick = ail.stun % STUN_TICKS; }
    else if (m.asleep || ail.sleep > 0) { name = PRE + 'sleep'; tick = c.time * 60; }
    else if (m.action) { name = m.action.def.clip; tick = Math.max(0, renderTick(m.action, c.alpha)); loop = false; }
    else if (moved > 0.001) {
      const speed = moved / Math.max(c.dt, 0.001);
      const gait = m.roam?.limping ? 'limp' : speed > 5.0 ? 'sprint' : speed > 3.5 ? 'trot' : 'walk';
      name = PRE + gait;
      tick = (this.cycle / STRIDE[gait]!) * (this.clips.get(name)?.getClip().duration ?? 1) * 60;
    } else tick = c.time * 60;
    const action = this.clips.get(name) ?? this.clips.get(PRE + 'idle');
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
    this.mixer.update(0);

    // 壊した尾びれは、尾びれの骨を縮める（欠けて小さい）
    const fi = m.def.parts.findIndex((x) => x.id === 'fluke');
    this.fluke?.scale.setScalar(fi >= 0 && m.parts[fi]?.broken ? BROKEN_FLUKE : 1);
    this.flash = Math.max(0, this.flash - c.dt);
    // 怒ると、冷気で体がうっすら青白く光る（ゆっくり明るくなり、ゆっくり戻る）
    const target = m.enraged ? 1 : 0;
    this.glow += (target - this.glow) * Math.min(1, c.dt * 1.5);
    const pulse = this.glow * (0.10 + 0.03 * Math.sin(c.time * 3));
    for (const { mat, base } of this.mats) mat.emissive.setRGB(base.r + this.flash * 2 + pulse * 0.7, base.g + this.flash * 0.8 + pulse * 0.9, base.b + this.flash * 0.35 + pulse * 1.2);
  }
}
