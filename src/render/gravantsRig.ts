// 石鎧獣グラバンツの体（v0.106.0。D-215。docs/spec.md の 43 章）。
// 体は、利用者が Hi3D で作ったモデル（tools/gravants/build.py が、骨 44・動き 27 へ付けた GLB。npm run gravants:build が作る）。
// 骨と動きの組み立ては、ChatGPT の Pull Request #62 の断角獣（src/render/rank3Rig.ts の作り）を、このモデルに合わせ直したもの。
// simulation の状態を読んで、動きと時刻を選ぶだけ（値を書き戻さない）。
// 通常は 50 万三角形（gravants_hi3d.glb）、`?gravantsQuality=game` で 20 万三角形（gravants_hi3d_game.glb）。
import { AnimationMixer, type AnimationAction, Color, Group, LoopOnce, Mesh, MeshStandardMaterial, type Object3D, SkinnedMesh, SphereGeometry, Vector3 } from 'three';
import { GLTFLoader, type GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { assetUrl } from '../core/assets';
import { renderTick } from '../game/action';
import { activeControl } from '../game/ailment';
import type { MonsterState } from '../game/monster';
import type { MonsterRig, MonsterRigCtx } from './monsterRig';

/** 読むモデルの道（URL の `gravantsQuality=game` で軽い版） */
export function gravantsModelPath(search = typeof window === 'undefined' ? '' : window.location.search): string {
  return new URLSearchParams(search).get('gravantsQuality') === 'game' ? 'assets/models/monsters/gravants_hi3d_game.glb' : 'assets/models/monsters/gravants_hi3d.glb';
}
/** 歩幅（1 周で進む m）。tools/gravants/build.py の STRIDE（v0.116.0 から、足を IK で地面に止める歩み）と同じ */
const STRIDE: Record<string, number> = { gv_walk: 2.206, gv_run: 3.654, gv_limp: 1.471 };
/** 角を壊した時に、角の骨を縮める割合（先が折れて、短く太い根元が残る見た目） */
const HORN_BROKEN = 0.55;
/** 歩きの 1 周のうち、足が地面に着く所（0〜1。前左・前右・後左・後右）。足音と土ぼこり（描画だけ） */
/** 足が着く拍（1 周の中の位置）。tools/gaitkit.py の歩み（歩き = 後左 → 前左 → 後右 → 前右、走り = 対角の 2 本ずつ）。v0.116.0 */
const FOOTFALLS: Record<string, [string, number][]> = {
  walk: [['hind_foot_l', 0.0], ['fore_foot_l', 0.25], ['hind_foot_r', 0.5], ['fore_foot_r', 0.75]],
  run: [['fore_foot_l', 0.0], ['hind_foot_r', 0.0], ['fore_foot_r', 0.5], ['hind_foot_l', 0.5]],
};

let cached: Promise<GLTF> | null = null;
function load(): Promise<GLTF> {
  if (!cached) cached = new GLTFLoader().loadAsync(assetUrl(gravantsModelPath())).catch((e) => { cached = null; throw e; });
  return cached;
}
/** モデルが読めなければ出発を始めない。 */
export async function preloadGravants(): Promise<void> { await load(); }

export class GravantsRig implements MonsterRig {
  readonly root = new Group();
  private readonly pending = new Mesh(new SphereGeometry(0.5, 12, 8), new MeshStandardMaterial({ color: 0x777777 }));
  private mixer: AnimationMixer | null = null;
  private clips = new Map<string, AnimationAction>();
  private current: AnimationAction | null = null;
  private readonly mats = new Map<MeshStandardMaterial, { color: Color; emissive: Color }>();
  private readonly bones = new Map<string, Object3D>();
  private last: Vector3 | null = null;
  private cycle = 0;
  private phase = 0;
  private flash = 0;

  constructor() {
    this.pending.position.y = 1;
    this.root.add(this.pending);
    // 読み込んだ場面を、この体のものにする（複製しない）。次の個体は、あらためて読む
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
          if (mat instanceof MeshStandardMaterial && !this.mats.has(mat)) this.mats.set(mat, { color: mat.color.clone(), emissive: mat.emissive.clone() });
        }
      });
      this.root.remove(this.pending);
      this.pending.geometry.dispose();
      this.pending.material.dispose();
      this.root.add(g.scene);
      this.mixer = new AnimationMixer(g.scene);
      for (const c of g.animations) this.clips.set(c.name, this.mixer.clipAction(c));
      this.root.userData.ready = true;
    }).catch((e) => { this.root.userData.assetError = String(e); console.error('Gravants model missing or invalid', e); });
  }

  hitFlash(_partIndex: number): void { this.flash = 0.12; }

  update(m: MonsterState, c: MonsterRigCtx): void {
    const p = new Vector3(m.pos.x, m.pos.y, m.pos.z);
    const moved = this.last ? Math.hypot(p.x - this.last.x, p.z - this.last.z) : 0;
    this.last = p;
    this.cycle += moved;
    if (!this.mixer) return;
    let name = 'gv_idle';
    let tick = c.time * 60;
    let loop = true;
    const ail = m.ailments.ticks;
    const control = String(activeControl(m.ailments));
    if (m.dead) { name = 'gv_death'; tick = m.deadTicks; loop = false; }
    else if (m.captured) { name = 'gv_capture'; tick = 139; loop = false; }
    else if (m.staggerTicks > 0 && m.staggerKind) {
      name = m.staggerKind === 'topple' ? 'gv_topple' : 'gv_flinch_body';
      tick = (1 - m.staggerTicks / Math.max(1, m.staggerTotal)) * (this.clips.get(name)?.getClip().duration ?? 1) * 60;
      loop = false;
    } else if (m.trapTicks > 0) name = 'gv_trap';
    else if (control === 'para' || control === 'paralysis') name = 'gv_paralysis';
    else if (ail.stun > 0) { name = 'gv_stun'; tick = ail.stun % 144; }
    else if (m.asleep || ail.sleep > 0) name = 'gv_sleep';
    else if (m.action) { name = m.action.def.clip; tick = Math.max(0, renderTick(m.action, c.alpha)); loop = false; }
    else if (moved > 0.001) {
      const speed = moved / Math.max(c.dt, 0.001);
      name = m.roam?.limping ? 'gv_limp' : speed > 4 ? 'gv_run' : 'gv_walk';
      tick = (this.cycle / STRIDE[name]!) * (this.clips.get(name)?.getClip().duration ?? 1) * 60;
      // 足が地面に着いた所で、足音と土ぼこり
      const ph = (this.cycle / STRIDE[name]!) % 1;
      if (c.fx) {
        for (const [bone, at] of FOOTFALLS[name === 'gv_run' ? 'run' : 'walk']!) {
          const crossed = this.phase <= ph ? this.phase < at && at <= ph : this.phase < at || at <= ph;
          if (!crossed) continue;
          const b = this.bones.get(bone);
          if (!b) continue;
          const w = b.getWorldPosition(new Vector3());
          c.fx.footfall(w.x, m.pos.y, w.z, name === 'gv_run' ? 1.4 : 1.0);
        }
      }
      this.phase = ph;
    }
    const action = this.clips.get(name) ?? this.clips.get('gv_idle');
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
    this.mixer.update(0);
    // 壊した部位の見た目（当たりと戦闘は変えない）: 角 = 骨を縮めて、色をくすませる。背甲 = 体の色を少しくすませる
    const broken = (id: string): boolean => { const i = m.def.parts.findIndex((q) => q.id === id); return i >= 0 && !!m.parts[i]?.broken; };
    const horn = broken('horn');
    this.bones.get('horn')?.scale.setScalar(horn ? HORN_BROKEN : 1);
    this.flash = Math.max(0, this.flash - c.dt);
    for (const [mat, base] of this.mats) {
      const k = mat.name === 'horn' ? (horn ? 0.6 : 1) : broken('back') ? 0.9 : 1;
      mat.color.copy(base.color).multiplyScalar(k);
      mat.emissive.setRGB(base.emissive.r + this.flash * 1.5, base.emissive.g + this.flash * 0.7, base.emissive.b + this.flash * 0.3);
    }
  }
}
