// ★3 two original models. Simulation remains authoritative; GLB clips are sampled at 60 Hz.
import { AnimationMixer, type AnimationAction, Color, Group, LoopOnce, Mesh, MeshBasicMaterial, MeshStandardMaterial, type Object3D, SkinnedMesh, SphereGeometry, Vector3 } from 'three';
import { GLTFLoader, type GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { assetUrl } from '../core/assets';
import { renderTick } from '../game/action';
import { activeControl } from '../game/ailment';
import type { MonsterState } from '../game/monster';
import { trackSegment } from '../game/tracks';
import type { MonsterRig, MonsterRigCtx } from './monsterRig';

const cached = new Map<string, Promise<GLTF>>();
function load(id: string): Promise<GLTF> {
  let p=cached.get(id);
  if(!p) {
    p=new GLTFLoader().loadAsync(assetUrl('assets/models/monsters/'+id.split('.')[1]+'_game.glb')).catch(e=>{cached.delete(id);throw e;});
    cached.set(id,p);
  }
  return p;
}
export async function preloadRank3(id:string):Promise<void>{await load(id);}

export class Rank3Rig implements MonsterRig {
  readonly root=new Group();
  private mixer:AnimationMixer|null=null;
  private clips=new Map<string,AnimationAction>();
  private current:AnimationAction|null=null;
  private mats=new Map<MeshStandardMaterial,{color:Color;emissive:Color}>();
  private bones=new Map<string,Object3D>();
  private mist:Mesh<SphereGeometry,MeshBasicMaterial>[]=[];
  private last:Vector3|null=null;
  private cycle=0;
  private flash=0;
  private readonly prefix:string;
  constructor(private readonly id:string) {
    this.prefix=id==='monster.dormeya'?'dm_':'gv_';
    if(this.prefix==='dm_')for(let i=0;i<8;i++){
      const mesh=new Mesh(new SphereGeometry(1,12,8),new MeshBasicMaterial({color:0xb4b9d0,transparent:true,opacity:0,depthWrite:false}));
      mesh.visible=false;mesh.renderOrder=4;this.mist.push(mesh);this.root.add(mesh);
    }
    const owned=load(id);cached.delete(id);
    void owned.then(g=>{
      g.scene.traverse(o=>{
        if(o.name)this.bones.set(o.name,o);
        if(!(o instanceof Mesh))return;
        o.castShadow=true;o.receiveShadow=true;
        if(o instanceof SkinnedMesh)o.frustumCulled=false;
        for(const mat of Array.isArray(o.material)?o.material:[o.material])
          if(mat instanceof MeshStandardMaterial&&!this.mats.has(mat))this.mats.set(mat,{color:mat.color.clone(),emissive:mat.emissive.clone()});
      });
      this.root.add(g.scene);this.mixer=new AnimationMixer(g.scene);
      for(const a of g.animations)this.clips.set(a.name,this.mixer.clipAction(a));
      this.root.userData.ready=true;
    }).catch(e=>{this.root.userData.assetError=String(e);console.error('rank3 model missing',id,e);});
  }
  hitFlash(_partIndex:number):void{this.flash=.12;}
  update(m:MonsterState,c:MonsterRigCtx):void{
    const p=new Vector3(m.pos.x,m.pos.y,m.pos.z),moved=this.last?Math.hypot(p.x-this.last.x,p.z-this.last.z):0;
    this.last=p;this.cycle+=moved;if(!this.mixer)return;
    let name=this.prefix+'idle',tick=c.time*60,loop=true;
    const ail=m.ailments.ticks,control=String(activeControl(m.ailments));
    if(m.dead){name=this.prefix+'death';tick=m.deadTicks;loop=false;}
    else if(m.captured){name=this.prefix+'capture';tick=139;loop=false;}
    else if(m.staggerTicks>0&&m.staggerKind){name=this.prefix+(m.staggerKind==='topple'?'topple':'flinch_body');tick=(1-m.staggerTicks/Math.max(1,m.staggerTotal))*(this.clips.get(name)?.getClip().duration??1)*60;loop=false;}
    else if(m.trapTicks>0)name=this.prefix+'trap';
    else if(control==='para'||control==='paralysis')name=this.prefix+'paralysis';
    else if(ail.stun>0){name=this.prefix+'stun';tick=ail.stun%144;}
    else if(m.asleep||ail.sleep>0){name=this.prefix+'sleep';tick=179;loop=false;}
    else if(m.action){name=m.action.def.clip;tick=Math.max(0,renderTick(m.action,c.alpha));loop=false;}
    else if(moved>.001){
      const speed=moved/Math.max(c.dt,.001);
      const gait=m.roam?.limping?'limp':speed>4?'run':'walk';
      name=this.prefix+gait;
      const stride=gait==='run'?3.7:gait==='limp'?1.4:2.5;
      tick=this.cycle/stride*(this.clips.get(name)?.getClip().duration??1)*60;
    }
    const action=this.clips.get(name)??this.clips.get(this.prefix+'idle');if(!action)return;
    if(this.current!==action){this.current?.stop();this.current=action;action.reset().setLoop(LoopOnce,1);action.clampWhenFinished=true;action.play();}
    const duration=action.getClip().duration;action.enabled=true;action.paused=false;
    action.time=loop?(tick/60)%duration:Math.min(duration-.00001,Math.max(0,tick/60));
    this.mixer.update(0);
    const broken=(id:string)=>{const i=m.def.parts.findIndex(q=>q.id===id);return i>=0&&!!m.parts[i]?.broken;};
    // Visual damage is intentionally not allowed to modify collision or simulation.
    this.flash=Math.max(0,this.flash-c.dt);
    for(const [mat,base] of this.mats){
      const damaged=(mat.name==='sac'&&broken('sac'))||(mat.name==='horn'&&broken('horn'))||(mat.name==='back'&&broken('back'));
      mat.color.copy(base.color).multiplyScalar(damaged?.55:1);
      mat.emissive.setRGB(base.emissive.r+this.flash*1.5,base.emissive.g+this.flash*.7,base.emissive.b+this.flash*.3);
    }
    for(const v of this.mist)v.visible=false;
    if(name==='dm_sleep_mist'&&m.action&&!m.dead){
      const w=m.action.def.hitWindows.find(q=>tick>=q.from&&tick<q.to);
      const tr=w?c.content.tracks.get(w.shapeTrack):undefined;
      if(tr){const seg=trackSegment(tr,tick),a=new Vector3(seg.a.x,seg.a.y,seg.a.z),b=new Vector3(seg.b.x,seg.b.y,seg.b.z);
        for(let i=0;i<this.mist.length;i++){const v=this.mist[i]!,u=(i+.5)/this.mist.length;v.position.copy(a).lerp(b,u);v.position.x+=Math.sin(i*2.6+c.time*4)*.2*u;v.scale.setScalar((.32+u*.78)*(broken('sac')?.7:1));v.material.opacity=.20*(1-u*.5);v.visible=true;}
      }
    }
  }
}
