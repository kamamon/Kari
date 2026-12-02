// ★6 の大型 = 雷套竜ラメルザード・轟管獣オルガノスの体（v0.124.0。docs/spec.md の 56 章）。
// 体は、利用者が Hi3D で作ったモデルに、Claude が骨・31 の動きを付けたもの（tools/beast6。npm run lamelzard:build・organos:build が作る GLB）。
// 作りは narvargRig.ts と同じで、simulation の状態を読んで、動き（clip）と時刻を選ぶだけ（値を書き戻さない）。
// 足したもの: 壊した部位の骨を縮める（尾扇・頭の管）。怒ると、体がうっすら光る（雷套竜は青白く、轟管獣は赤く）。命中の光。
import { AnimationMixer, type AnimationAction, Color, Group, LoopOnce, Mesh, MeshStandardMaterial, type Object3D, SkinnedMesh, SphereGeometry, Vector3 } from 'three';
import { GLTFLoader, type GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { assetUrl } from '../core/assets';
import { renderTick } from '../game/action';
import { activeControl } from '../game/ailment';
import type { MonsterState } from '../game/monster';
import type { MonsterRig, MonsterRigCtx } from './monsterRig';

export type Beast6Kind = 'lamelzard' | 'organos';
export const BEAST6_IDS: Record<string, Beast6Kind> = { 'monster.lamelzard': 'lamelzard', 'monster.organos': 'organos' };
interface Look {
  model: string;
  pre: string;
  /** 歩き・走りの 1 周で進む距離 (m)。tools/beast6/build.py の STRIDE（GLB の extras.stride）と同じ。足が滑らないように、進んだ距離で動きを送る */
  stride: Record<string, number>;
  /** 壊すと縮める部位 → 骨の名前 */
  shrink: Record<string, string>;
  /** 怒った時の光の色（r, g, b の重み） */
  glow: [number, number, number];
}
export const BEAST6_LOOK: Record<Beast6Kind, Look> = {
  lamelzard: { model: 'assets/models/monsters/lamelzard_game.glb', pre: 'lz_', stride: { limp: 1.472, walk: 2.103, trot: 3.3, sprint: 5.005 }, shrink: { fan: 'fluke' }, glow: [0.6, 0.8, 1.3] },
  organos: { model: 'assets/models/monsters/organos_game.glb', pre: 'og_', stride: { limp: 1.359, walk: 1.941, trot: 3.046, sprint: 4.62 }, shrink: {}, glow: [1.2, 0.45, 0.3] },
};
/** 気絶の動きの長さ（tick。追従の表 states.stun と同じ） */
const STUN_TICKS = 144;
/** 壊した部位の骨の倍率（欠けて小さくなる） */
const BROKEN_SCALE = 0.72;

const cached: Partial<Record<Beast6Kind, Promise<GLTF> | null>> = {};
function load(kind: Beast6Kind): Promise<GLTF> {
  if (!cached[kind]) cached[kind] = new GLTFLoader().loadAsync(assetUrl(BEAST6_LOOK[kind].model)).catch((err) => { cached[kind] = null; throw err; });
  return cached[kind]!;
}
/** モデルが読めなければ出発を始めない。 */
export async function preloadBeast6(id: string): Promise<void> { await load(BEAST6_IDS[id]!); }

export class Beast6Rig implements MonsterRig {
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
  private readonly bones = new Map<string, Object3D>();
  private readonly look: Look;

  constructor(readonly kind: Beast6Kind) {
    this.look = BEAST6_LOOK[kind];
    this.pending.position.y = 2.0;
    this.root.add(this.pending);
    // 読み込んだ場面を、この体のものにする（20 万三角形を複製しない）。次の個体は、あらためて読む
    const owned = load(kind);
    cached[kind] = null;
    void owned.then((g) => {
      const model = g.scene;
      const want = new Set(Object.values(this.look.shrink));
      model.traverse((o) => {
        if (want.has(o.name)) this.bones.set(o.name, o);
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
    }).catch((e) => { this.root.userData.assetError = String(e); console.error(`${kind} model missing or invalid`, e); });
  }

  hitFlash(_partIndex: number): void { this.flash = 0.12; }

  update(m: MonsterState, c: MonsterRigCtx): void {
    const p = new Vector3(m.pos.x, m.pos.y, m.pos.z);
    const moved = this.lastPos ? Math.hypot(p.x - this.lastPos.x, p.z - this.lastPos.z) : 0;
    this.lastPos = p;
    this.cycle += moved;
    if (!this.mixer || !this.model) return;
    const PRE = this.look.pre;
    const STRIDE = this.look.stride;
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

    // 壊した部位は、その骨を縮める（欠けて小さい）
    for (const [part, bone] of Object.entries(this.look.shrink)) {
      const i = m.def.parts.findIndex((x) => x.id === part);
      this.bones.get(bone)?.scale.setScalar(i >= 0 && m.parts[i]?.broken ? BROKEN_SCALE : 1);
    }
    this.flash = Math.max(0, this.flash - c.dt);
    // 怒ると、体がうっすら光る（ゆっくり明るくなり、ゆっくり戻る）
    const target = m.enraged ? 1 : 0;
    this.glow += (target - this.glow) * Math.min(1, c.dt * 1.5);
    const pulse = this.glow * (0.10 + 0.03 * Math.sin(c.time * 3));
    const [gr, gg, gb] = this.look.glow;
    for (const { mat, base } of this.mats) mat.emissive.setRGB(base.r + this.flash * 2 + pulse * gr, base.g + this.flash * 0.8 + pulse * gg, base.b + this.flash * 0.35 + pulse * gb);
  }
}
