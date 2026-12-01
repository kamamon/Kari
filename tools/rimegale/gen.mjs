// 霜棘竜リムゲイル（スパインゲイルの雪山の亜種。v0.108.0。docs/spec.md の 44 章、D-217）のデータを、スパインゲイルのデータから作る。
//   node tools/rimegale/gen.mjs   （出力は手で編集しない。値は、この道具の表）
// 体・骨・53 の動き・技の形と時間・判定・追従の表は、スパインゲイルのものを写して、id だけを monster.rimegale.* へ替える
// （技の id を種ごとにすると、種の大きさの倍率 scale が、この種の技にだけ掛かる。src/data/monsterScale.ts）。
// 違うのは: 名前・大きさ 1.2 倍・氷の属性（攻撃の一部が氷・氷に強く火と雷に弱い）・体力（src/game/rank.ts）・素材と報酬・依頼・住みか（白霧氷谷）・色（描画）。
import { readFileSync, writeFileSync } from 'node:fs';

const root = new URL('../../public/data/', import.meta.url);
const read = (p) => JSON.parse(readFileSync(new URL(p, root), 'utf8'));
const write = (p, x) => writeFileSync(new URL(p, root), JSON.stringify(x, null, 2) + '\n');
const FROM = 'monster.spinegale', TO = 'monster.rimegale';
const swap = (x) => JSON.parse(JSON.stringify(x).replaceAll(`"${FROM}.`, `"${TO}.`));

const SCALE = 1.2;
const NAME = '霜棘竜 リムゲイル';

// ---- 技（id を替えるだけ）
const actions = swap(read('actions/spinegale.json'));
write('actions/rimegale.json', actions);

// ---- 追従の表（技の id と種を替える）
const fol = swap(read('follow/spinegale.json'));
fol.monsterId = TO;
fol.actions = Object.fromEntries(Object.entries(fol.actions).map(([k, v]) => [k.replace(`${FROM}.`, `${TO}.`), v]));
write('follow/rimegale.json', fol);

// ---- 素材（中級。スパインゲイルの中級の素材と同じ並び）
const MATS = [
  ['scale', '霜棘竜の霜鱗', 3, 32, 23],
  ['claw', '霜棘竜の氷爪', 3, 23, 14],
  ['spine', '霜棘竜の霜柱棘', 3, 18, 11],
  ['dewlap', '霜棘竜の蒼喉膜', 3, 10, 16],
  ['tail_fan', '霜棘竜の雪尾扇', 3, 0, 8],
  ['tendon', '霜棘竜の凍て腱', 3, 10, 17],
  ['crest_bone', '霜棘竜の氷冠骨', 4, 6, 8],
  ['frost_core', '霜棘竜の凍気核', 5, 1, 3],
];
const mat = (k) => `mat.rimegale.${k}.r2`;
write('items_rimegale.json', { schemaVersion: 1, items: [], materials: MATS.map(([k, name, rarity]) => ({ id: mat(k), name, rarity })) });
const table = (col) => MATS.filter((m) => m[col] > 0).map((m) => ({ itemId: mat(m[0]), weight: m[col] }));
write('loot_rimegale.json', {
  schemaVersion: 1,
  tables: [{
    id: 'loot.rimegale',
    carve: { count: 3, table: table(3) },
    capture: { count: 4, table: table(4) },
    severed: { tail: { count: 1, table: [{ itemId: mat('tail_fan'), weight: 80 }, { itemId: mat('scale'), weight: 20 }] } },
    breaks: {
      head: { count: 1, table: [{ itemId: mat('crest_bone'), weight: 50 }, { itemId: mat('spine'), weight: 40 }, { itemId: mat('scale'), weight: 10 }] },
      dewlap: { count: 1, table: [{ itemId: mat('dewlap'), weight: 100 }] },
      spine: { count: 1, table: [{ itemId: mat('spine'), weight: 100 }] },
      legs: { count: 1, table: [{ itemId: mat('claw'), weight: 60 }, { itemId: mat('tendon'), weight: 37 }, { itemId: mat('frost_core'), weight: 3 }] },
    },
  }],
});

// ---- 種（部位・当たり・AI は写す。倍率 1 の値のまま書き、読み込みが scale を掛ける）
const base = read('monsters/spinegale.json');
const m = swap(base);
m.id = TO;
m.name = NAME;
m.assetId = 'model.monster.rimegale';
m.scale = SCALE;
m.element = 'ice'; // 攻撃の一部（elements.json の monsterElementShare）が氷になる
m.weak = ['fire', 'thunder'];
m.resist = ['ice'];
m.lootId = 'loot.rimegale';
// 初級（★4。v0.118.0。D-227）の素材は、tools/rank1/gen.mjs の表（loot.rimegale.r1）
m.lootByRank = { 'rank.1': 'loot.rimegale.r1' };
const keys = Object.keys(m);
const out = {};
for (const k of keys) { if (k === 'scale' || k === 'element') continue; out[k] = m[k]; if (k === 'assetId') out.scale = SCALE; if (k === 'captureAllowed') out.element = m.element; }
write('monsters/rimegale.json', out);

// ---- 依頼（中級・白霧氷谷）
const wf = read('fields/whitefrost.json');
const map = read('maps/whitefrost_survey.json');
write('quests_rimegale.json', {
  schemaVersion: 1,
  quests: [{
    id: 'quest.rimegale.r2',
    name: '霜を纏う疾棘',
    kind: 'hunt',
    summary: '白霧氷谷に、霜をまとった大柄な疾棘竜が現れた。氷を帯びた牙と爪、雪原を駆ける突進に備え、狩猟せよ。',
    mapId: wf.legacyMapId,
    fieldId: wf.id,
    targetMonsterId: TO,
    rankId: 'rank.2',
    requires: ['quest.spinegale.r2'],
    monsterSpawn: map.monsterSpawn,
    timeLimitTicks: 108000,
    fieldTimeLimitTicks: 108000,
    maxFaints: 3,
    returnTicks: 3600,
    supplies: [{ itemId: 'item.heal_tonic', count: 5 }, { itemId: 'item.bind_trap', count: 1 }, { itemId: 'item.calm_orb', count: 3 }, { itemId: 'item.whetstone', count: 3 }],
    rewards: { money: 2200, items: [{ itemId: mat('scale'), count: 2 }] },
    monsterAttackScale: 1.2,
  }],
});
console.log('rimegale: 技', actions.actions.length, '・素材', MATS.length);
