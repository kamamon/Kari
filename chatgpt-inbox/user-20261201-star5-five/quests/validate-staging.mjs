#!/usr/bin/env node
// Staging check. Temporary type-check files stay in this inbox directory and are removed.
// This does not register content, modify game files, or claim playable monsters.
import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const repo = path.resolve(here, '../../..');
const json = (p) => JSON.parse(readFileSync(p, 'utf8'));
const staged = (p) => json(path.join(here, p));
const live = (p) => json(path.join(repo, 'public/data', p));
const quests = staged('quests_star5.json');
const board = staged('quest_board.additions.json');
const arena = staged('map.whitefrost.rift.proposed.json');
const routes = staged('field_routes.additions.json');
const plan = staged('activation.json');

// Use the repository's installed tsc CLI (TypeScript 7 uses a different JS API).
// The generated literal is checked against the real schema; no game source is changed.
const temporary = mkdtempSync(path.join(here, '.quest-typecheck-'));
const schemaImport = path.relative(temporary, path.join(repo, 'src/data/schemas')).split(path.sep).join('/');
const source = [
  `import type { QuestDef, QuestBoardDef, MapDef, FieldDef } from ${JSON.stringify(schemaImport)};`,
  `const quests = ${JSON.stringify(quests)} satisfies { schemaVersion: number; quests: QuestDef[] };`,
  `const board = ${JSON.stringify(board)} satisfies QuestBoardDef;`,
  `const arena = ${JSON.stringify(arena)} satisfies MapDef;`,
  `const routes = ${JSON.stringify(routes.fields.map((f) => ({ routes: f.routes })))} satisfies Pick<FieldDef, 'routes'>[];`,
].join('\n');
try {
  writeFileSync(path.join(temporary, 'staging.ts'), source);
  writeFileSync(path.join(temporary, 'tsconfig.json'), JSON.stringify({ compilerOptions: { noEmit: true, strict: true, skipLibCheck: true, target: 'ES2022', module: 'ESNext', moduleResolution: 'Bundler', types: [] }, files: ['staging.ts'] }));
  execFileSync(process.execPath, [path.join(repo, 'node_modules/typescript/bin/tsc'), '--project', path.join(temporary, 'tsconfig.json'), '--pretty', 'false'], { cwd: repo, stdio: 'pipe' });
} catch (error) {
  throw new Error(`Actual schema type check failed:\n${error.stdout?.toString() ?? error.message}\n${error.stderr?.toString() ?? ''}`);
} finally {
  rmSync(temporary, { recursive: true, force: true });
}

const index = live('content.json');
const many = (v) => Array.isArray(v) ? v : [v];
const maps = new Map(index.files.maps.map((f) => { const x = live(f); return [x.id, x]; }));
const fields = new Map(index.files.fields.map((f) => { const x = live(f); return [x.id, x]; }));
const ranks = new Map(live(index.files.ranks).ranks.map((r) => [r.id, r]));
const existingQuests = new Map(many(index.files.quests).flatMap((f) => live(f).quests).map((q) => [q.id, q]));
const itemDocs = many(index.files.items).map(live);
const items = new Map(itemDocs.flatMap((d) => d.items ?? []).map((x) => [x.id, x]));
const materials = new Map(itemDocs.flatMap((d) => d.materials ?? []).map((x) => [x.id, x]));
const monsters = new Set(index.files.monsters.map((f) => live(f).id));
const reservedMaterials = new Set(plan.reservedMaterials.map((x) => x.id));
const pending = { monsters: [], materials: [], maps: [], routes: [], promotion: [] };
const expected = ['gazaldo', 'olmek', 'belsalm', 'zalmed', 'zalbanok'];
assert.equal(quests.schemaVersion, 1);
assert.equal(board.schemaVersion, 1);
assert.deepEqual(quests.quests.map((q) => q.id), expected.map((s) => `quest.${s}.r2`));
assert.deepEqual(quests.quests.map((q) => q.targetMonsterId), plan.scope.adoptedMonsterIds);
assert.equal(board.quests.length, 5);
assert.equal(new Set(board.quests.map((b) => b.questId)).size, 5);
assert.equal(board.starGates, undefined, 'A board addition must not replace the existing gate list.');
assert.equal(plan.scope.unlocksStars6, false);
assert.equal(plan.readyToRegister, false);
assert.equal(plan.promotionDependency.adoptedMonsterName, '菌冠獣 ムルガント');
assert.equal(plan.promotionDependency.questId, null, 'Resolve the actual accepted promotion ID during integration, then re-audit this staging plan.');
pending.promotion.push('PR66: ムルガント昇格questIdの実登録と★5関所への接続');

// Signed clearance from a point to a polygon: conservative circle check only, not a rig/animation test.
function polygonClearance(x, z, vertices) {
  let inside = false;
  let distance = Infinity;
  for (let i = 0, j = vertices.length - 1; i < vertices.length; j = i++) {
    const [ax, az] = vertices[j], [bx, bz] = vertices[i];
    if (((az > z) !== (bz > z)) && x < (bx - ax) * (z - az) / (bz - az) + ax) inside = !inside;
    const dx = bx - ax, dz = bz - az;
    const t = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz || 1)));
    distance = Math.min(distance, Math.hypot(x - ax - t * dx, z - az - t * dz));
  }
  return inside ? distance : -distance;
}
const radius = { gazaldo: 4, olmek: 5.5, belsalm: 5.25, zalmed: 7, zalbanok: 19 };
const placements = [];
for (const q of quests.quests) {
  const slug = q.targetMonsterId.split('.')[1];
  assert(!existingQuests.has(q.id), `${q.id}: already registered; staging must be reconciled instead of appended twice`);
  assert.equal(q.rankId, 'rank.2');
  assert(ranks.has(q.rankId));
  assert.equal(q.monsterAttackScale, 1);
  assert.equal(q.maxFaints, 3);
  assert(Number.isInteger(q.timeLimitTicks) && q.timeLimitTicks > 0);
  assert(Number.isInteger(q.returnTicks) && q.returnTicks >= 0);
  assert([q.monsterSpawn.x, q.monsterSpawn.z, q.monsterSpawn.yaw].every(Number.isFinite));
  if (!monsters.has(q.targetMonsterId)) pending.monsters.push(q.targetMonsterId);
  const b = board.quests.find((x) => x.questId === q.id);
  assert(b, `${q.id}: missing board entry`);
  assert.equal(b.stars, 5);
  assert.equal(b.lane, 'free');
  assert(b.client.length > 0 && b.client.length <= 30);
  assert(b.text.length >= 100 && b.text.length <= 180, `${q.id}: request text outside editorial target`);
  assert(b.clearMinutes.every(Number.isInteger) && b.clearMinutes[0] > 0 && b.clearMinutes[0] <= b.clearMinutes[1]);
  assert(b.clearMinutes[1] <= (q.fieldTimeLimitTicks ?? q.timeLimitTicks) / 3600);
  for (const need of q.requires) {
    const prior = existingQuests.get(need);
    assert(prior, `${q.id}: unknown existing prerequisite ${need}`);
    assert(ranks.get(prior.rankId).order <= ranks.get(q.rankId).order, `${q.id}: prerequisite rank too high`);
  }
  for (const s of q.supplies) {
    assert(items.has(s.itemId), `${q.id}: unknown supply ${s.itemId}`);
    assert(Number.isInteger(s.count) && s.count > 0 && s.count <= items.get(s.itemId).carryMax);
  }
  assert(Number.isInteger(q.rewards.money) && q.rewards.money >= 0);
  for (const s of q.rewards.items) {
    assert(Number.isInteger(s.count) && s.count > 0);
    assert(materials.has(s.itemId) || reservedMaterials.has(s.itemId), `${q.id}: untracked reward dependency ${s.itemId}`);
    if (!materials.has(s.itemId)) pending.materials.push(s.itemId);
  }
  const map = maps.get(q.mapId) ?? (q.mapId === arena.id ? arena : undefined);
  assert(map, `${q.id}: unknown map without explicit proposal`);
  if (!maps.has(q.mapId)) pending.maps.push(q.mapId);
  let spatial = map;
  if (q.fieldId) {
    const f = fields.get(q.fieldId);
    assert(f, `${q.id}: invented fieldId`);
    assert.equal(f.legacyMapId, q.mapId);
    assert(Number.isInteger(q.fieldTimeLimitTicks) && q.fieldTimeLimitTicks >= q.timeLimitTicks);
    const addition = routes.fields.find((r) => r.fieldId === q.fieldId);
    const route = addition?.routes[q.targetMonsterId];
    assert(route, `${q.id}: no proposed route`);
    const areas = new Map(f.areas.map((a) => [a.id, a]));
    assert.equal(route.start, f.legacyAreaId);
    assert.equal(areas.get(route.nest)?.kind, 'nest');
    assert(route.roam.length >= 2 && route.roam.includes(route.start));
    const seen = new Set([route.start]);
    const queue = [route.start];
    while (queue.length) for (const e of areas.get(queue.shift()).exits) if (e.large && !seen.has(e.to)) { seen.add(e.to); queue.push(e.to); }
    for (const id of [route.start, route.nest, ...route.roam]) assert(areas.get(id)?.large && seen.has(id), `${q.id}: unreachable route area ${id}`);
    if (!f.routes[q.targetMonsterId]) pending.routes.push(`${q.fieldId}/${q.targetMonsterId}`);
    spatial = areas.get(route.start);
  } else {
    assert.equal(q.fieldTimeLimitTicks, undefined, 'Arena-only quests cannot carry fieldTimeLimitTicks.');
    assert.equal(q.id, 'quest.zalbanok.r2');
    assert.equal(q.kind, 'slay');
    assert(!q.supplies.some((s) => ['item.bind_trap', 'item.calm_orb'].includes(s.itemId)));
  }
  const p = q.monsterSpawn;
  const r = radius[slug];
  const bounds = spatial.bounds;
  const wall = spatial.shape ? polygonClearance(p.x, p.z, spatial.shape) - r : Math.min(p.x - bounds.minX, bounds.maxX - p.x, p.z - bounds.minZ, bounds.maxZ - p.z) - r;
  const rock = Math.min(Infinity, ...(spatial.rocks ?? []).map((o) => Math.hypot(p.x - o.x, p.z - o.z) - r - o.r));
  assert(wall >= 0, `${q.id}: conservative spawn disc crosses current boundary`);
  assert(rock >= 0, `${q.id}: conservative spawn disc overlaps a current rock`);
  placements.push({ questId: q.id, approximateRadiusM: r, boundaryClearanceM: +wall.toFixed(3), rockClearanceM: Number.isFinite(rock) ? +rock.toFixed(3) : null });
}
console.log(JSON.stringify({
  status: 'staging-validation-passed',
  runtimeReady: false,
  checked: ['Actual QuestDef / QuestBoardDef / MapDef / FieldDef routes types', 'Exactly five adopted monsters at stars 5 and rank.2', 'Current prerequisite IDs, supply IDs, carry limits and map/field pairing', 'Existing large-route reachability and nest types', 'Request text length and clear-time limits', 'Conservative starting-point geometry only'],
  stagedQuestCount: quests.quests.length,
  existingContentVersion: index.contentVersion,
  plannedActivationConditions: plan.activationConditions.length,
  unresolvedReferences: pending,
  startingPointChecks: placements,
  notVerified: ['Monster models, rigs, actions or hit tracks', 'Full assembleContent with new monsters', 'Dynamic movement, camera, physical passage clearance or giant arena', 'Battle balance, capture, rewards, save progression or promotion gate'],
}, null, 2));
