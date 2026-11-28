// Galdros V3: approved GLB, opt-in integration trial. Default remains the proven rig.
// ?galdrosV3=1: V3 skin driven by existing combat rig. ?galdrosV3=clips: V3 runtime candidate with candidate collision data (trial only).
import { AnimationMixer, Bone, Group, LoopOnce, Matrix4, Mesh, MeshStandardMaterial, SkinnedMesh, type AnimationAction } from 'three';
import { GLTFLoader, type GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { assetUrl } from '../core/assets';
import { renderTick } from '../game/action';
import type { MonsterState } from '../game/monster';
import type { MonsterRig, MonsterRigCtx } from './monsterRig';
import { GaldrosRig } from './galdrosRig';

export type GaldrosV3Mode = 'retarget' | 'clips';
export function galdrosV3Mode(): GaldrosV3Mode | null {
  if (typeof window === 'undefined') return null;
  const q = new URLSearchParams(window.location.search).get('galdrosV3');
  return q === '1' ? 'retarget' : q === 'clips' ? 'clips' : null;
}
const PATH = 'assets/models/monsters/galdros_v3.glb';
const RUNTIME_PATH = 'assets/models/monsters/galdros_v3_runtime.glb';
const prefix = 'galdros_';
const trial = (n: string) => prefix + n + '_trial';
let cache: Promise<GLTF> | null = null;
function skinOf(g: Group): SkinnedMesh {
  let result: SkinnedMesh | undefined;
  g.traverse(o => { if (o instanceof SkinnedMesh && !result) result = o; });
  if (!result || result.skeleton.bones.length !== 79) throw new Error('Galdros V3: missing 79-joint skin');
  return result;
}
function load(): Promise<GLTF> {
  const path = galdrosV3Mode() === 'clips' ? RUNTIME_PATH : PATH;
  if (!cache) cache = new GLTFLoader().loadAsync(assetUrl(path)).then(g => {
    skinOf(g.scene);
    if (g.animations.length !== 39 || new Set(g.animations.map(a => a.name)).size !== 39)
      throw new Error('Galdros V3: expected 39 unique clips');
    return g;
  }).catch(e => { cache = null; throw e; });
  return cache;
}
export async function preloadGaldrosV3(): Promise<void> { await load(); }

export class GaldrosV3Rig implements MonsterRig {
  readonly root: Group;
  readonly extras: Group[];
  private readonly legacy: GaldrosRig;
  private readonly oldMeshes: SkinnedMesh[];
  private readonly oldSkin: SkinnedMesh;
  private model: Group | null = null;
  private targetSkin: SkinnedMesh | null = null;
  private mixer: AnimationMixer | null = null;
  private actions = new Map<string, AnimationAction>();
  private active: AnimationAction | null = null;
  private maps: { source: Bone; target: Bone; invSourceRest: Matrix4; targetRest: Matrix4; desired: Matrix4 }[] = [];
  private byTarget = new Map<Bone, Matrix4>();
  private invRoot = new Matrix4();
  private local = new Matrix4();
  private parentInverse = new Matrix4();
  private lastXZ: [number, number] | null = null;
  private cycle = 0;
  private flash = 0;
  private materials: MeshStandardMaterial[] = [];
  private stateName = '';
  private stateTicks = 0;
  constructor(ids: readonly string[], private readonly mode: GaldrosV3Mode) {
    this.legacy = new GaldrosRig(ids);
    this.root = this.legacy.root;
    this.extras = this.legacy.extras;
    this.oldMeshes = this.root.children.filter((o): o is SkinnedMesh => o instanceof SkinnedMesh);
    this.oldSkin = skinOf(this.root);
    this.root.userData.galdrosV3 = mode;
    this.root.userData.galdrosV3Status = 'loading';
    this.hideLegacy();
    const owned = load();
    cache = null; // each view owns its GPU resources, as with other GLB rigs.
    void owned.then(g => {
      const targetSkin = skinOf(g.scene);
      const source = new Map(this.oldSkin.skeleton.bones.map((b, i) => [b.name, { b, inv: this.oldSkin.skeleton.boneInverses[i]! }]));
      this.maps = targetSkin.skeleton.bones.map((target, i) => {
        const old = source.get(target.name);
        if (!old) throw new Error('Galdros V3: unmatched bone ' + target.name);
        return { source: old.b, target, invSourceRest: old.inv.clone(),
          targetRest: targetSkin.skeleton.boneInverses[i]!.clone().invert(), desired: new Matrix4() };
      });
      this.byTarget = new Map(this.maps.map(m => [m.target, m.desired]));
      g.scene.traverse(o => {
        if (!(o instanceof Mesh)) return;
        o.castShadow = true; o.receiveShadow = true;
        if (o instanceof SkinnedMesh) o.frustumCulled = false;
        for (const mat of Array.isArray(o.material) ? o.material : [o.material])
          if (mat instanceof MeshStandardMaterial && !this.materials.includes(mat)) this.materials.push(mat);
      });
      this.model = g.scene;
      this.targetSkin = targetSkin;
      this.root.add(g.scene);
      this.mixer = new AnimationMixer(g.scene);
      for (const clip of g.animations) this.actions.set(clip.name, this.mixer.clipAction(clip));
      this.root.userData.galdrosV3Status = 'ready';
    }).catch(e => {
      this.root.userData.galdrosV3Status = 'failed';
      this.root.userData.assetError = String(e);
      console.error('Galdros V3 preview failed; no silent visual fallback', e);
    });
  }
  private hideLegacy(): void { for (const mesh of this.oldMeshes) mesh.visible = false; }
  hitFlash(i: number): void { this.legacy.hitFlash(i); this.flash = .12; }
  hitReact(i: number, x: number, z: number, strength?: number): void { this.legacy.hitReact(i, x, z, strength); }
  placeSevered(x: number, y: number, z: number, yaw: number): void { this.legacy.placeSevered(x, y, z, yaw); }
  private retarget(): void {
    this.root.updateMatrixWorld(true);
    this.invRoot.copy(this.root.matrixWorld).invert();
    // A rest-space delta is transferred, NOT a local quaternion copied between different bind axes.
    for (const m of this.maps)
      m.desired.copy(this.invRoot).multiply(m.source.matrixWorld).multiply(m.invSourceRest).multiply(m.targetRest);
    for (const m of this.maps) {
      const parent = m.target.parent;
      const parentDesired = parent instanceof Bone ? this.byTarget.get(parent) : undefined;
      this.local.copy(m.desired);
      if (parentDesired) this.local.premultiply(this.parentInverse.copy(parentDesired).invert());
      this.local.decompose(m.target.position, m.target.quaternion, m.target.scale);
    }
  }
  private setClip(name: string, tick: number, loop: boolean): void {
    const a = this.actions.get(name);
    if (!a || !this.mixer) {
      this.root.userData.assetError = 'Galdros V3: missing clip ' + name;
      return; // explicit error; never pretend an idle animation is the requested attack.
    }
    if (this.active !== a) {
      this.active?.stop();
      this.active = a; a.reset().setLoop(LoopOnce, 1); a.clampWhenFinished = true; a.play();
    }
    const d = a.getClip().duration;
    a.enabled = true; a.paused = false;
    a.time = loop ? ((tick / 60) % d + d) % d : Math.min(Math.max(0, tick / 60), Math.max(0, d - 1e-6));
    this.mixer.update(0);
  }
  private playClips(m: MonsterState, c: MonsterRigCtx): void {
    const x = this.root.position.x, z = this.root.position.z;
    const moved = this.lastXZ ? Math.hypot(x - this.lastXZ[0], z - this.lastXZ[1]) : 0;
    this.lastXZ = [x, z];
    const distance = moved > 2 ? 0 : moved;
    this.cycle += distance;
    let state = 'idle', tick = c.time * 60, loop = true;
    // candidate state sampling: match monsterShapes and follow table timing at integer ticks.
    if (m.dead) { state = 'death'; tick = m.deadTicks; loop = false; }
    else if (m.action) {
      this.stateName = 'attack'; this.stateTicks = 0;
      this.setClip(m.action.def.clip, Math.max(0, renderTick(m.action, c.alpha)), false);
      return;
    } else if (m.staggerTicks > 0 && m.staggerKind) {
      const T = m.staggerKind === 'topple' ? 190 : 46;
      const elapsed = m.staggerTotal - m.staggerTicks;
      const k = Math.min(T - 1, Math.max(0, Math.round(elapsed * T / Math.max(1, m.staggerTotal))));
      const u = k / T;
      if (m.staggerKind === 'topple') {
        state = u < .66 ? 'fall_l' : 'getup';
        tick = Math.round((u < .66 ? u / .66 : (u - .66) / .34) * 120);
      } else { state = 'stagger'; tick = Math.round(u * 50); }
      loop = false;
    } else if (m.captured || m.asleep || m.ailments.ticks.sleep > 0) {
      // Current simulation uses a single static sleep/capture follow pose.
      // Hold that pose rather than mixing a moving clip with fixed hurt geometry.
      state = 'sleep'; tick = 180; loop = false;
    } else if (m.ailments.ticks.stun > 0) { state = 'fall_l'; tick = 119; loop = false; }
    else if (m.trapTicks > 0) { state = 'trap'; }
    else if (m.ailments.ticks.para > 0) { state = 'idle'; tick = 0; loop = false; }
    else if (this.stateName === 'sleep' || (this.stateName === 'wake' && this.stateTicks < 120)) { state = 'wake'; loop = false; }
    else if (distance > .001) {
      state = m.roam?.limping ? 'limp' : distance / Math.max(c.dt, .001) > 4.2 ? 'run' : 'walk';
      const d = this.actions.get(trial(state))?.getClip().duration ?? 1;
      tick = this.cycle / (state === 'run' ? 2.6 : 1.5) * d * 60;
    }
    if (state !== this.stateName) this.stateTicks = 0;
    this.stateName = state; this.stateTicks += Math.max(0, c.dt) * 60;
    if (state === 'wake') tick = this.stateTicks;
    this.setClip(trial(state), tick, loop);
  }
  update(m: MonsterState, c: MonsterRigCtx): void {
    this.legacy.update(m, c); // preserve the known effects and severed-tail proxy in this trial.
    this.hideLegacy();
    if (!this.model || !this.targetSkin) return;
    if (this.mode === 'retarget') this.retarget();
    else this.playClips(m, c);
    const part = (id: string) => m.parts[m.def.parts.findIndex(p => p.id === id)];
    // Preview-only damage proxies. Dedicated exposed flesh/cut meshes still need authoring.
    for (const b of this.targetSkin.skeleton.bones) {
      if ((b.name.startsWith('plate_head_') && part('head')?.broken) ||
          (b.name.startsWith('plate_back_') && part('back')?.broken) ||
          (b.name === 'tail_05' && part('tail')?.severed)) b.scale.setScalar(.0001);
    }
    this.flash = Math.max(0, this.flash - c.dt);
    for (const mat of this.materials) mat.emissive.setRGB(this.flash * 2, this.flash * .8, this.flash * .35);
    this.model.updateMatrixWorld(true);
  }
}
