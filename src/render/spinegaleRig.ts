import { AnimationMixer, type AnimationAction, Group, LoopOnce, Mesh, SkinnedMesh, Vector3, MeshStandardMaterial, SphereGeometry } from 'three';
import { LEG_LAYER, LegLayer } from './locoFix';
import { GLTFLoader, type GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { clone } from 'three/examples/jsm/utils/SkeletonUtils.js';
import { assetUrl } from '../core/assets';
import { renderTick } from '../game/action';
import { activeControl } from '../game/ailment';
import type { MonsterState } from '../game/monster';
import type { MonsterRig, MonsterRigCtx } from './monsterRig';
// 体の形（v0.101.0。docs/spec.md の 41 章、D-211）: 利用者が Hi3D で作ったモデル（Hi3D-2.glb）を、tools/spinegale/hi3d_build.py が、
// これまでの体（spinegale_v3_game.glb。ChatGPT の #50）の骨 77 本と 53 の動きへ付けた GLB（npm run spinegale:build。リポジトリに入れない）。
// 骨・動き・技・当たり判定・追従の表は、これまでのまま（節と動きは、これまでの体の GLB から写してある）。
// 読めない時（ファイルが無い・骨や動きの数が違う）は、これまでの体で続ける。`?spinegale=classic` で、これまでの体。
export const SPINEGALE_HI3D_MODEL = 'assets/models/monsters/spinegale_hi3d.glb';
export const SPINEGALE_CLASSIC_MODEL = 'assets/models/monsters/spinegale_v3_game.glb';
/** どちらの体を使うか。画面の無い所（Node の検査）は、これまでの体。 */
export function spinegaleBody(): 'hi3d' | 'classic' {
  if (typeof window === 'undefined' || typeof document === 'undefined') return 'classic';
  return new URLSearchParams(window.location.search).get('spinegale') === 'classic' ? 'classic' : 'hi3d';
}
interface Loaded { gltf: GLTF; body: 'hi3d' | 'classic' }
/** Hi3D の体が、これまでの体と同じ骨（77 本）・動き（53）と、尾を切る節を持つこと。 */
function sameRig(g: GLTF): boolean {
  let bones = 0;
  g.scene.traverse(o => { if (o instanceof SkinnedMesh) bones = Math.max(bones, o.skeleton.bones.length); });
  return bones === 77 && g.animations.length === 53 && !!g.scene.getObjectByName('tail_05');
}
let cached: Promise<Loaded> | null = null;
function load(): Promise<Loaded> {
  if (!cached) {
    const loader = new GLTFLoader();
    const classic = (): Promise<Loaded> => loader.loadAsync(assetUrl(SPINEGALE_CLASSIC_MODEL)).then(gltf => ({ gltf, body: 'classic' as const }));
    const first: Promise<Loaded> = spinegaleBody() === 'hi3d'
      ? loader.loadAsync(assetUrl(SPINEGALE_HI3D_MODEL)).then(gltf => {
        if (!sameRig(gltf)) throw new Error('骨・動きの数が、これまでの体と違う');
        return { gltf, body: 'hi3d' as const };
      }).catch((e: unknown) => { console.warn('スパインゲイルの Hi3D モデルを読めません。これまでの体で続けます:', e); return classic(); })
      : classic();
    cached = first.catch(err => { cached = null; throw err; });
  }
  return cached;
}
/** モデルが読めなければ出発を開始しない（Hi3D の体が読めない時は、これまでの体）。 */
export async function preloadSpinegale(): Promise<void> { await load(); }
/**
 * 霜棘竜リムゲイル（スパインゲイルの雪山の亜種。v0.108.0。docs/spec.md の 44 章）の色: 絵の明るさで、白・灰青（明るい所）〜紺（縞の暗い所）へ置き換え、
 * 暖かい色（橙の縞・赤い喉袋）は、氷の青へ寄せる。形・骨・動きは同じ（色だけ。描画の側）
 */
function rimeTint(mat: MeshStandardMaterial): void {
  mat.onBeforeCompile = (sh) => {
    sh.fragmentShader = sh.fragmentShader.replace('#include <map_fragment>', `#include <map_fragment>
      {
        vec3 c0 = diffuseColor.rgb;
        float l = dot(c0, vec3(0.299, 0.587, 0.114));
        float warm = clamp((c0.r - c0.b) * 3.0, 0.0, 1.0);
        vec3 ice = mix(vec3(0.035, 0.06, 0.12), vec3(0.72, 0.80, 0.90), smoothstep(0.012, 0.30, l));
        ice = mix(ice, vec3(0.30, 0.55, 0.80) * (0.55 + l * 1.6), warm * 0.45);
        diffuseColor.rgb = ice;
      }`);
  };
  mat.customProgramCacheKey = () => 'spinegale-rime-v1';
  mat.needsUpdate = true;
}
export class SpinegaleRig implements MonsterRig {
  readonly root = new Group();
  /** 種の大きさの倍率（mountMonsterRig が渡す）。歩幅を、ワールドの長さから倍率 1 の長さへ直す */
  private ws = 1;
  /** 読めた体（検査と素材ビューア用）: 'none' = まだ */
  body: 'none' | 'hi3d' | 'classic' = 'none';
  private readonly pending = new Mesh(new SphereGeometry(.35, 12, 8), new MeshStandardMaterial({color: 0x999999}));
  private model: Group | null = null;
  private mixer: AnimationMixer | null = null;
  /** 突進などの間、脚を走りの動きへ寄せる（v0.116.0。locoFix.ts） */
  private legLayer: LegLayer | null = null;
  private clips = new Map<string, AnimationAction>();
  private active: AnimationAction | null = null;
  private cycle = 0;
  private lastPos: Vector3 | null = null;
  private flash = 0;
  private tail = false;
  private readonly flashMaterials: MeshStandardMaterial[] = [];
  /** variant: 'rime' = 霜棘竜リムゲイルの色（v0.108.0） */
  constructor(private readonly variant: 'base' | 'rime' = 'base') {
    this.pending.position.y = 1.2; this.root.add(this.pending);
    void load().then(({ gltf: g, body }) => {
      this.body = body;
      const model = clone(g.scene) as Group;
      model.traverse(o => {
        if (!(o instanceof Mesh)) return;
        o.castShadow = true; o.receiveShadow = true;
        // 個体の破棄・被弾発光がキャッシュ元の材質を変更しないようにする。
        o.geometry = o.geometry.clone();
        const duplicate = (mat: import('three').Material): import('three').Material => {
          const m = mat.clone(); if (m instanceof MeshStandardMaterial) { this.flashMaterials.push(m); if (this.variant === 'rime') rimeTint(m); }
          return m;
        };
        o.material = Array.isArray(o.material) ? o.material.map(duplicate) : duplicate(o.material);
        if(o instanceof SkinnedMesh) o.frustumCulled = false;
      });
      this.root.remove(this.pending); this.pending.geometry.dispose(); this.pending.material.dispose();
      this.model = model; this.root.add(model); this.mixer = new AnimationMixer(model); this.legLayer = new LegLayer(model, g.animations, LEG_LAYER.spinegale!);
      for (const clip of g.animations) this.clips.set(clip.name, this.mixer.clipAction(clip));
    }).catch(e => { this.root.userData.assetError = String(e); console.error('Spinegale model missing or invalid', e); });
  }
  hitFlash(_partIndex: number): void { this.flash = .12; }
  setWorldScale(scale: number): void { this.ws = scale; }
  update(m: MonsterState,c: MonsterRigCtx): void {
    const p = new Vector3(m.pos.x, m.pos.y, m.pos.z);
    const moved = this.lastPos ? Math.hypot(p.x-this.lastPos.x,p.z-this.lastPos.z) : 0;
    this.lastPos = p; this.cycle += moved / this.ws;
    if(!this.mixer || !this.model) return;
    let name='sg_idle', tick=0, loop=true;
    const ail=m.ailments.ticks;
    if(m.dead) { name='sg_death'; tick=m.deadTicks; loop=false; }
    else if(m.captured) { name='sg_capture'; tick=120; loop=false; }
    else if(m.staggerTicks>0 && m.staggerKind) {
      name=m.staggerKind==='topple'?'sg_fall_l':'sg_flinch_body';
      const dur=this.clips.get(name)?.getClip().duration ?? .8;
      tick=(1-m.staggerTicks/Math.max(1,m.staggerTotal))*dur*60; loop=false;
    } else if(m.trapTicks>0){name='sg_trap';tick=c.time*60;}
    else if(['para','paralysis'].includes(String(activeControl(m.ailments)))){name='sg_paralysis';tick=c.time*60;}
    else if(ail.stun>0){name='sg_fall_l';tick=94;loop=false;} // Hold the downed pose; matching 164-tick follow table.
    else if(m.asleep || ail.sleep>0){name='sg_sleep_loop';tick=c.time*60;}
    else if(m.action) {
      name=m.action.def.clip; tick=Math.max(0,renderTick(m.action,c.alpha)); loop=false;
      // Retain the entry and recovery portions and compress only the middle pant phase.
      if(name==='sg_fatigue_full') {
        const D=m.action.def.durationTicks;
        if(D!==600 && tick>=40) tick=tick>=D-50?550+tick-(D-50):40+(tick-40)*510/(D-90);
      }
    } else if(moved>.001){
      const speed=moved/Math.max(c.dt,.001);
      name=m.roam?.limping?'sg_limp':speed>5?'sg_sprint':speed>3.2?'sg_trot':'sg_walk';
      // 歩幅は、動きを測った値（足が地面で止まる。v0.116.0。それまでは短く、足が地面を後ろへ滑っていた）。亜種の倍率は cycle の側で割ってある
      const stride=name==='sg_sprint'?3.24:name==='sg_trot'?2.69:name==='sg_limp'?1.21:1.76;
      tick=this.cycle/stride*(this.clips.get(name)?.getClip().duration??.8)*60;
    } else tick=c.time*60;
    const action=this.clips.get(name)??this.clips.get('sg_idle'); if(!action) return;
    if(this.active!==action){this.active?.stop();this.active=action;action.reset().setLoop(LoopOnce,1);action.clampWhenFinished=true;action.play();}
    const duration=action.getClip().duration;
    action.enabled=true;action.paused=false;action.time=loop?(tick/60)%duration:Math.min(duration-0.00001,Math.max(0,tick/60));this.mixer.update(0); this.legLayer?.apply(m.action?.def.clip ?? null, moved, c.dt, this.cycle);
    const ti=m.def.parts.findIndex(x=>x.id==='tail');const cut=ti>=0&&m.parts[ti]?.severed===true;
    if(cut!==this.tail){this.tail=cut;this.model.getObjectByName('tail_05')?.scale.setScalar(cut ? .001 : 1);}
    this.flash=Math.max(0,this.flash-c.dt);
    for (const mat of this.flashMaterials) mat.emissive.setRGB(this.flash*2,this.flash*.8,this.flash*.35);
  }
}
