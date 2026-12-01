// ★3 の緊急の 2 種（霧翼竜ヴェイラーン・焔殻竜イグナヴォルグ）の体（v0.110.0。docs/spec.md の 46 章）。
// 体は、利用者が Hi3D で作ったモデルに、Claude が骨 49 本・31 の動きを付けたもの（tools/wyvern。npm run veilarn:build・ignavorg:build が作る GLB）。
// 作りは grabogRig.ts と同じで、simulation の状態を読んで、動き（clip）と時刻を選ぶだけ（値を書き戻さない）。
// 足したもの: 壊した翼は、指の骨を縮めて破れた形に。焔殻竜は、怒ると体が赤く光る。命中の光。
// v0.111.0: 飛んでエリアを移る間（roam.fly）は、飛び立つ・飛ぶ・降り立つの動き（高さは simulation の m.pos.y）。
// v0.112.0: ★4 の紡嵐蛛アラグネル（10 本脚の蜘蛛。tools/aragnel。npm run aragnel:build が作る GLB）も、この描画で動かす（作りが同じ: 動きの名前と時刻を選ぶだけ）。
//   翼は無い（指の骨が無いので、壊した翼の処理は何もしない）。腹の先の風嚢を壊すと、腹の先（abd_3）を縮める。
import { AnimationMixer, type AnimationAction, Color, Group, LoopOnce, Mesh, MeshStandardMaterial, type Object3D, SkinnedMesh, SphereGeometry, Vector3 } from 'three';
import { GLTFLoader, type GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { assetUrl } from '../core/assets';
import { renderTick } from '../game/action';
import { activeControl } from '../game/ailment';
import type { MonsterState } from '../game/monster';
import type { MonsterRig, MonsterRigCtx } from './monsterRig';

export type WyvernKind = 'veilarn' | 'ignavorg' | 'aragnel';
/** 種ごとの、モデルの場所と動きの名前の頭 */
const KINDS: Record<WyvernKind, { model: string; prefix: string; rageGlow: boolean; stride: Record<string, number> }> = {
  // 歩幅（1 周で進む m）は、モデルの extras.stride（道具の STRIDE。v0.116.0 から足が地面で止まる歩み）を先に使う。下は読めない時の値
  veilarn: { model: 'assets/models/monsters/veilarn_game.glb', prefix: 'vl_', rageGlow: false, stride: { limp: 1.853, walk: 2.647, trot: 4.231, sprint: 6.0 } },
  ignavorg: { model: 'assets/models/monsters/ignavorg_game.glb', prefix: 'ig_', rageGlow: true, stride: { limp: 1.853, walk: 2.647, trot: 4.231, sprint: 6.0 } },
  // 歩幅は tools/aragnel/build_aragnel.py の STRIDE と同じ
  aragnel: { model: 'assets/models/monsters/aragnel_game.glb', prefix: 'ag_', rageGlow: false, stride: { limp: 1.613, walk: 2.258, trot: 3.6, sprint: 4.545 } },
};
export const WYVERN_IDS: Record<string, WyvernKind> = { 'monster.veilarn': 'veilarn', 'monster.ignavorg': 'ignavorg', 'monster.aragnel': 'aragnel' };
/** 気絶の動きの長さ（tick。追従の表 states.stun と同じ） */
const STUN_TICKS = 144;
/** 壊した翼の指の骨の倍率（破れて短くなる） */
const BROKEN_WING = 0.82;
/** 壊した風嚢（アラグネルの腹の先）の倍率（しぼむ） */
const BROKEN_CAP = 0.78;

const cached: Partial<Record<WyvernKind, Promise<GLTF> | null>> = {};
function load(kind: WyvernKind): Promise<GLTF> {
  let p = cached[kind];
  if (!p) {
    p = new GLTFLoader().loadAsync(assetUrl(KINDS[kind].model)).catch((err) => { cached[kind] = null; throw err; });
    cached[kind] = p;
  }
  return p;
}
/** モデルが読めなければ出発を始めない。 */
export async function preloadWyvern(id: string): Promise<void> {
  const kind = WYVERN_IDS[id];
  if (kind) await load(kind);
}

export class WyvernRig implements MonsterRig {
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
  private readonly fingers: Record<'l' | 'r', Object3D[]> = { l: [], r: [] };
  private cap: Object3D | null = null;
  private stride: Record<string, number>;
  private readonly pre: string;

  constructor(private readonly kind: WyvernKind) {
    this.pre = KINDS[kind].prefix;
    this.stride = KINDS[kind].stride;
    this.pending.position.y = 2.4;
    this.root.add(this.pending);
    // 読み込んだ場面を、この体のものにする（20 万三角形を複製しない）。次の個体は、あらためて読む
    const owned = load(kind);
    cached[kind] = null;
    void owned.then((g) => {
      const model = g.scene;
      const ex = (g.parser.json as { extras?: { stride?: Record<string, number> } }).extras?.stride;
      if (ex) this.stride = { ...this.stride, ...ex };
      model.traverse((o) => {
        const m = /^wing_f\d_([lr])$/.exec(o.name);
        if (m) this.fingers[m[1] as 'l' | 'r'].push(o);
        if (o.name === 'abd_3') this.cap = o;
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
    const pre = this.pre;
    let name = pre + 'idle';
    let tick = 0;
    let loop = true;
    let stride = 0;
    const ail = m.ailments.ticks;
    const fly = m.roam?.fly ?? null;
    const control = String(activeControl(m.ailments));
    if (m.dead) { name = pre + 'death'; tick = m.deadTicks; loop = false; }
    else if (m.captured) { name = pre + 'capture'; tick = 139; loop = false; }
    else if (m.staggerTicks > 0 && m.staggerKind) {
      name = pre + (m.staggerKind === 'topple' ? 'topple' : 'flinch_body');
      const dur = this.clips.get(name)?.getClip().duration ?? 0.9;
      tick = (1 - m.staggerTicks / Math.max(1, m.staggerTotal)) * dur * 60;
      loop = false;
    } else if (m.trapTicks > 0) { name = pre + 'trap'; tick = c.time * 60; }
    else if (control === 'para' || control === 'paralysis') { name = pre + 'paralysis'; tick = c.time * 60; }
    else if (ail.stun > 0) { name = pre + 'stun'; tick = ail.stun % STUN_TICKS; }
    else if (m.asleep || ail.sleep > 0) { name = pre + 'sleep'; tick = c.time * 60; }
    else if (fly && fly.phase !== 'fall') {
      // 飛んでエリアを移る（v0.111.0。D-220）: 飛び立つ・飛ぶ（飛び去る間は t、降りてくる間は飛び去る長さ + t）・降り立つ。時刻は simulation の tick
      const F = m.def.flight!;
      if (fly.phase === 'takeoff') { name = pre + 'takeoff'; tick = fly.t + c.alpha; loop = false; }
      else if (fly.phase === 'land') { name = pre + 'land'; tick = fly.t + c.alpha; loop = false; }
      else { name = pre + 'fly'; tick = (fly.phase === 'in' ? F.outTicks : 0) + fly.t + c.alpha; }
    }
    else if (m.action) { name = m.action.def.clip; tick = Math.max(0, renderTick(m.action, c.alpha)); loop = false; }
    else if (moved > 0.001 && !fly) {
      const speed = moved / Math.max(c.dt, 0.001);
      const gait = m.roam?.limping ? 'limp' : speed > 5.4 ? 'sprint' : speed > 3.8 ? 'trot' : 'walk';
      name = pre + gait;
      stride = this.stride[gait]!;
      tick = (this.cycle / stride) * (this.clips.get(name)?.getClip().duration ?? 1) * 60;
    } else tick = c.time * 60;
    const action = this.clips.get(name) ?? this.clips.get(pre + 'idle');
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
    for (const s of ['l', 'r'] as const) for (const f of this.fingers[s]) f.scale.set(1, 1, 1);
    this.cap?.scale.set(1, 1, 1);
    this.mixer.update(0);

    // 壊した翼は、指の骨を縮める（破れて短い）
    for (const s of ['l', 'r'] as const) {
      const i = m.def.parts.findIndex((x) => x.id === `wing_${s}`);
      if (i >= 0 && m.parts[i]?.broken) for (const f of this.fingers[s]) f.scale.multiplyScalar(BROKEN_WING);
    }
    // 壊した風嚢は、腹の先を縮める（動きの開き flare は、その上に掛かる）
    if (this.cap) {
      const i = m.def.parts.findIndex((x) => x.id === 'cap');
      if (i >= 0 && m.parts[i]?.broken) this.cap.scale.multiplyScalar(BROKEN_CAP);
    }
    this.flash = Math.max(0, this.flash - c.dt);
    // 焔殻竜は、怒ると殻が赤く光る（ゆっくり明るくなり、ゆっくり戻る）
    const target = KINDS[this.kind].rageGlow && m.enraged ? 1 : 0;
    this.glow += (target - this.glow) * Math.min(1, c.dt * 1.5);
    const pulse = this.glow * (0.22 + 0.06 * Math.sin(c.time * 4));
    for (const { mat, base } of this.mats) mat.emissive.setRGB(base.r + this.flash * 2 + pulse, base.g + this.flash * 0.8 + pulse * 0.28, base.b + this.flash * 0.35);
  }
}
