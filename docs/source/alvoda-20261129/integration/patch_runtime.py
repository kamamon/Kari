"""Anchor-checked patch plan. Imported by install_candidate.py. No edits on import."""
def patch_runtime(patch):
 # Shared deterministic rules (included in package) are used by simulation and rendering.
 patch('src/game/monster.ts',"import { sampleCurve } from './tracks';", "import { sampleCurve } from './tracks';\nimport { ALVODA_ID, ALVODA_DIVE, ALVODA_POOL, DIVE, waterState, waterCost, isAlvodaDive, isAlvodaWaterLocked, poolEnabled, divePosition, shoreTarget, type AlvodaWaterState } from './alvodaWater';\nimport { headingTo } from './roam';")
 patch('src/game/monster.ts','export interface MonsterState {','export interface MonsterState {\n  alvoda?: AlvodaWaterState;')
 patch('src/game/monster.ts',"    ...(def.id === 'monster.borgam' ? { borgam: borgamState(def.borgamRank ?? 1) } : {}),", "    ...(def.id === 'monster.borgam' ? { borgam: borgamState(def.borgamRank ?? 1) } : {}),\n    ...(def.id === ALVODA_ID ? { alvoda: waterState() } : {}),")
 patch('src/game/monster.ts','export function monsterShapes(m: MonsterState): WorldShape[] {','export function monsterShapes(m: MonsterState): WorldShape[] {\n  if (isAlvodaWaterLocked(m)) return [];')
 patch('src/game/monster.ts','export function monsterBlockers(m: MonsterState): { x: number; z: number; r: number }[] {','export function monsterBlockers(m: MonsterState): { x: number; z: number; r: number }[] {\n  if (isAlvodaWaterLocked(m)) return [];')
 patch('src/game/monster.ts','      (!m.borgam || borgamCan(m, c.actionId)) &&','      (!m.borgam || borgamCan(m, c.actionId)) &&\n      (!m.alvoda || (m.alvoda.charge >= waterCost(c.actionId) && !(c.actionId.includes("water_sweep_") && alvodaBroken(m,"fin")) && !(c.actionId.endsWith(".back_splash") && alvodaBroken(m,"tail")))) &&')
 patch('src/game/monster.ts','function begin(m: MonsterState, actionId: string, ctx: SimCtx): void {','''function alvodaBroken(m: MonsterState,id:string):boolean {
  const i=m.def.parts.findIndex(p=>p.id===id);return i>=0&&!!m.parts[i]?.broken;
}
function alvodaPoolHere(m:MonsterState,ctx:SimCtx):boolean{
  return m.def.id===ALVODA_ID&&poolEnabled(ctx.field?.id,ctx.world.map.id)&&ctx.world.areaAt(m.pos.x,m.pos.z)===ctx.world.areaAt(ALVODA_POOL.x,ALVODA_POOL.z);
}
function alvodaLandBlockers(m:MonsterState,ctx:SimCtx){return alvodaPoolHere(m,ctx)?[ALVODA_POOL]:[];}
/** Land-only approach. Cancel after 6s if blocked; never lock in a perpetual refill attempt. */
function seekAlvodaWater(m:MonsterState,ctx:SimCtx):boolean{
  const av=m.alvoda;if(!av||av.charge>=25||av.retry>0||!alvodaPoolHere(m,ctx)){if(av)av.seekTicks=0;return false;}
  if(++av.seekTicks>DIVE.seekLimit){av.seekTicks=0;av.retry=DIVE.retryBlocked;return false;}
  const p=ALVODA_POOL;const distance=Math.hypot(p.shoreX-m.pos.x,p.shoreZ-m.pos.z);
  if(distance>.18){
    const q=shoreTarget(m.pos.x,m.pos.z);const heading=headingTo(m,q.x,q.z,ctx);
    m.yaw=turnToward(m.yaw,heading,110*DEG/60);const f=forwardOf(m.yaw);
    const d=Math.min(distance,4.8/60);if(Math.abs(angleDiff(m.yaw,heading))<65*DEG)ctx.world.move(m.pos,m.def.bodyRadius,f.x*d,f.z*d,[p]);
    return true;
  }
  m.yaw=turnToward(m.yaw,Math.PI,120*DEG/60);if(Math.abs(angleDiff(m.yaw,Math.PI))>.05)return true;
  m.pos.x=p.shoreX;m.pos.z=p.shoreZ;m.pos.y=ctx.world.groundHeight(p.shoreX,p.shoreZ);m.yaw=Math.PI;
  av.shoreY=m.pos.y;av.seekTicks=0;av.retry=DIVE.retry;begin(m,ALVODA_DIVE,ctx);return true;
}
function begin(m: MonsterState, actionId: string, ctx: SimCtx): void {
  if(m.alvoda)m.alvoda.charge=Math.max(0,m.alvoda.charge-waterCost(actionId));''')
 patch('src/game/monster.ts','  if (m.captured) return;\n  const fa = m.frostald;', '''  if (m.captured) return;
  const av=m.alvoda;
  if(av){if(av.retry>0)av.retry--;av.capacity=alvodaBroken(m,'sac')?55:100;av.charge=Math.min(av.capacity,av.charge);}
  const fa = m.frostald;''')
 patch('src/game/monster.ts','if (m.roam && stepRoam(m, sameArea, ctx)) return;', 'if (m.roam && !isAlvodaDive(m) && stepRoam(m, sameArea, ctx)) return;')
 patch('src/game/monster.ts','  if (!m.action) {\n    if(vn&&active&&vn.charge<26){', '''  if (!m.action) {
    if(av&&active&&!m.pendingRoar&&seekAlvodaWater(m,ctx)){
      if(!m.action)return;
    } else if(vn&&active&&vn.charge<26){''')
 patch('src/game/monster.ts','ctx.world.move(m.pos, def.bodyRadius, f.x * step, f.z * step);','ctx.world.move(m.pos, def.bodyRadius, f.x * step, f.z * step, alvodaLandBlockers(m,ctx));')
 patch('src/game/monster.ts','ctx.world.move(m.pos, def.bodyRadius, f.x * d, f.z * d);','ctx.world.move(m.pos, def.bodyRadius, f.x * d, f.z * d, alvodaLandBlockers(m,ctx));')
 patch('src/game/monster.ts','  const t = run.tick;\n  if (active && adef.turning', '''  const t = run.tick;
  // Entire water excursion is a single action; all paths return to the same dry shore.
  if(av&&adef.actionId===ALVODA_DIVE){const p=divePosition(t);m.pos.x=p.x;m.pos.z=p.z;m.pos.y=av.shoreY;m.yaw=p.yaw;if(t===DIVE.shore)av.charge=av.capacity;}
  if (active && adef.turning''')
 patch('src/game/monster.ts','function markDead(m: MonsterState): void {\n  m.dead = true;','''function markDead(m: MonsterState): void {
  // Previously-applied poison still ticks. Recover a corpse to shore, never strand carve loot underwater.
  if(m.alvoda&&isAlvodaWaterLocked(m)){m.pos.x=ALVODA_POOL.shoreX;m.pos.z=ALVODA_POOL.shoreZ;m.pos.y=m.alvoda.shoreY;m.prevPos={...m.pos};m.yaw=0;}
  m.dead = true;''')
 patch('src/game/monster.ts','export function applyDamageToMonster(m: MonsterState, partIndex: number, damage: number, type: DamageType, ctx: SimCtx, partScale = 1): void {\n  if (m.dead || m.captured || damage <= 0) return;', 'export function applyDamageToMonster(m: MonsterState, partIndex: number, damage: number, type: DamageType, ctx: SimCtx, partScale = 1): void {\n  if (m.dead || m.captured || damage <= 0 || isAlvodaWaterLocked(m)) return;')
 # Melee + projectile use monsterShapes(), covering all 11 families. Also exclude item and capture paths.
 patch('src/game/sim.ts',"import { applyDamageToMonster, createMonster, monsterBlockers, monsterShapes, stepMonster, type MonsterState } from './monster';", "import { applyDamageToMonster, createMonster, monsterBlockers, monsterShapes, stepMonster, type MonsterState } from './monster';\nimport { ALVODA_ID, ALVODA_POOL, isAlvodaWaterLocked, poolEnabled } from './alvodaWater';")
 patch('src/game/sim.ts','    for (const m of this.monsters) if (!m.dead) out.push(...monsterBlockers(m));', '''    for (const m of this.monsters) if (!m.dead) out.push(...monsterBlockers(m));
    if(this.monsters.some(m=>m.def.id===ALVODA_ID)&&poolEnabled(this.field?.id,this.world.map.id)&&(!this.field||this.areaId===ALVODA_POOL.areaId))out.push(ALVODA_POOL);''')
 patch('src/game/sim.ts','      if (m.dead || m.captured || m.herd) continue;\n      const dx = m.pos.x - p.pos.x, dz = m.pos.z - p.pos.z;\n      const dist = Math.max(0, Math.hypot(dx, dz) - m.def.bodyRadius);\n      if (dist > q.range', '      if (m.dead || m.captured || m.herd || isAlvodaWaterLocked(m)) continue;\n      const dx = m.pos.x - p.pos.x, dz = m.pos.z - p.pos.z;\n      const dist = Math.max(0, Math.hypot(dx, dz) - m.def.bodyRadius);\n      if (dist > q.range')
 patch('src/game/sim.ts','if (m.dead || m.captured || m.trapTicks > 0 || m.herd) continue;', 'if (m.dead || m.captured || m.trapTicks > 0 || m.herd || isAlvodaWaterLocked(m)) continue;')
 patch('src/game/sim.ts','if (m.dead || m.captured || !m.def.captureAllowed || !c) continue;', 'if (m.dead || m.captured || !m.def.captureAllowed || !c || isAlvodaWaterLocked(m)) continue;')
 patch('src/game/sim.ts','      if (m.borgam) parts.push(m.borgam.charge, m.borgam.capacity, m.borgam.rank);','      if (m.borgam) parts.push(m.borgam.charge, m.borgam.capacity, m.borgam.rank);\n      if(m.alvoda)parts.push(m.alvoda.charge,m.alvoda.capacity,m.alvoda.retry,m.alvoda.seekTicks,m.alvoda.shoreY);')
 # Preserve other rigs and preloads. These anchors match Kari v0.87.0.
 patch('src/render/view.ts',"import { BorgamRig } from './borgamRig';", "import { BorgamRig } from './borgamRig';\nimport { AlvodaRig } from './alvodaRig';\nimport { makeAlvodaPool } from './alvodaPoolView';\nimport { ALVODA_ID, ALVODA_POOL, poolEnabled, isAlvodaWaterLocked } from '../game/alvodaWater';")
 patch('src/render/view.ts',"const rig: MonsterRig = m.def.id === 'monster.borgam' ?", "const rig: MonsterRig = m.def.id === ALVODA_ID ? new AlvodaRig() : m.def.id === 'monster.borgam' ?")
 patch('src/render/view.ts','    this.scene.add(this.hunter.root, this.playerShadow);', '''    if(!sim.field&&poolEnabled(null,sim.world.map.id)&&sim.monsters.some(m=>m.def.id===ALVODA_ID))this.arena.group.add(makeAlvodaPool(sim.world.groundHeight(ALVODA_POOL.x,ALVODA_POOL.z)));
    this.scene.add(this.hunter.root, this.playerShadow);''')
 patch('src/render/view.ts','      g.visible = false;\n      this.areaGroups.set(area.id, g);', '''      if(field.id===ALVODA_POOL.fieldId&&area.id===ALVODA_POOL.areaId&&sim.monsters.some(m=>m.def.id===ALVODA_ID))g.add(makeAlvodaPool(sim.world.groundHeight(ALVODA_POOL.x,ALVODA_POOL.z)));
      g.visible = false;
      this.areaGroups.set(area.id, g);''')
 patch('src/app.ts',"import { preloadBorgam } from './render/borgamRig';", "import { preloadBorgam } from './render/borgamRig';\nimport { preloadAlvoda } from './render/alvodaRig';")
 patch('src/app.ts',"|| quest.targetMonsterId === 'monster.borgam') {", "|| quest.targetMonsterId === 'monster.borgam' || quest.targetMonsterId === 'monster.alvoda') {")
 patch('src/app.ts',"void (quest.targetMonsterId==='monster.borgam'?preloadBorgam():", "void (quest.targetMonsterId==='monster.alvoda'?preloadAlvoda():quest.targetMonsterId==='monster.borgam'?preloadBorgam():")

 patch('src/game/sim.ts','  ): boolean {\n    const p = this.player;\n    const C = this.content;\n    const weapon = weaponOf(p, C);','  ): boolean {\n    if(isAlvodaWaterLocked(m))return false;\n    const p = this.player;\n    const C = this.content;\n    const weapon = weaponOf(p, C);')
 patch('src/render/view.ts','!!m && !m.dead && !m.captured && this.shown(sim, m) && Math.hypot(m.pos.x - p.x, m.pos.z - p.z) <= 70','!!m && !m.dead && !m.captured && !isAlvodaWaterLocked(m) && this.shown(sim, m) && Math.hypot(m.pos.x - p.x, m.pos.z - p.z) <= 70')
