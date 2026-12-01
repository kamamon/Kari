import { AnimationMixer, type AnimationAction, Group, LoopOnce, Mesh, SkinnedMesh, Vector3, MeshStandardMaterial, SphereGeometry } from 'three';
import { fixLocomotion, LEG_LAYER, LegLayer, LOCO_FIX } from './locoFix';
import { GLTFLoader, type GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { assetUrl } from '../core/assets';
import { renderTick } from '../game/action';
import { activeControl } from '../game/ailment';
import type { MonsterState } from '../game/monster';
import type { MonsterRig, MonsterRigCtx } from './monsterRig';
let cached: Promise<GLTF> | null = null;
/**
 * 体の GLB（骨 79 本・56 の動きは、どれも同じ）。
 * 通常は、利用者が Hi3D で作ったモデルを骨へ付けた体（v0.99.0。tools/frostald/hi3d_build.py。高密度版 200 万三角形）。
 * `?frostaldQuality=game`（または low）で軽い版（40 万三角形）。`?frostald=classic` で、これまでの体（ChatGPT の organic-v6）。
 */
export function frostaldModelPath(search: string): string {
  const q = new URLSearchParams(search);
  const quality = q.get('frostaldQuality');
  const low = quality === 'game' || quality === 'low';
  if (q.get('frostald') === 'classic') return low ? 'assets/models/monsters/frostald_game.glb' : 'assets/models/monsters/frostald_hd/frostald.gltf';
  return low ? 'assets/models/monsters/frostald_hi3d_game.glb' : 'assets/models/monsters/frostald_hi3d.glb';
}
function load(): Promise<GLTF> {
  const path = frostaldModelPath(typeof window !== 'undefined' ? window.location.search : '');
  if (!cached) cached = new GLTFLoader().loadAsync(assetUrl(path)).catch(err => { cached = null; throw err; });
  return cached;
}
/** モデルが読めなければ出発を開始しない。 */
export async function preloadFrostald(): Promise<void> { await load(); }
export class FrostaldRig implements MonsterRig {
  readonly root = new Group();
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
  constructor() {
    this.pending.position.y = 1.2; this.root.add(this.pending);
    // Transfer ownership of the preloaded scene to this rig, rather than cloning >1M vertices.
    // Each subsequent individual gets its own load; disposed views never share GPU resources.
    const owned = load();
    cached = null;
    void owned.then(g => {
      const model = g.scene;
      model.traverse(o => {
        if (!(o instanceof Mesh)) return;
        o.castShadow = true; o.receiveShadow = true;
        // This scene owns its geometry and materials. Deduplicate shared material references.
        for (const mat of Array.isArray(o.material) ? o.material : [o.material]) {
          if (mat instanceof MeshStandardMaterial && !this.flashMaterials.includes(mat)) this.flashMaterials.push(mat);
        }
        if(o instanceof SkinnedMesh) o.frustumCulled = false;
      });
      this.root.remove(this.pending); this.pending.geometry.dispose(); this.pending.material.dispose();
      this.model = model; this.root.add(model); this.mixer = new AnimationMixer(model); this.legLayer = new LegLayer(model, g.animations, LEG_LAYER.frostald!);
      // v0.116.0（D-225）: 歩き・走りの足の運びを直す（地面の足が後ろへ下がる向きへ。src/render/locoFix.ts）
      fixLocomotion(g.animations, LOCO_FIX.frostald);
      for (const clip of g.animations) this.clips.set(clip.name, this.mixer.clipAction(clip));
    }).catch(e => { this.root.userData.assetError = String(e); console.error('Frostald model missing or invalid', e); });
  }
  hitFlash(_partIndex: number): void { this.flash = .12; }
  update(m: MonsterState,c: MonsterRigCtx): void {
    const p = new Vector3(m.pos.x, m.pos.y, m.pos.z);
    const moved = this.lastPos ? Math.hypot(p.x-this.lastPos.x,p.z-this.lastPos.z) : 0;
    this.lastPos = p; this.cycle += moved;
    if(!this.mixer || !this.model) return;
    let name='fa_idle', tick=0, loop=true;
    const ail=m.ailments.ticks;
    if(m.dead) { name='fa_death'; tick=m.deadTicks; loop=false; }
    else if(m.captured) { name='fa_capture'; tick=120; loop=false; }
    else if(m.staggerTicks>0 && m.staggerKind) {
      name=m.staggerKind==='topple'?'fa_fall_l':'fa_flinch_body';
      const dur=this.clips.get(name)?.getClip().duration ?? .8;
      tick=(1-m.staggerTicks/Math.max(1,m.staggerTotal))*dur*60; loop=false;
    } else if(m.trapTicks>0){name='fa_trap';tick=c.time*60;}
    else if(['para','paralysis'].includes(String(activeControl(m.ailments)))){name='fa_paralysis';tick=c.time*60;}
    else if(ail.stun>0){name='fa_stun';tick=ail.stun%164;loop=true;} // Hold the downed pose; matching 164-tick follow table.
    else if(m.asleep || ail.sleep>0){name='fa_sleep_loop';tick=c.time*60;}
    else if(m.action) {
      name=m.action.def.clip; tick=Math.max(0,renderTick(m.action,c.alpha)); loop=false;
    } else if(moved>.001){
      const speed=moved/Math.max(c.dt,.001);
      name=m.roam?.limping?'fa_limp':speed>5?'fa_sprint':speed>3.2?'fa_trot':'fa_walk';
      // 歩幅は、直した動き（locoFix.ts）を測った値（足が地面で止まる。v0.116.0）
      const stride=name==='fa_sprint'?2.22:name==='fa_trot'?2.12:name==='fa_limp'?1.24:1.64;
      tick=this.cycle/stride*(this.clips.get(name)?.getClip().duration??.8)*60;
    } else tick=c.time*60;
    const action=this.clips.get(name)??this.clips.get('fa_idle'); if(!action) return;
    if(this.active!==action){this.active?.stop();this.active=action;action.reset().setLoop(LoopOnce,1);action.clampWhenFinished=true;action.play();}
    const duration=action.getClip().duration;
    action.enabled=true;action.paused=false;action.time=loop?(tick/60)%duration:Math.min(duration-0.00001,Math.max(0,tick/60));this.mixer.update(0); this.legLayer?.apply(m.action?.def.clip ?? null, moved, c.dt, this.cycle);
    const ti=m.def.parts.findIndex(x=>x.id==='tail');const cut=ti>=0&&m.parts[ti]?.severed===true;
    this.tail=cut; this.model.getObjectByName('tail_05')?.scale.setScalar(cut ? .001 : 1);
    const mi=m.def.parts.findIndex(x=>x.id==='mane'); const broken=mi>=0&&!!m.parts[mi]?.broken;
    const charge=m.frostald ? m.frostald.charge/Math.max(1,m.frostald.capacity) : 1;
    for(const side of ['l','r'])for(let i=1;i<=6;i++)this.model.getObjectByName('mane_'+side+'_'+String(i).padStart(2,'0'))?.scale.setScalar((broken?.68:1)*(.82+.18*charge));
    this.flash=Math.max(0,this.flash-c.dt);
    for (const mat of this.flashMaterials) mat.emissive.setRGB(this.flash*2,this.flash*.8,this.flash*.35);
  }
}
