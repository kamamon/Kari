// Opt-in preview: share GaldrosRig's existing bone objects and bind inverses.
import { Float32BufferAttribute, Group, Matrix4, Mesh, MeshStandardMaterial, Skeleton, SkinnedMesh, Uint16BufferAttribute } from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { assetUrl } from '../core/assets';
type Meta={vertexCount:number;boneNames:string[];modelSHA256:string;skinSHA256:string};
async function checkedFetch(path:string):Promise<Response>{
  const r=await fetch(assetUrl('assets/models/'+path));if(!r.ok)throw Error(path+': '+r.status);return r;
}
async function sha(data:ArrayBuffer):Promise<string>{
  return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',data)),b=>b.toString(16).padStart(2,'0')).join('');
}
export class GaldrosHi3dPreview {
  private mesh?:SkinnedMesh;
  private readonly originals:SkinnedMesh[];
  constructor(private root:Group,skeleton:Skeleton,flash:{value:Float32Array}){
    this.originals=root.children.filter((o):o is SkinnedMesh=>o instanceof SkinnedMesh);
    if(typeof window!=='undefined'&&new URLSearchParams(window.location.search).get('hi3dGaldros')==='1'){
      void this.load(skeleton,flash).catch(e=>console.warn('Galdros Hi3D preview fallback',e));
    }
  }
  private async load(skeleton:Skeleton,flash:{value:Float32Array}):Promise<void>{
    const [mr,br,jr]=await Promise.all([checkedFetch('galdros_hi3d_review.glb'),checkedFetch('galdros_hi3d_skin.bin'),checkedFetch('galdros_hi3d_skin.json')]);
    const [model,skin,meta]=await Promise.all([mr.arrayBuffer(),br.arrayBuffer(),jr.json() as Promise<Meta>]);
    if(await sha(model)!==meta.modelSHA256||await sha(skin)!==meta.skinSHA256)throw Error('asset hash mismatch');
    const n=meta.vertexCount;
    if(!Number.isSafeInteger(n)||n<1||skin.byteLength!==25*n||meta.boneNames.length!==79||skeleton.bones.length!==79||meta.boneNames.some((b,i)=>b!==skeleton.bones[i]!.name))throw Error('skin contract mismatch');
    const gltf=await new GLTFLoader().parseAsync(model,'');
    const meshes:Mesh[]=[];gltf.scene.traverse(o=>{if(o instanceof Mesh)meshes.push(o);});
    if(meshes.length!==1)throw Error('expected one source primitive');
    const source=meshes[0]!;
    if(source.geometry.getAttribute('position').count!==n||!(source.material instanceof MeshStandardMaterial))throw Error('geometry contract mismatch');
    const ji=new Uint16Array(skin,0,4*n), w=new Float32Array(skin,8*n,4*n), parts=new Uint8Array(skin,24*n,n);
    for(let i=0;i<n;i++){
      let sum=0;for(let k=0;k<4;k++){const p=4*i+k;if(ji[p]!>=79||!Number.isFinite(w[p]!)||w[p]!<0)throw Error('bad weight');sum+=w[p]!;}
      if(Math.abs(sum-1)>0.001||parts[i]!>=8)throw Error('bad weight sum or part');
    }
    const g=source.geometry;g.setAttribute('skinIndex',new Uint16BufferAttribute(ji,4));g.setAttribute('skinWeight',new Float32BufferAttribute(w,4));g.setAttribute('aPart',new Float32BufferAttribute(Float32Array.from(parts),1));
    const mat=source.material;
    mat.onBeforeCompile=shader=>{
      shader.uniforms.uFlash=flash;
      shader.vertexShader=shader.vertexShader.replace('#include <common>','#include <common>\nattribute float aPart;\nuniform float uFlash[8];\nvarying float vFlash;').replace('#include <begin_vertex>','#include <begin_vertex>\nvFlash=uFlash[int(aPart+0.5)];');
      shader.fragmentShader=shader.fragmentShader.replace('#include <common>','#include <common>\nvarying float vFlash;').replace('#include <emissivemap_fragment>','#include <emissivemap_fragment>\ntotalEmissiveRadiance+=vec3(0.9,0.7,0.4)*vFlash;');
    };
    mat.customProgramCacheKey=()=> 'galdros-hi3d-preview-flash';
    const candidate=new SkinnedMesh(g,mat);candidate.name='galdros_hi3d_preview';
    candidate.bind(skeleton,new Matrix4());candidate.castShadow=true;candidate.frustumCulled=false;candidate.visible=false;
    this.root.add(candidate);this.mesh=candidate;
  }
  setState(headBroken:boolean,backBroken:boolean,severed:boolean):void{
    if(!this.mesh)return;
    // Deliberate preview-only fallback for missing fractured/segmented source geometry.
    const active=!headBroken&&!backBroken&&!severed;
    this.mesh.visible=active;
    for(const old of this.originals){
      const normal=old.name==='cap'?!headBroken:old.name==='dome'||old.name==='domeRim'?!backBroken:old.name==='core'?backBroken:true;
      old.visible=!active&&normal;
    }
  }
}
