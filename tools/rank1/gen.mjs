// 初級の星の進め方（v0.118.0。docs/spec.md の 52 章、D-227）で足した、初級のデータを作る。
//   node tools/rank1/gen.mjs   （= npm run rank1:gen。出力は手で編集しない。値は、この道具の表）
//
// 1. 幼体 2 種（群れで暮らす。src/game/herd.ts）: ガルドロスの幼体（★1）・スパインゲイルの幼体（★2）。
//    体・骨・動き・技の形・判定・追従の表は親のものを写して、id だけを「幼体の種の id.」へ替える（大きさの倍率 scale が、この種の技にだけ掛かる）。
//    描画は親の体を scale で小さくしたもの（src/render/view.ts の rigOf。parentId）。技は親の技のうち、軽いものだけ。捕獲はできない。
// 2. ★4 のリムゲイル・アラグネル・ナルヴァーグの初級の素材（items_rank1.json・loot_rank1.json。種の lootByRank の rank.1 が指す）。
// 3. 初級の依頼（public/data/quests_rank1.json）: 幼体の群れの討伐 2 つと、★4 のリムゲイル・アラグネル・ナルヴァーグの初級。
//    星・緊急・受けられる条件は、依頼の掲示の progression（quest_board.json）が決める（ここの requires は使われない）。
// 親のデータ（技・部位・追従の表）を変えたら、作り直す。
import { readFileSync, writeFileSync } from 'node:fs';

const root = new URL('../../public/data/', import.meta.url);
const read = (p) => JSON.parse(readFileSync(new URL(p, root), 'utf8'));
const write = (p, x) => writeFileSync(new URL(p, root), JSON.stringify(x, null, 2) + '\n');

// ---- 幼体の表
const JUVENILES = [
  {
    key: 'galdros_juv', parent: 'galdros', actionFiles: ['actions/galdros.json', 'actions/galdros_ext.json'],
    name: '岩殻獣の幼体 コルドピル',
    // 親（倍率 1.4655・全長 8.5m）の約 4 割
    scale: 0.6, hp: 260, moveSpeed: 2.4,
    keep: ['slam_l', 'slam_r', 'bite', 'head_swing', 'tail_sweep', 'charge_short', 'retreat', 'threat'],
    herd: { size: [3, 4], spacing: 4.2, alertRange: 20, fleeRange: 10, fleeSpeedScale: 1.6, fleeTicks: 360, fightChance: 0.35, fightTicks: [180, 420], scatter: false },
    carve: [['mat.galdros.shell_shard', 60], ['mat.galdros.hard_bone', 40]],
  },
  {
    key: 'spinegale_juv', parent: 'spinegale', actionFiles: ['actions/spinegale.json'],
    name: '疾棘竜の幼体 スパインリット',
    // 親（全長 6.3m）の半分
    scale: 0.5, hp: 200, moveSpeed: 2.8,
    keep: ['bite', 'dash', 'pounce', 'tail_sweep_l', 'tail_sweep_r', 'turn_bite', 'backstep'],
    herd: { size: [3, 5], spacing: 3.2, alertRange: 24, fleeRange: 13, fleeSpeedScale: 1.5, fleeTicks: 300, fightChance: 0.3, fightTicks: [150, 360], scatter: false },
    carve: [['mat.spinegale.scale.r1', 60], ['mat.spinegale.claw.r1', 40]],
  },
];

const loots = [];
for (const J of JUVENILES) {
  const FROM = `monster.${J.parent}`, TO = `monster.${J.key}`;
  const swap = (x) => JSON.parse(JSON.stringify(x).replaceAll(`"${FROM}.`, `"${TO}.`));
  // 技（親の技を全部写す。AI が選ぶのは keep だけ）
  const actions = J.actionFiles.flatMap((f) => read(f).actions);
  write(`actions/${J.key}.json`, { schemaVersion: 1, actions: swap(actions) });
  // 追従の表
  const fol = swap(read(`follow/${J.parent}.json`));
  fol.monsterId = TO;
  fol.actions = Object.fromEntries(Object.entries(fol.actions).map(([k, v]) => [k.replace(`${FROM}.`, `${TO}.`), v]));
  write(`follow/${J.key}.json`, fol);
  // 種
  const base = swap(read(`monsters/${J.parent}.json`));
  const m = {
    schemaVersion: 1, id: TO, name: J.name, rigFamily: base.rigFamily, assetId: base.assetId,
    hp: J.hp, bodyRadius: base.bodyRadius, turnDegPerSec: base.turnDegPerSec, scale: J.scale, moveSpeed: J.moveSpeed,
    captureAllowed: false, weak: base.weak, resist: base.resist, lootId: `loot.${J.key}`,
    respawnTicks: null, breakStaggerTicks: 40, collision: base.collision, approach: base.approach, turnSteps: base.turnSteps,
    discover: null,
    // 部位は親と同じ（壊せる・尾は切れる。素材は剥ぎ取りだけ）。肉質は柔らかく、怯みやすい
    parts: base.parts.map((p) => {
      return {
        ...p,
        hitzone: Object.fromEntries(Object.entries(p.hitzone).map(([k, v]) => [k, Math.min(0.9, Math.round((v + 0.15) * 100) / 100)])),
        ...(p.flinch ? { flinch: { ...p.flinch, threshold: Math.round(p.flinch.threshold * 0.3) } } : {}),
      };
    }),
    ai: { ...base.ai, cooldownTicks: [70, 130], choices: base.ai.choices.filter((c) => J.keep.includes(c.actionId.split('.').pop())) },
    parentId: FROM,
    herd: J.herd,
  };
  write(`monsters/${J.key}.json`, m);
  const table = J.carve.map(([itemId, weight]) => ({ itemId, weight }));
  // 捕獲はできない（capture は、決まりの形だけ）
  loots.push({ id: `loot.${J.key}`, carve: { count: 1, table }, capture: { count: 1, table } });
}
// ---- ★4 のリムゲイル・アラグネル・ナルヴァーグの初級の素材（中級の素材とは別。装備は、まだ無い）
const R1 = [
  { key: 'rimegale', rarity: 3, mats: [['scale', '霜棘竜の白鱗', 40, 30], ['claw', '霜棘竜の冷爪', 25, 18], ['spine', '霜棘竜の霜棘', 18, 14], ['dewlap', '霜棘竜の青喉皮', 10, 18], ['tail_fan', '霜棘竜の小尾扇', 0, 10], ['tendon', '霜棘竜の冷え腱', 7, 10]],
    breaks: { head: ['spine', 'scale'], dewlap: ['dewlap', 'scale'], spine: ['spine', 'scale'], legs: ['claw', 'tendon'] }, severed: { tail: ['tail_fan', 'scale'] } },
  { key: 'aragnel', rarity: 3, mats: [['shell', '紡嵐蛛の薄甲殻', 34, 24], ['fang', '紡嵐蛛の小牙', 16, 16], ['leg', '紡嵐蛛の細脚', 20, 16], ['silk', '紡嵐蛛の糸', 16, 18], ['cap', '紡嵐蛛の風嚢片', 0, 12], ['gland', '紡嵐蛛の毒液', 14, 14]],
    breaks: { head: ['fang', 'shell'], cap: ['cap', 'silk'] } },
  { key: 'narvarg', rarity: 3, mats: [['fur', '氷鬚獣の薄毛皮', 34, 24], ['claw', '氷鬚獣の小爪', 18, 16], ['whisker', '氷鬚獣の若鬚', 14, 16], ['fluke', '氷鬚獣の小尾びれ', 0, 14], ['tail', '氷鬚獣の尾皮', 20, 16], ['gland', '氷鬚獣の冷気袋', 14, 14]],
    breaks: { head: ['whisker', 'fur'], fluke: ['fluke', 'tail'] } },
];
const mats = [];
for (const S of R1) {
  const id = (k) => `mat.${S.key}.${k}.r1`;
  for (const [k, name] of S.mats) mats.push({ id: id(k), name, rarity: S.rarity + (k === 'gland' || k === 'tail_fan' ? 1 : 0) });
  const pool = (col) => S.mats.filter((m) => m[col] > 0).map((m) => ({ itemId: id(m[0]), weight: m[col] }));
  const pair = ([a, b]) => ({ count: 1, table: [{ itemId: id(a), weight: 70 }, { itemId: id(b), weight: 30 }] });
  loots.push({
    id: `loot.${S.key}.r1`, carve: { count: 3, table: pool(2) }, capture: { count: 4, table: pool(3) },
    breaks: Object.fromEntries(Object.entries(S.breaks).map(([p, ab]) => [p, pair(ab)])),
    ...(S.severed ? { severed: Object.fromEntries(Object.entries(S.severed).map(([p, ab]) => [p, pair(ab)])) } : {}),
  });
}
write('items_rank1.json', { schemaVersion: 1, items: [], materials: mats });
// 買い取り（中級の素材の 6 割）: shop.json の、この道具の行だけを入れ替える（ほかの行と並びは変えない）
{
  const shop = read('shop.json');
  const price = new Map(shop.sell.map((x) => [x.itemId, x.price]));
  const ours = new Set(mats.map((m) => m.id));
  const rows = mats.map((m) => ({ itemId: m.id, price: Math.round((price.get(m.id.replace(/\.r1$/, '.r2')) ?? 100) * 0.6) }));
  shop.sell = [...shop.sell.filter((x) => !ours.has(x.itemId)), ...rows];
  write('shop.json', shop);
}
write('loot_rank1.json', { schemaVersion: 1, tables: loots });

// ---- 初級の依頼
const basin = read('fields/basin.json');
const basinMap = read(`maps/${basin.legacyMapId.replace(/^map\./, '').replace('.', '_')}.json`);
const wf = read('fields/whitefrost.json');
const wfMap = read('maps/whitefrost_survey.json');
const supplies = (heal, whet = 3) => [{ itemId: 'item.heal_tonic', count: heal }, { itemId: 'item.bind_trap', count: 1 }, { itemId: 'item.calm_orb', count: 3 }, { itemId: 'item.whetstone', count: whet }];
const aragnelR2 = read('quests_aragnel.json').quests.find((q) => q.id === 'quest.aragnel.r2');
const narvargR2 = read('quests_narvarg.json').quests.find((q) => q.id === 'quest.narvarg.r2');
const quests = [
  {
    id: 'quest.galdros_juv.r1', name: '掘り跡に集う小岩', kind: 'slay',
    summary: '風礫盆地の掘り跡に、岩殻獣の幼体が群れている。荷車の道を空けるため、三頭を討伐せよ。',
    mapId: basin.legacyMapId, fieldId: basin.id, targetMonsterId: 'monster.galdros_juv', targets: [{ monsterId: 'monster.galdros_juv', count: 3 }],
    rankId: 'rank.1', monsterSpawn: basinMap.monsterSpawn, timeLimitTicks: 54000, fieldTimeLimitTicks: 54000, maxFaints: 3, returnTicks: 3600,
    supplies: [{ itemId: 'item.heal_tonic', count: 5 }, { itemId: 'item.whetstone', count: 3 }],
    rewards: { money: 300, items: [{ itemId: 'mat.galdros.shell_shard', count: 1 }] }, monsterAttackScale: 0.45,
  },
  {
    id: 'quest.spinegale_juv.r1', name: '疾棘の若い群れ', kind: 'slay',
    summary: '盆地の草場に、疾棘竜の幼体の群れが入り込んだ。すばしこい群れを追い、四頭を討伐せよ。',
    mapId: basin.legacyMapId, fieldId: basin.id, targetMonsterId: 'monster.spinegale_juv', targets: [{ monsterId: 'monster.spinegale_juv', count: 4 }],
    rankId: 'rank.1', monsterSpawn: basinMap.monsterSpawn, timeLimitTicks: 54000, fieldTimeLimitTicks: 54000, maxFaints: 3, returnTicks: 3600,
    supplies: [{ itemId: 'item.heal_tonic', count: 5 }, { itemId: 'item.whetstone', count: 3 }],
    rewards: { money: 450, items: [{ itemId: 'mat.spinegale.scale.r1', count: 1 }] }, monsterAttackScale: 0.5,
  },
  {
    id: 'quest.rimegale.r1', name: '霜の疾棘、氷谷を駆ける', kind: 'hunt',
    summary: '白霧氷谷に、霜をまとった大柄な疾棘竜が現れた。原種より一回り大きく、氷を帯びた牙と爪に備えて狩猟せよ。',
    mapId: wf.legacyMapId, fieldId: wf.id, targetMonsterId: 'monster.rimegale', rankId: 'rank.1',
    monsterSpawn: wfMap.monsterSpawn, timeLimitTicks: 108000, fieldTimeLimitTicks: 108000, maxFaints: 3, returnTicks: 3600,
    supplies: supplies(6), rewards: { money: 1500, items: [{ itemId: 'mat.rimegale.scale.r1', count: 1 }] }, monsterAttackScale: 1.05,
  },
  {
    ...aragnelR2, id: 'quest.aragnel.r1', name: '灰繭に掛かる影', rankId: 'rank.1',
    summary: '灰繭窪地の繭木に、腹を立てた大きな蜘蛛が糸を張った。毒の牙と、腹の漏斗から吹く風と糸に備え、狩猟せよ。',
    timeLimitTicks: 126000, fieldTimeLimitTicks: 126000, supplies: supplies(8, 4),
    rewards: { money: 2000, items: [{ itemId: 'mat.aragnel.shell.r1', count: 1 }] }, monsterAttackScale: 1.0,
  },
  {
    ...narvargR2, id: 'quest.narvarg.r1', name: '鉛雲に響く氷の鬚', rankId: 'rank.1',
    summary: '鉛雲高地の霜の窪みに、白い鬚の大きな獣が居着いた。尾びれの叩きつけと腹滑りに備え、狩猟せよ。',
    timeLimitTicks: 126000, fieldTimeLimitTicks: 126000, supplies: supplies(8, 4),
    rewards: { money: 1900, items: [{ itemId: 'mat.narvarg.fur.r1', count: 1 }] }, monsterAttackScale: 1.0,
  },
];
for (const q of quests) delete q.requires;
write('quests_rank1.json', { schemaVersion: 1, quests });
console.log('rank1: 幼体', JUVENILES.length, '・依頼', quests.length);
