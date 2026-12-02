// ★4 の 4 種（轟嚢熊ドゥルガンド・噴鼻獣ナズロク・毒尾蜥スコルヴァ・熾甲獣バルカドン）と、★5 へ上がる緊急の菌甲獣ムルガント（v0.123.0）の体（v0.118.0 に作り、v0.119.0 から初級の ★4。docs/spec.md の 53 章）。
// 体は、利用者が Hi3D で作ったモデルに、Claude が骨と動きを付けたもの（tools/beast4。npm run durgand:build などが作る GLB）。
// 作りは wyvernRig.ts と同じで、simulation の状態を読んで、動き（clip）と時刻を選ぶだけ（値を書き戻さない）。
// 足したもの: 轟嚢を壊すと、袋がしぼむ（骨を縮める）。毒尾蜥の尾を切ると、切った所から先が無くなる。熾甲獣は、怒ると体が赤く光る。命中の光。
import { AnimationMixer, type AnimationAction, Color, Group, LoopOnce, Mesh, MeshStandardMaterial, type Object3D, SkinnedMesh, SphereGeometry, Vector3 } from 'three';
import { GLTFLoader, type GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { assetUrl } from '../core/assets';
import { renderTick } from '../game/action';
import { activeControl } from '../game/ailment';
import type { MonsterState } from '../game/monster';
import type { MonsterRig, MonsterRigCtx } from './monsterRig';

export type BeastKind = 'durgand' | 'nazrok' | 'skorva' | 'balkadon' | 'murgant';
/** 種ごとの、モデルの場所・動きの名前の頭・怒りの光・切れる尾の付け根（この骨から先を消す） */
const KINDS: Record<BeastKind, { model: string; prefix: string; rageGlow: boolean; cutTail?: string }> = {
  durgand: { model: 'assets/models/monsters/durgand_game.glb', prefix: 'dg_', rageGlow: false },
  nazrok: { model: 'assets/models/monsters/nazrok_game.glb', prefix: 'nz_', rageGlow: false },
  skorva: { model: 'assets/models/monsters/skorva_game.glb', prefix: 'sk_', rageGlow: false, cutTail: 'tail_4' },
  balkadon: { model: 'assets/models/monsters/balkadon_game.glb', prefix: 'bk_', rageGlow: true },
  murgant: { model: 'assets/models/monsters/murgant_game.glb', prefix: 'mg_', rageGlow: false },
};
export const BEAST_IDS: Record<string, BeastKind> = { 'monster.durgand': 'durgand', 'monster.nazrok': 'nazrok', 'monster.skorva': 'skorva', 'monster.balkadon': 'balkadon', 'monster.murgant': 'murgant' };
/** 歩き・走りの 1 周で進む距離 (m)。足が滑らないように、進んだ距離で動きを送る。
 *  種ごとの値は、モデルの extras.stride（tools/beast4/build_beast.py の stride_of。v0.118.0 から足が地面で止まる歩み = tools/gaitkit.py）を使う。下は読めない時の値 */
const STRIDE: Record<string, number> = { limp: 1.765, walk: 2.5, trot: 4.038, sprint: 5.75 };
/** 気絶の動きの長さ（tick。追従の表 states.stun と同じ） */
const STUN_TICKS = 144;
/** 壊した轟嚢の大きさ（骨の倍率に掛ける） */
const BROKEN_SAC = 0.72;

const cached: Partial<Record<BeastKind, Promise<GLTF> | null>> = {};
function load(kind: BeastKind): Promise<GLTF> {
  let p = cached[kind];
  if (!p) {
    p = new GLTFLoader().loadAsync(assetUrl(KINDS[kind].model)).catch((err) => { cached[kind] = null; throw err; });
    cached[kind] = p;
  }
  return p;
}
/** モデルが読めなければ出発を始めない。 */
export async function preloadBeast(id: string): Promise<void> {
  const kind = BEAST_IDS[id];
  if (kind) await load(kind);
}

export class BeastRig implements MonsterRig {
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
  private readonly sacs: Object3D[] = [];
  private cut: Object3D | null = null;
  private stride: Record<string, number> = { ...STRIDE };
  private readonly pre: string;

  constructor(private readonly kind: BeastKind) {
    this.pre = KINDS[kind].prefix;
    this.pending.position.y = 2.0;
    this.root.add(this.pending);
    // 読み込んだ場面を、この体のものにする（20 万三角形を複製しない）。次の個体は、あらためて読む
    const owned = load(kind);
    cached[kind] = null;
    void owned.then((g) => {
      const model = g.scene;
      const ex = (g.parser.json as { extras?: { stride?: Record<string, number> } }).extras?.stride;
      if (ex) this.stride = { ...this.stride, ...ex };
      model.traverse((o) => {
        if (o.name === 'sac_l' || o.name === 'sac_r') this.sacs.push(o);
        if (o.name === KINDS[kind].cutTail) this.cut = o;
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
    const ail = m.ailments.ticks;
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
    else if (m.action) { name = m.action.def.clip; tick = Math.max(0, renderTick(m.action, c.alpha)); loop = false; }
    else if (moved > 0.001) {
      const speed = moved / Math.max(c.dt, 0.001);
      const gait = m.roam?.limping ? 'limp' : speed > 5.4 ? 'sprint' : speed > 3.8 ? 'trot' : 'walk';
      name = pre + gait;
      tick = (this.cycle / this.stride[gait]!) * (this.clips.get(name)?.getClip().duration ?? 1) * 60;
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
    for (const s of this.sacs) s.scale.set(1, 1, 1); // 動きが袋の倍率を書かない時も、前のフレームの縮みを持ち越さない
    this.cut?.scale.set(1, 1, 1);
    this.mixer.update(0);

    // 壊した轟嚢は、しぼんだ形（動きが毎フレーム倍率を書くので、その後に掛ける）
    const sac = m.def.parts.findIndex((x) => x.id === 'sac');
    if (sac >= 0 && m.parts[sac]?.broken) for (const s of this.sacs) s.scale.multiplyScalar(BROKEN_SAC);
    // 切った尾は、切った所から先を消す
    const ti = m.def.parts.findIndex((x) => x.id === 'tail');
    if (this.cut && ti >= 0 && m.parts[ti]?.severed === true) this.cut.scale.setScalar(0.0001);
    this.flash = Math.max(0, this.flash - c.dt);
    // 熾甲獣は、怒ると体が赤く光る（ゆっくり明るくなり、ゆっくり戻る）
    const target = KINDS[this.kind].rageGlow && m.enraged ? 1 : 0;
    this.glow += (target - this.glow) * Math.min(1, c.dt * 1.5);
    const pulse = this.glow * (0.2 + 0.06 * Math.sin(c.time * 4));
    for (const { mat, base } of this.mats) mat.emissive.setRGB(base.r + this.flash * 2 + pulse, base.g + this.flash * 0.8 + pulse * 0.25, base.b + this.flash * 0.35);
  }
}
