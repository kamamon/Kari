import assert from 'node:assert/strict';
import { ALVODA_ID, ALVODA_DIVE, ALVODA_POOL as P, DIVE, waterState, waterCost, isAlvodaWaterLocked, divePosition, poolEnabled } from './alvodaWater.ts';
const m={def:{id:ALVODA_ID},action:{def:{actionId:ALVODA_DIVE},tick:0,advanced:false},dead:false,captured:false};
for(let t=0;t<DIVE.finish;t++){m.action.tick=t;assert.equal(isAlvodaWaterLocked(m),t>=DIVE.enter&&t<DIVE.shore);m.action.tick=t+1;m.action.advanced=true;assert.equal(isAlvodaWaterLocked(m),t>=DIVE.enter&&t<DIVE.shore);m.action.advanced=false;}
for(const t of [0,29,318,419,420])assert.deepEqual(divePosition(t),{x:P.shoreX,z:P.shoreZ,yaw:t<30?Math.PI:0});
for(let t=DIVE.deep;t<DIVE.rise;t++){const p=divePosition(t);assert(Math.hypot(p.x-P.x,p.z-P.z)<P.r-6.1);}
for(let t=1;t<=DIVE.finish;t++){const a=divePosition(t-1),b=divePosition(t);assert(Math.hypot(a.x-b.x,a.z-b.z)<=.51);}
m.action.tick=100;m.dead=true;assert(!isAlvodaWaterLocked(m));m.dead=false;m.captured=true;assert(!isAlvodaWaterLocked(m));m.captured=false;m.def.id='monster.galdros';assert(!isAlvodaWaterLocked(m));m.def.id=ALVODA_ID;m.action=null;assert(!isAlvodaWaterLocked(m));
const v=waterState();for(const a of ['water_jet','water_sweep_l','water_jet'])v.charge=Math.max(0,v.charge-waterCost(ALVODA_ID+'.'+a));assert.equal(v.charge,2);v.capacity=55;v.charge=v.capacity;assert.equal(v.charge,55);assert.equal(waterCost(ALVODA_ID+'.bite'),0);assert(poolEnabled(P.fieldId,P.mapId));assert(!poolEnabled('field.basin',P.mapId));assert(poolEnabled(null,P.mapId));console.log('PASS: 840 water lock boundary checks, complete 420-tick path, submerged circle, dry return, other monsters, charge and map guards');
