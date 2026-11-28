import { AnimationMixer, PointLight, Vector3 } from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
export async function mount(app:any,quality:string){
 const v=app.view,s=app.sim,p=s.player;
 const g=await new GLTFLoader().loadAsync('/Kari/assets/models/monsters/borgam_preview/borgam_'+quality+'.glb');
 const root=g.scene;root.name='borgam-preview';let bones=0,triangles=0,maps=0,furMasks=0,crystalEmission=false;
 root.traverse((o:any)=>{if(o.isMesh){o.castShadow=true;o.receiveShadow=true;}if(o.isSkinnedMesh){o.frustumCulled=false;bones=Math.max(bones,o.skeleton.bones.length);triangles+=o.geometry.index.count/3;if(o.material.map&&o.material.normalMap&&o.material.roughnessMap)maps++;if(o.material.name.startsWith('fur_card')&&o.material.alphaTest>.3)furMasks++;if(o.material.name==='crystal'&&o.material.emissiveMap)crystalEmission=true;}});
 if(bones!==92||g.animations.length!==35||triangles!==(quality==='master'?3300252:411155)||maps!==11||furMasks!==2||!crystalEmission||g.parser.json.extras?.materialDesign!=='borgam-art-groom-pbr-v2')throw Error('Borgam GLB mismatch '+JSON.stringify({bones,triangles,maps,clips:g.animations.length}));
 const area=s.field.areas.find((x:any)=>x.id==='a2'),x=area.center.x,z=area.center.z,y=s.world.groundHeight(x,z);
 root.position.set(x,y+.055,z);root.rotation.y=0.02;
 const mixer=new AnimationMixer(root),clip=g.animations.find(a=>a.name==='bg_roar')!;mixer.clipAction(clip).play();mixer.setTime(.92);
 v.scene.add(root);s.areaId=area.id;
 for(const m of s.monsters)m.aiEnabled=false;
 const px=x+3.35,pz=z+6.25,yaw=Math.atan2(x-px,z-pz);p.pos={x:px,y:s.world.groundHeight(px,pz),z:pz};p.prevPos={...p.pos};p.yaw=yaw;p.prevYaw=yaw;p.drawn=false;v.cam.snap(yaw);v.cam.pitch=.045;v.cam.distance=4.6;
 const label=document.createElement('div');label.textContent='Borgam V2 / Development preview - combat not connected';Object.assign(label.style,{position:'fixed',left:'50%',bottom:'12px',transform:'translateX(-50%)',zIndex:9999,background:'rgba(15,22,20,.78)',color:'#fff',font:'16px sans-serif',padding:'7px 14px',borderRadius:'4px',pointerEvents:'none'});document.body.append(label);
 (window as any).__borgam={app,root,mixer,x,y,z,quality,label,report:{version:'0.83.0',quality,triangles,bones,maps,furMasks,crystalEmission,materialDesign:g.parser.json.extras.materialDesign,clips:g.animations.length,field:s.field.id,area:area.id,previewOnly:true}};
 return (window as any).__borgam.report;
}
export function closeView(){
 const b=(window as any).__borgam,v=b.app.view,cam=v.cam.camera;
 const at=new Vector3(b.x,b.y+2.05,b.z+.2);
 v.cam.update=()=>{cam.position.set(b.x+6.2,b.y+2.9,b.z+7.9);cam.fov=49;cam.updateProjectionMatrix();cam.lookAt(at);};
 // Close camera only; retain actual field, lighting, PBR and WebGL renderer.
 v.cam.update();v.hunter.root.visible=false;
 v.render();
}

export function improveLighting(){
 const b=(window as any).__borgam,v=b.app.view;
 const face=new PointLight(0xffecd3,24,12,2);face.position.set(b.x+2.1,b.y+3.6,b.z+4.6);
 const rim=new PointLight(0xc5d9ff,18,12,2);rim.position.set(b.x-3.6,b.y+4.8,b.z-2.4);
 const crystal=new PointLight(0x88adff,10,5.5,2);crystal.position.set(b.x+1.9,b.y+2.4,b.z+1.8);
 v.scene.add(face,rim,crystal);b.label.textContent='Borgam V2 / Development preview - localized lighting';
 v.render();
}
