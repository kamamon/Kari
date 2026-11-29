// Shared simulation/render contract for Alvoda only. Tick intervals are [from,to).
// This module is deterministic, independent of Three and has executable tests.
export const ALVODA_ID = 'monster.alvoda';
export const ALVODA_DIVE = `${ALVODA_ID}.dive_refill`;
export const ALVODA_POOL = { x: 906, z: -21, r: 11, shoreX: 906, shoreZ: -7, areaId: 'a3', fieldId: 'field.copperterrace', mapId: 'map.copperterrace.survey' } as const;
export const DIVE = { enter:30, deep:120, rise:246, shore:318, finish:420, retry:1200, seekLimit:360, retryBlocked:600 } as const;
export interface AlvodaWaterState { charge:number; capacity:number; retry:number; seekTicks:number; shoreY:number; }
interface RunLike {def:{actionId:string};tick:number;advanced:boolean}
interface MonsterLike {def:{id:string};action:RunLike|null;dead:boolean;captured:boolean}
export const waterState=():AlvodaWaterState=>({charge:100,capacity:100,retry:0,seekTicks:0,shoreY:0});
export const waterCost=(id:string):number=> (({water_jet:30,water_sweep_l:38,water_sweep_r:38,water_burst:45,back_splash:15} as Record<string,number>)[id.slice(ALVODA_ID.length+1)]??0);
export const isAlvodaDive=(m:MonsterLike):boolean=>m.def.id===ALVODA_ID&&m.action?.def.actionId===ALVODA_DIVE;
export const diveTick=(m:MonsterLike):number=>m.action?Math.max(0,m.action.tick-(m.action.advanced?1:0)):0;
export function isAlvodaWaterLocked(m:MonsterLike):boolean {
 const t=diveTick(m);return !m.dead&&!m.captured&&isAlvodaDive(m)&&t>=DIVE.enter&&t<DIVE.shore;
}
export const poolEnabled=(fieldId:string|null|undefined,mapId:string):boolean=>fieldId?fieldId===ALVODA_POOL.fieldId:mapId===ALVODA_POOL.mapId;
export const ease=(v:number):number=>{const u=Math.max(0,Math.min(1,v));return u*u*(3-2*u);};
export function divePosition(t:number):{x:number;z:number;yaw:number} {
 const p=ALVODA_POOL;
 if(t<DIVE.enter)return {x:p.shoreX,z:p.shoreZ,yaw:Math.PI};
 if(t<DIVE.deep){const u=ease((t-DIVE.enter)/(DIVE.deep-DIVE.enter));return {x:p.x,z:p.shoreZ+(p.z-p.shoreZ)*u,yaw:Math.PI};}
 if(t<DIVE.rise){const u=(t-DIVE.deep)/(DIVE.rise-DIVE.deep),a=u*2*Math.PI;return {x:p.x+2.1*Math.sin(a),z:p.z+1.1*(1-Math.cos(a)),yaw:Math.PI*(1-ease(u))};}
 if(t<DIVE.shore){const u=ease((t-DIVE.rise)/(DIVE.shore-DIVE.rise));return {x:p.x,z:p.z+(p.shoreZ-p.z)*u,yaw:0};}
 return {x:p.shoreX,z:p.shoreZ,yaw:0};
}
// Fixed waypoints only if direct movement to the shore would cross the deep pool.
export function shoreTarget(x:number,z:number):{x:number;z:number}{
 const p=ALVODA_POOL,dx=p.shoreX-x,dz=p.shoreZ-z,L=dx*dx+dz*dz;
 const u=L?Math.max(0,Math.min(1,((p.x-x)*dx+(p.z-z)*dz)/L)):0;
 if(Math.hypot(x+dx*u-p.x,z+dz*u-p.z)>p.r+1.7)return {x:p.shoreX,z:p.shoreZ};
 const side=x>=p.x?1:-1;
 if(z<p.z-2)return {x:p.x+side*(p.r+3.5),z:p.z};
 return {x:p.x+side*(p.r+3.5),z:p.shoreZ};
}
