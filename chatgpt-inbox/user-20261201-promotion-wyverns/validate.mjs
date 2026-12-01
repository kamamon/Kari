// 受け渡し契約だけを検証する。公開データ・保存データへは書き込まない。
// Node.js 22以上、npm ci 後にリポジトリのルートから実行する。
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { createServer } from 'vite';

const root = new URL('../../', import.meta.url);
const read = (path) => JSON.parse(readFileSync(new URL(path, root), 'utf8'));
const contract = JSON.parse(readFileSync(new URL('promotion_quests.json', import.meta.url), 'utf8'));
const index = read('public/data/content.json');
const data = (path) => read(`public/data/${path}`);
const files = index.files.quests;
const catalogs = [
  data(index.files.fieldGathering),
  ...data(index.files.regionalGathering).catalogs,
];
const quests = new Map([
  ...files.flatMap((file) => data(file).quests),
  ...catalogs.flatMap((catalog) => catalog.quests),
].map((quest) => [quest.id, quest]));
const boards = new Map([
  ...data(index.files.board).quests,
  ...catalogs.flatMap((catalog) => catalog.board),
].map((board) => [board.questId, board]));
const watched = [
  'src/save/profile.ts', 'src/data/bestiary.ts',
  'public/data/content.json', 'public/data/bestiary.json',
  `public/data/${index.files.board}`,
  `public/data/${index.files.fieldGathering}`,
  `public/data/${index.files.regionalGathering}`,
  ...files.map((file) => `public/data/${file}`),
];
const hashes = () => watched.map((file) => [file,
  createHash('sha256').update(readFileSync(new URL(file, root))).digest('hex')]);
const originalHashes = hashes();
const originalQuests = JSON.stringify([...quests]);
const urgentIds = contract.promotion.requires;
const [B, F] = urgentIds;
const urgentDrafts = contract.urgentQuests.map((entry) => entry.runtimeQuestDraft);
const keys = contract.dependencies[0].questIds;
let assertions = 0;
const check = (name, run) => { run(); assertions++; console.log(`PASS ${name}`); };

check('採用条件は四脚・双翼、別々の討伐2件、両方必須', () => {
  assert.equal(contract.notRuntimeData, true);
  assert.equal(contract.promotion.activation.runtimeEnabled, false);
  assert.deepEqual(urgentIds, ['quest.urgent.valkedo', 'quest.urgent.nelvika']);
  assert.equal(contract.acceptedDecisions.walkingLegsPerMonster, 4);
  assert.equal(contract.acceptedDecisions.wingsPerMonster, 2);
  assert.equal(contract.acceptedDecisions.wingsCountAsLegs, false);
  assert.equal(contract.acceptedDecisions.captureCounts, false);
  assert.equal(contract.acceptedDecisions.sameRunRequired, false);
  assert.equal(contract.promotion.condition, 'all');
  assert.equal(contract.promotion.minimumClearCountEach, 1);
  assert.equal(contract.promotion.activation.applyToLoadedQuestBoardStarsAtLeast, 4);
  assert.equal(contract.promotion.activation.mergeStrategy, 'append-unique-preserve-existing-requires');
  assert.equal(contract.promotion.legacySaveProposal.grantMissingUrgentClears, false);
  assert.equal(urgentDrafts.length, 2);
  for (const [i, entry] of contract.urgentQuests.entries()) {
    const q = entry.runtimeQuestDraft;
    assert.equal(q.id, urgentIds[i]);
    assert.equal(q.targetMonsterId, contract.acceptedDecisions.monsterIds[i]);
    assert.equal(q.kind, 'slay');
    assert.equal(entry.targetCount, 1);
    assert.deepEqual(q.requires, keys);
    assert.equal(q.requires.some((id) => urgentIds.includes(id)), false);
    assert.equal(q.rankId, 'rank.1');
    assert.equal(entry.boardDraft.stars, 3);
    assert.equal(entry.boardDraft.lane, 'promotion');
    assert.equal(entry.boardDraft.questId, q.id);
    assert.ok(entry.boardDraft.text.length <= 240);
    assert.equal(q.fieldTimeLimitTicks, 35 * 60 * 60);
    const field = data(`fields/${entry.locationProposal.fieldId.split('.')[1]}.json`);
    assert.equal(field.legacyMapId, entry.locationProposal.mapId);
  }
});

// Viteは実際のTypeScriptを変換するためだけに使う。HTTP待受やゲーム起動はしない。
const server = await createServer({
  root: fileURLToPath(root), configFile: false, appType: 'custom',
  server: { middlewareMode: true }, optimizeDeps: { noDiscovery: true, include: [] },
});
try {
  const { newSave, questUnlocked, settleRun } = await server.ssrLoadModule('/src/save/profile.ts');
  const fresh = () => newSave({ weapons: new Map(), armor: new Map() }, {
    now: '2026-12-01T00:00:00.000Z', appVersion: 'design-validation', contentVersion: 'design-validation',
  });
  let run = 0;
  const clear = (doc, id) => settleRun(doc, {
    runId: `promotion-check-${run++}`, questId: id, money: 0, items: [], cleared: true,
  });
  const futureQuest = (quest) => {
    const stars = boards.get(quest.id)?.stars;
    if (stars === undefined || stars < contract.promotion.activation.applyToLoadedQuestBoardStarsAtLeast) {
      return structuredClone(quest);
    }
    return { ...structuredClone(quest), requires: [...new Set([...(quest.requires ?? []), ...urgentIds])] };
  };
  const gate = { ...structuredClone(quests.get('quest.basin.r2.001')), requires: [...urgentIds] };

  check('緊急は先行2件の両方で同時に受注可能、相互依存なし', () => {
    let doc = fresh();
    for (const urgent of urgentDrafts) assert.equal(questUnlocked(doc, urgent), false);
    doc = clear(doc, keys[0]);
    for (const urgent of urgentDrafts) assert.equal(questUnlocked(doc, urgent), false);
    doc = clear(doc, keys[1]);
    for (const urgent of urgentDrafts) assert.equal(questUnlocked(doc, urgent), true);
  });
  check('未達成・Bのみ・Fのみでは★4不可、B→FとF→Bの両順で可', () => {
    assert.equal(questUnlocked(fresh(), gate), false);
    for (const order of [[B, F], [F, B]]) {
      let doc = clear(fresh(), order[0]);
      assert.equal(questUnlocked(doc, gate), false);
      doc = clear(doc, order[1]);
      assert.equal(questUnlocked(doc, gate), true);
      assert.equal(questUnlocked(JSON.parse(JSON.stringify(doc)), gate), true);
    }
  });
  check('同じ1件を3回達成しても他方の代わりにならない', () => {
    for (const id of urgentIds) {
      let doc = fresh();
      for (let i = 0; i < 3; i++) doc = clear(doc, id);
      assert.equal(doc.progress.questClears[id], 3);
      assert.equal(questUnlocked(doc, gate), false);
    }
  });
  check('失敗・途中帰還は達成済みの相方を消さず、失敗側を達成にしない', () => {
    for (const order of [[B, F], [F, B]]) {
      const doc = clear(fresh(), order[0]);
      const before = JSON.stringify(doc);
      for (const result of ['failed', 'retired']) {
        const next = settleRun(doc, { runId: `${result}-${run++}`, questId: order[1], money: 0, items: [], cleared: false });
        assert.equal(next, null); // 消費なしの失敗は保存変更なし、という現行契約。
        assert.equal(JSON.stringify(doc), before);
        assert.equal(doc.progress.questClears[order[0]], 1);
        assert.equal(doc.progress.questClears[order[1]], undefined);
        assert.equal(questUnlocked(doc, gate), false);
      }
      assert.equal(questUnlocked(clear(doc, order[1]), gate), true);
    }
  });
  check('同じrunIdの結果を二重保存しない', () => {
    const rewards = { runId: 'repeat-result', questId: B, money: 0, items: [], cleared: true };
    const doc = settleRun(fresh(), rewards);
    assert.equal(settleRun(doc, rewards), null);
    assert.equal(doc.progress.questClears[B], 1);
    assert.equal(questUnlocked(doc, gate), false);
  });
  check('既知★4の7件を含み、将来条件は全掲示の星で選ぶ', () => {
    for (const target of contract.promotion.minimumKnownStar4Targets) {
      assert.equal(boards.get(target.questId)?.stars, 4);
      assert.ok(quests.has(target.questId));
      assert.ok(read(target.sourceFile).quests.some((q) => q.id === target.questId));
    }
    assert.ok([...boards.values()].some((b) => b.stars > 4));
  });
  check('★4以上は旧前提を保存し、両緊急だけで旧前提を飛ばせない', () => {
    for (const quest of quests.values()) {
      if ((boards.get(quest.id)?.stars ?? 0) < 4) continue;
      const future = futureQuest(quest);
      assert.deepEqual(future.requires, [...new Set([...(quest.requires ?? []), B, F])]);
      let doc = fresh();
      for (const required of quest.requires ?? []) doc = clear(doc, required);
      assert.equal(questUnlocked(doc, future), false);
      doc = clear(doc, B);
      assert.equal(questUnlocked(doc, future), false);
      doc = clear(doc, F);
      assert.equal(questUnlocked(doc, future), true);
      for (const required of quest.requires ?? []) {
        const incomplete = structuredClone(doc);
        delete incomplete.progress.questClears[required];
        assert.equal(questUnlocked(incomplete, future), false);
      }
      assert.deepEqual(futureQuest(future), future); // 2度適用しても重複しない。
    }
  });
  check('旧★4達成済みでも両緊急なしで★5以上へ迂回できず、旧記録を保持', () => {
    const legacy = fresh();
    for (const quest of quests.values()) legacy.progress.questClears[quest.id] = 1;
    legacy.money = 4321;
    const before = JSON.stringify(legacy);
    for (const quest of quests.values()) {
      if ((boards.get(quest.id)?.stars ?? 0) >= 4) assert.equal(questUnlocked(legacy, futureQuest(quest)), false);
    }
    assert.equal(JSON.stringify(legacy), before);
    const completed = clear(clear(legacy, B), F);
    assert.equal(completed.money, 4321);
    for (const quest of quests.values()) {
      assert.equal(completed.progress.questClears[quest.id], 1);
      if ((boards.get(quest.id)?.stars ?? 0) >= 4) assert.equal(questUnlocked(completed, futureQuest(quest)), true);
    }
  });
  check('★3以下とrank.2の★3採取は変更しない', () => {
    let middleGathering = 0;
    for (const quest of quests.values()) {
      if ((boards.get(quest.id)?.stars ?? 0) >= 4) continue;
      assert.deepEqual(futureQuest(quest), quest);
      if (quest.rankId === 'rank.2' && boards.get(quest.id)?.stars === 3) middleGathering++;
    }
    assert.ok(middleGathering > 0);
  });
  check('公開データ・現在のクエストオブジェクトを変更していない', () => {
    assert.equal(JSON.stringify([...quests]), originalQuests);
    assert.deepEqual(hashes(), originalHashes);
  });
} finally {
  await server.close();
}
console.log(`\n${assertions}項目合格。実際のquestUnlocked/settleRunを使用。戦闘・Hi3Dモデル・公開は未実施。`);
