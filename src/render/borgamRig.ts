// 雷腕獣ボルガムの体（v0.86.0。docs/spec.md の 35 章）。
// 体と動きは、ChatGPT のモデル V2（tools/borgam。npm run borgam:build が作る GLB。92 関節）。作りは venolkaRig.ts と同じで、
// simulation の状態を読んで、動き（clip）と時刻を選ぶだけ（値を書き戻さない）。
// 足したもの: 帯電の量で結晶の光り方が変わる・壊した結晶が欠ける・命中の光は結晶の光に足す。
import { AnimationMixer, type AnimationAction, Color, Group, LoopOnce, Mesh, MeshPhysicalMaterial, MeshStandardMaterial, type Object3D, SkinnedMesh, SphereGeometry, Vector3 } from 'three';
import { GLTFLoader, type GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { assetUrl } from '../core/assets';
import { renderTick } from '../game/action';
import { activeControl } from '../game/ailment';
import type { MonsterState } from '../game/monster';
import type { MonsterRig, MonsterRigCtx } from './monsterRig';

export const BORGAM_MODEL = 'assets/models/monsters/borgam_game.glb';
/** 歩き・走りの 1 周で進む距離 (m)。動きの歩幅（tools/borgam/build_borgam.py の gait）から。足が滑らないように、進んだ距離で動きを送る */
const STRIDE: Record<string, number> = { bg_limp: 1.05, bg_walk: 1.52, bg_trot: 2.1, bg_sprint: 2.86 };
/** 気絶の動きの長さ（tick。追従の表 states.stun と同じ） */
const STUN_TICKS = 144;

let cached: Promise<GLTF> | null = null;
function load(): Promise<GLTF> {
  if (!cached) cached = new GLTFLoader().loadAsync(assetUrl(BORGAM_MODEL)).catch((err) => { cached = null; throw err; });
  return cached;
}
/** モデルが読めなければ出発を始めない。 */
export async function preloadBorgam(): Promise<void> { await load(); }

/** 壊すと欠ける結晶の骨（部位の id → 骨の名前） */
function crystalBones(part: string): string[] {
  if (part === 'back') return [1, 2, 3, 4, 5].map((i) => `back_crystal_${i}`);
  const s = part === 'arm_l' ? 'l' : part === 'arm_r' ? 'r' : null;
  if (!s) return [];
  return [...[1, 2, 3].map((i) => `arm_crystal_${i}_${s}`), ...[1, 2].map((i) => `shoulder_crystal_${i}_${s}`)];
}

export class BorgamRig implements MonsterRig {
  readonly root = new Group();
  private readonly pending = new Mesh(new SphereGeometry(0.5, 12, 8), new MeshStandardMaterial({ color: 0x777777 }));
  private model: Group | null = null;
  private mixer: AnimationMixer | null = null;
  private clips = new Map<string, AnimationAction>();
  private active: AnimationAction | null = null;
  private cycle = 0;
  private lastPos: Vector3 | null = null;
  private flash = 0;
  /** 命中の光を足す素材と、元の光（結晶は元から光る） */
  private readonly mats: { mat: MeshStandardMaterial; base: Color }[] = [];
  private crystal: MeshStandardMaterial | null = null;
  private crystalBase = new Color();
  private readonly bones = new Map<string, Object3D>();
  private glow = 1;

  constructor() {
    this.pending.position.y = 1.6;
    this.root.add(this.pending);
    // 読み込んだ場面を、この体のものにする（37 万三角形を複製しない）。次の個体は、あらためて読む
    const owned = load();
    cached = null;
    void owned.then((g) => {
      const model = g.scene;
      model.traverse((o) => {
        if (o.name) this.bones.set(o.name, o);
        if (!(o instanceof Mesh)) return;
        o.castShadow = true;
        o.receiveShadow = true;
        if (o instanceof SkinnedMesh) o.frustumCulled = false;
        for (const mat of Array.isArray(o.material) ? o.material : [o.material]) {
          if (!(mat instanceof MeshStandardMaterial) || this.mats.some((x) => x.mat === mat)) continue;
          // 結晶の透過（KHR_materials_transmission）は、場面をもう 1 度描くので使わない（iPhone で重い）。光と艶は残す
          if (mat instanceof MeshPhysicalMaterial && mat.transmission > 0) { mat.transmission = 0; mat.thickness = 0; }
          this.mats.push({ mat, base: mat.emissive.clone() });
          if (mat.name === 'crystal') { this.crystal = mat; this.crystalBase.copy(mat.emissive); }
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
    }).catch((e) => { this.root.userData.assetError = String(e); console.error('Borgam model missing or invalid', e); });
  }

  hitFlash(_partIndex: number): void { this.flash = 0.12; }

  update(m: MonsterState, c: MonsterRigCtx): void {
    const p = new Vector3(m.pos.x, m.pos.y, m.pos.z);
    const moved = this.lastPos ? Math.hypot(p.x - this.lastPos.x, p.z - this.lastPos.z) : 0;
    this.lastPos = p;
    this.cycle += moved;
    if (!this.mixer || !this.model) return;
    let name = 'bg_idle';
    let tick = 0;
    let loop = true;
    const ail = m.ailments.ticks;
    const control = String(activeControl(m.ailments));
    if (m.dead) { name = 'bg_death'; tick = m.deadTicks; loop = false; }
    else if (m.captured) { name = 'bg_capture'; tick = 139; loop = false; }
    else if (m.staggerTicks > 0 && m.staggerKind) {
      name = m.staggerKind === 'topple' ? 'bg_topple' : 'bg_flinch_body';
      const dur = this.clips.get(name)?.getClip().duration ?? 0.9;
      tick = (1 - m.staggerTicks / Math.max(1, m.staggerTotal)) * dur * 60;
      loop = false;
    } else if (m.trapTicks > 0) { name = 'bg_trap'; tick = c.time * 60; }
    else if (control === 'para' || control === 'paralysis') { name = 'bg_paralysis'; tick = c.time * 60; }
    else if (ail.stun > 0) { name = 'bg_stun'; tick = ail.stun % STUN_TICKS; }
    else if (m.asleep || ail.sleep > 0) { name = 'bg_sleep'; tick = c.time * 60; }
    else if (m.action) { name = m.action.def.clip; tick = Math.max(0, renderTick(m.action, c.alpha)); loop = false; }
    else if (moved > 0.001) {
      const speed = moved / Math.max(c.dt, 0.001);
      name = m.roam?.limping ? 'bg_limp' : speed > 5.4 ? 'bg_sprint' : speed > 3.6 ? 'bg_trot' : 'bg_walk';
      tick = (this.cycle / STRIDE[name]!) * (this.clips.get(name)?.getClip().duration ?? 1) * 60;
    } else tick = c.time * 60;
    const action = this.clips.get(name) ?? this.clips.get('bg_idle');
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

    // 壊した結晶は欠ける（骨を縮める。動きは結晶の骨を動かさないので、毎フレーム掛け直す）
    for (const [i, part] of m.def.parts.entries()) {
      const names = crystalBones(part.id);
      if (!names.length) continue;
      const k = m.parts[i]?.broken ? 0.42 : 1;
      for (const n of names) this.bones.get(n)?.scale.setScalar(k);
    }
    // 帯電: 溜まっているほど結晶が明るい。溜め直している間は、明滅しながら明るくなる
    const b = m.borgam;
    let want = 1;
    if (b) {
      const ratio = b.capacity > 0 ? b.charge / b.capacity : 0;
      want = 0.25 + 1.55 * ratio;
      if (m.action?.def.actionId === 'monster.borgam.recharge') {
        const u = Math.min(1, m.action.tick / Math.max(1, m.action.def.durationTicks));
        want = 0.25 + 2.4 * u * (0.6 + 0.4 * Math.sin(c.time * 34));
      }
    }
    if (m.dead) want = 0.08;
    this.glow += (want - this.glow) * Math.min(1, c.dt * 6);
    this.flash = Math.max(0, this.flash - c.dt);
    for (const { mat, base } of this.mats) {
      const k = mat === this.crystal ? this.glow : 1;
      mat.emissive.setRGB(base.r * k + this.flash * 2, base.g * k + this.flash * 0.8, base.b * k + this.flash * 0.35);
    }
  }
}
