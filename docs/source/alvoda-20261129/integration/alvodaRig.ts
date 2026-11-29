// Kari Alvoda V1: simulation state -> GLB pose. No game-state mutation.
import { AnimationMixer, CylinderGeometry, DoubleSide, MeshBasicMaterial, RingGeometry, type AnimationAction, Color, Group, LoopOnce, Mesh, MeshStandardMaterial, type Object3D, SkinnedMesh, Vector3 } from 'three';
import { GLTFLoader, type GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { assetUrl } from '../core/assets';
import { trackSegment } from '../game/tracks';
import { isAlvodaWaterLocked, isAlvodaDive } from '../game/alvodaWater';
import { renderTick } from '../game/action';
import { activeControl } from '../game/ailment';
import type { MonsterState } from '../game/monster';
import type { MonsterRig, MonsterRigCtx } from './monsterRig';
export const ALVODA_MODEL = 'assets/models/monsters/alvoda_game.glb';
const STRIDE: Record<string,number> = {av_walk:1.35,av_run:2.45,av_limp:.93};
let cached: Promise<GLTF>|null=null;
function load(): Promise<GLTF>{
 if(!cached) cached=new GLTFLoader().loadAsync(assetUrl(ALVODA_MODEL)).catch(e=>{cached=null;throw e;});
 return cached;
}
export async function preloadAlvoda():Promise<void>{await load();}
export class AlvodaRig implements MonsterRig {
 readonly root=new Group(); private mixer:AnimationMixer|null=null;
 private clips=new Map<string,AnimationAction>(); private current:AnimationAction|null=null;
 private bones=new Map<string,Object3D>(); private mats=new Map<MeshStandardMaterial,Color>();
 private beam=new Mesh(new CylinderGeometry(.62,.22,1,18),new MeshBasicMaterial({color:0xa9e7f9,transparent:true,opacity:.76,depthWrite:false}));
 private core=new Mesh(new CylinderGeometry(.30,.12,1,14),new MeshBasicMaterial({color:0xe2f9ff,transparent:true,opacity:.85,depthWrite:false}));
 private ripple=new Mesh(new RingGeometry(1.0,1.16,64),new MeshBasicMaterial({color:0xd9fcff,transparent:true,opacity:.78,side:DoubleSide,depthWrite:false}));
 private last:Vector3|null=null;private cycle=0;private flash=0;
 constructor(){this.beam.visible=this.core.visible=this.ripple.visible=false;this.ripple.rotation.x=-Math.PI/2;this.root.add(this.beam,this.core,this.ripple);const owned=load();cached=null;void owned.then(g=>{
  g.scene.traverse(o=>{if(o.name)this.bones.set(o.name,o);if(!(o instanceof Mesh))return;
   o.castShadow=true;o.receiveShadow=true;if(o instanceof SkinnedMesh)o.frustumCulled=false;
   for(const mat of Array.isArray(o.material)?o.material:[o.material])if(mat instanceof MeshStandardMaterial&&!this.mats.has(mat))this.mats.set(mat,mat.emissive.clone());});
  this.root.add(g.scene);this.mixer=new AnimationMixer(g.scene);for(const c of g.animations)this.clips.set(c.name,this.mixer.clipAction(c));this.root.userData.ready=true;
 }).catch(e=>{this.root.userData.assetError=String(e);console.error('Alvoda GLB load failure',e);});}
 hitFlash(_partIndex:number):void{this.flash=.12;}
 update(m:MonsterState,c:MonsterRigCtx):void{
  const p=new Vector3(m.pos.x,m.pos.y,m.pos.z);const moved=this.last?Math.hypot(p.x-this.last.x,p.z-this.last.z):0;this.last=p;this.cycle+=moved;
  if(!this.mixer)return;let name='av_idle',tick=c.time*60,loop=true;
  const ail=m.ailments.ticks;const ctl=String(activeControl(m.ailments));
  if(m.dead){name='av_death';tick=m.deadTicks;loop=false;}
  else if(m.captured){name='av_capture';tick=139;loop=false;}
  else if(m.staggerTicks>0&&m.staggerKind){name=m.staggerKind==='topple'?'av_topple':'av_flinch_body';const d=this.clips.get(name)?.getClip().duration??.9;tick=(1-m.staggerTicks/Math.max(1,m.staggerTotal))*d*60;loop=false;}
  else if(m.trapTicks>0){name='av_trap';}
  else if(ctl==='para'||ctl==='paralysis'){name='av_paralysis';}
  else if(ail.stun>0){name='av_stun';tick=ail.stun%144;}
  else if(m.asleep||ail.sleep>0){name='av_sleep';tick=0;}
  else if(m.action){name=m.action.def.clip;tick=Math.max(0,renderTick(m.action,c.alpha));loop=false;}
  else if(moved>.001){const speed=moved/Math.max(c.dt,.001);name=m.roam?.limping?'av_limp':speed>4?'av_run':'av_walk';tick=this.cycle/STRIDE[name]!*(this.clips.get(name)?.getClip().duration??1)*60;}
  const a=this.clips.get(name)??this.clips.get('av_idle');if(!a)return;
  if(this.current!==a){this.current?.stop();this.current=a;a.reset().setLoop(LoopOnce,1);a.clampWhenFinished=true;a.play();}
  const duration=a.getClip().duration;a.enabled=true;a.paused=false;a.time=loop?(tick/60)%duration:Math.min(duration-.00001,Math.max(0,tick/60));this.mixer.update(0);
  // Actual jet visualization uses the exact baked collision capsule, not free aiming.
  this.beam.visible=this.core.visible=false;
  const run=m.action;
  if(run&&['av_water_jet','av_water_sweep_l','av_water_sweep_r'].includes(name)){
   const hw=run.def.hitWindows.find(w=>tick>=w.from&&tick<w.to);const tr=hw?c.content.tracks.get(hw.shapeTrack):undefined;
   if(tr){const seg=trackSegment(tr,tick);const start=new Vector3(seg.a.x,seg.a.y,seg.a.z),end=new Vector3(seg.b.x,seg.b.y,seg.b.z);const d=end.clone().sub(start),l=d.length();
    if(l>1e-5)for(const beam of [this.beam,this.core]){beam.position.copy(start).addScaledVector(d,.5);beam.quaternion.setFromUnitVectors(new Vector3(0,1,0),d.clone().normalize());beam.scale.set(1,l,1);beam.visible=true;}
   }
  }
  this.ripple.visible=isAlvodaDive(m)&&isAlvodaWaterLocked(m);this.ripple.position.set(0,.14,0);this.ripple.scale.setScalar(1.5+.6*Math.sin(c.time*5));
  // Break appearance: mark injured fin membrane / tail by color rather than shrinking hit shapes.
  const broken=(id:string)=>{const i=m.def.parts.findIndex(p=>p.id===id);return i>=0&&!!m.parts[i]?.broken;};
  const finBroken=broken('fin'),tailBroken=broken('tail');
  for(const [mat] of this.mats){if(mat.name==='fin')mat.color.set(finBroken?0x9c7564:0xffffff);if(mat.name==='finblue')mat.color.set(tailBroken?0x8c98a4:0xffffff);}
  // Water reserve indication in paired sac mesh: do not alter actual collision shape.
  const astate=m.alvoda;const fill=astate?astate.charge/Math.max(1,astate.capacity):1;this.root.userData.waterReserve=fill;
  this.flash=Math.max(0,this.flash-c.dt);for(const [mat,base] of this.mats)mat.emissive.setRGB(base.r+this.flash*1.5,base.g+this.flash*.7,base.b+this.flash*.3);
 }
}
