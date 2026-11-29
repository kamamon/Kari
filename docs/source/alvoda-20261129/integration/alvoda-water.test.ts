import { describe, expect, it } from 'vitest';
import { Simulation } from '../src/game/sim';
import { monsterShapes, monsterBlockers, applyDamageToMonster } from '../src/game/monster';
import { ALVODA_ID, ALVODA_DIVE, ALVODA_POOL as P, DIVE, isAlvodaWaterLocked } from '../src/game/alvodaWater';
import { baseOptions, loadContent, frame } from './helpers';

describe('Alvoda deep pool integration',()=>{
 it('shares water invulnerability with all part hits and push collision',async()=>{
  const content=await loadContent();
  const sim=new Simulation(content,baseOptions({mapId:P.mapId,monsterId:ALVODA_ID,monsterAttacks:false}));
  const m=sim.monsters[0]!;
  const def=content.actions.get(ALVODA_DIVE)!;
  expect(def.durationTicks).toBe(DIVE.finish);expect(def.hitWindows).toHaveLength(0);
  expect(m.alvoda?.charge).toBe(100);
  expect(monsterShapes(m).length).toBeGreaterThan(0);
  expect(monsterBlockers(m).length).toBeGreaterThan(0);
  expect(isAlvodaWaterLocked(m)).toBe(false);
  // Test action state on the exact half-open boundaries; structural cast creates a minimal run for this isolated assertion.
  for(const t of [29,30,120,246,317,318]){
   m.action={def,tick:t,advanced:false} as NonNullable<typeof m.action>;
   const locked=t>=30&&t<318;
   expect(isAlvodaWaterLocked(m)).toBe(locked);
   expect(monsterShapes(m).length===0).toBe(locked);
   expect(monsterBlockers(m).length===0).toBe(locked);
   if(locked){const hp=m.hp;applyDamageToMonster(m,0,100,'cut',sim);expect(m.hp).toBe(hp);}
  }
  m.action=null;const hp=m.hp;applyDamageToMonster(m,0,10,'cut',sim);expect(m.hp).toBe(hp-10);
  sim.step(frame());
 });
});
