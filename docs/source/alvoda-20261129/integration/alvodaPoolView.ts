import { CylinderGeometry, DoubleSide, Group, Mesh, MeshStandardMaterial, RingGeometry } from 'three';
import { ALVODA_POOL as P } from '../game/alvodaWater';
// Dedicated deep pool surface. Hunter stays on bank; no player swimming system.
export function makeAlvodaPool(y:number):Group{
 const group=new Group();group.name='Alvoda_deep_pool';group.position.set(P.x,y+.07,P.z);
 const surface=new Mesh(new CylinderGeometry(P.r,P.r,.07,96),new MeshStandardMaterial({color:0x185b67,metalness:.18,roughness:.27}));surface.receiveShadow=true;group.add(surface);
 for(let i=0;i<4;i++){
  const r=P.r-.36-i*.60;const ring=new Mesh(new RingGeometry(r-.025,r+.025,96),new MeshStandardMaterial({color:0x7ab9af,transparent:true,opacity:.28-i*.04,side:DoubleSide,depthWrite:false}));ring.rotation.x=-Math.PI/2;ring.position.y=.044+i*.003;group.add(ring);
 }
 const rim=new Mesh(new RingGeometry(P.r,P.r+.35,96),new MeshStandardMaterial({color:0x6d7760,roughness:.96,side:DoubleSide}));rim.rotation.x=-Math.PI/2;rim.position.y=-.01;group.add(rim);return group;
}
