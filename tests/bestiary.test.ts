// モンスターの登録簿（図鑑）と、ChatGPT の案の取り込み（v0.13.0、docs/spec.md 20 章）。
// v0.15.0: 依頼 9 の返事（86 種と、狩場の案 14）を取り込んだ。狩場の案（fields）も、登録簿に持つ。
// 案は機械で検査し、決まりに合わない種が 1 つでもあれば、登録簿は変えない。
// v0.75.0（利用者の指示。D-173・D-175）: 白紙にした種を外した。登録簿は、ゲームに居る 3 種だけ（モンスターは 1 匹ずつ足す）。
import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { beforeAll, describe, expect, it } from 'vitest';
import { bestiaryCounts, mergeBestiary, validateBestiary, type BestiaryDef, type BestiaryEnv, type FieldPlan, type SpeciesDef } from '../src/data/bestiary';
import type { Content } from '../src/data/schemas';
import { loadContent } from './helpers';

let content: Content;
let env: BestiaryEnv;
let sample: { species: Partial<SpeciesDef>[]; frames: unknown[]; fields: Partial<FieldPlan>[] };
beforeAll(async () => {
  content = await loadContent();
  env = { ranks: [...content.ranks.values()].sort((a, b) => a.order - b.order).map((r) => r.id), playable: new Set(content.monsters.keys()), fieldIds: new Set(content.fields.keys()) };
  const text = readFileSync(new URL('./fixtures/bestiary-sample.json', import.meta.url), 'utf8');
  sample = JSON.parse(text.slice(text.indexOf('{'), text.lastIndexOf('}') + 1)) as typeof sample;
});
const clone = <T>(v: T): T => JSON.parse(JSON.stringify(v)) as T;
const base = (): BestiaryDef => clone(content.bestiary);
/** 案の 1 種だけを書き換えて、取り込んだ時の理由を返す */
const reject = (edit: (s: Partial<SpeciesDef>, all: Partial<SpeciesDef>[]) => void, index = 0): string => {
  const inc = clone(sample);
  edit(inc.species[index]!, inc.species);
  const r = mergeBestiary(base(), inc, env, 'test');
  expect(r.bestiary).toEqual(content.bestiary); // 断った時は、何も変えない
  return r.errors.join('\n');
};

/** いま居る種（入った順）。id・名前・骨格・原画 */
const SPECIES: [string, string, string, string | null][] = [
  ['monster.galdros', '岩殻獣 ガルドロス', 'frame.quad_heavy', 'galdros/galdros_left_v1.png'], // v0.24.0: 採用した設定図（左の側面）を図鑑へ
  ['monster.spinegale', '疾棘竜 スパインゲイル', 'frame.biped_wing', 'spinegale_concept_v1.webp'],
  ['monster.frostald', '氷冠獣 フロストアルド', 'frame.quad_heavy', 'frostald_concept.webp'],
  ['monster.venolka', '毒羽竜 ヴェノルカ', 'frame.biped_wing', 'venolka_concept.webp'],
  ['monster.borgam', '雷腕獣 ボルガム', 'frame.quad_heavy', 'borgam_model_v2.png'], // v0.86.0: 絵は、モデルをゲームの画面で撮ったもの（原画は ChatGPT の手元）
  ['monster.delvas', '砂潜蛇 デルヴァス', 'frame.long', 'delvas_concept_d.png'], // v0.89.0: 採用した原画（D 案。依頼 12 = Pull Request #61）
  ['monster.alvoda', '瀑鰭獣 アルヴォーダ', 'frame.quad_heavy', 'alvoda_concept_d.png'], // v0.89.0: 同じく
  ['monster.gravants', '石鎧獣 グラバンツ', 'frame.quad_heavy', 'gravants_hi3d_model.png'], // v0.106.0: 絵は、Hi3D の体をゲームの画面で撮ったもの（原画は無い）
  ['monster.rimegale', '霜棘竜 リムゲイル', 'frame.biped_wing', 'rimegale_model_v1.png'], // v0.108.0: スパインゲイルの亜種。絵は、モデルをゲームの画面で撮ったもの
  ['monster.grabog', '沼呑蛙 グラボッグ', 'frame.quad_heavy', 'grabog_model_v1.png'], // v0.109.0: 利用者の Hi3D のモデルを Claude が撮った絵
  ['monster.veilarn', '霧翼竜 ヴェイラーン', 'frame.quad_heavy', 'veilarn_model_v1.png'], // v0.110.0: ★3 の緊急。Hi3D の体をゲームの画面で撮った絵
  ['monster.ignavorg', '焔殻竜 イグナヴォルグ', 'frame.quad_heavy', 'ignavorg_model_v1.png'], // v0.110.0: 同じく
  ['monster.aragnel', '紡嵐蛛 アラグネル', 'frame.crust_many', 'aragnel_model_v1.png'], // v0.112.0: ★4 から出る蜘蛛。Hi3D の体をゲームの画面で撮った絵（v0.118.0 から初級の ★4）
  ['monster.narvarg', '氷鬚獣 ナルヴァーグ', 'frame.quad_heavy', 'narvarg_model_v1.png'], // v0.118.0: ★4 から出る種。Hi3D の体をゲームの画面で撮った絵（v0.118.0 から初級の ★4）
  ['monster.galdros_juv', '岩殻獣の幼体 コルドピル', 'frame.quad_heavy', 'galdros/galdros_left_v1.png'], // v0.118.0: ★1 の群れ。絵は親のもの
  ['monster.spinegale_juv', '疾棘竜の幼体 スパインリット', 'frame.biped_wing', 'spinegale_concept_v1.webp'], // v0.118.0: ★2 の群れ。絵は親のもの
  // v0.119.0: 初級の ★4 に出る 4 種（D-228）。Hi3D の体をゲームの画面で撮った絵
  ['monster.durgand', '轟嚢熊 ドゥルガンド', 'frame.quad_heavy', 'durgand_model_v1.png'],
  ['monster.nazrok', '噴鼻獣 ナズロク', 'frame.quad_heavy', 'nazrok_model_v1.png'],
  ['monster.skorva', '毒尾蜥 スコルヴァ', 'frame.quad_heavy', 'skorva_model_v1.png'],
  ['monster.balkadon', '熾甲獣 バルカドン', 'frame.quad_heavy', 'balkadon_model_v1.png'],
  // v0.123.0: ★5 へ上がる緊急の菌甲獣（D-232）
  ['monster.murgant', '菌甲獣 ムルガント', 'frame.quad_heavy', 'murgant_model_v1.png'],
  ['monster.lamelzard', '雷套竜 ラメルザード', 'frame.quad_heavy', 'lamelzard_model_v1.png'], // v0.124.0: ★6 の種。Hi3D の体をゲームの画面で撮った絵
  ['monster.organos', '轟管獣 オルガノス', 'frame.quad_heavy', 'organos_model_v1.png'], // v0.124.0: 同じく
];
const JUVENILES = ['monster.galdros_juv', 'monster.spinegale_juv'];

describe('登録簿のデータ', () => {
  it('23 種（v0.124.0 の ★6 の雷套竜・轟管獣と、v0.123.0 の ★5 の緊急のムルガント・v0.119.0 の ★4 の 4 種・v0.118.0 の ★4 のナルヴァーグと、v0.118.0 の幼体 2 種を含む。ガルドロス・スパインゲイル・フロストアルド・ヴェノルカ・ボルガム・デルヴァス・アルヴォーダ・グラバンツ・グラボッグ・v0.110.0 の緊急のヴェイラーンとイグナヴォルグと、v0.108.0 の亜種リムゲイルと、v0.112.0 の ★4 のアラグネル）が入っていて、どれも遊べる。生態 8 項目・器官・部位・素材と、絵までそろっている。番号は入った順', () => {
    const b = content.bestiary;
    expect(validateBestiary(b, env)).toEqual([]);
    // 受け取る案と同じ厳しさで、全部の種を見ても、合わない所が無い
    expect(validateBestiary(b, env, () => true)).toEqual([]);
    expect(b.species.map((s) => [s.id, `${s.title} ${s.name}`, s.frame, s.art ?? null])).toEqual(SPECIES);
    expect(b.species.map((s) => s.no)).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23]);
    expect(b.species.every((s) => s.state === 'implemented' && s.class === (JUVENILES.includes(s.id) ? 'juvenile' : 'large'))).toBe(true);
    expect(b.species.filter((s) => s.id !== 'monster.rimegale').every((s) => s.rank === 'rank.1' && s.variant === 'base')).toBe(true);
    // ★4 から出る原種（v0.112.0。D-221。ナルヴァーグは v0.118.0）は、v0.118.0（D-227）から初級の ★4
    expect(b.species.find((s) => s.id === 'monster.aragnel')).toMatchObject({ variant: 'base', rank: 'rank.1' });
    expect(b.species.find((s) => s.id === 'monster.narvarg')).toMatchObject({ variant: 'base', rank: 'rank.1' });
    // 幼体（v0.118.0）: 親と同じ骨格で、7 割より小さい
    expect(b.species.filter((s) => s.class === 'juvenile').map((s) => s.baseId)).toEqual(['monster.galdros', 'monster.spinegale']);
    expect(b.species.find((s) => s.id === 'monster.rimegale')).toMatchObject({ variant: 'subspecies', baseId: 'monster.spinegale', rank: 'rank.2' });
    // 登録簿の種 = 遊べる種（訓練標的は、登録簿に入れない）
    expect(new Set(b.species.map((s) => s.id))).toEqual(new Set([...content.monsters.keys()].filter((id) => id !== 'monster.training_dummy')));
  });

  it('数の計画は持たない: plan は、いま入っている数（初級 20、中級 1 = 亜種リムゲイル、ほかは 0。幼体は数えない）。希少種・超大型は居ない', () => {
    expect(content.bestiary.plan).toEqual({ 'rank.1': 20, 'rank.2': 1, 'rank.3': 0, 'rank.4': 0 });
    const c = bestiaryCounts(content.bestiary, env.ranks);
    expect(c.map((x) => [x.have, x.plan])).toEqual([[20, 20], [1, 1], [0, 0], [0, 0]]);
    expect(c.map((x) => [x.subspecies, x.rare, x.huge, x.juveniles])).toEqual([[0, 0, 0, 2], [1, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]]);
  });

  it('ガルドロスは無属性で、弱点は火、雷に強い。フロストアルドは氷で、弱点は火と雷', () => {
    const g = content.bestiary.species.find((s) => s.id === 'monster.galdros')!;
    expect([g.elements, g.weak, g.resist]).toEqual([['none'], ['fire'], ['thunder']]);
    const f = content.bestiary.species.find((s) => s.id === 'monster.frostald')!;
    expect([f.elements, f.weak, f.resist]).toEqual([['ice'], ['fire', 'thunder'], ['ice']]);
    // 登録簿の属性・弱点・耐性は、遊べるデータと同じ
    for (const s of content.bestiary.species) {
      const m = content.monsters.get(s.id)!;
      expect([m.element ?? 'none', m.weak ?? [], m.resist ?? []], s.id).toEqual([s.elements[0], s.weak, s.resist]);
    }
  });

  it('一緒に出る相手（2 体の狩りの組）は、居る種どうしだけ。同じ狩場に居る', () => {
    const sp = content.bestiary.species;
    const byId = new Map(sp.map((s) => [s.id, s]));
    for (const s of sp) for (const p of s.pairs ?? []) {
      expect(byId.has(p), `${s.id} + ${p}`).toBe(true);
      expect(byId.get(p)!.habitat, `${s.id} + ${p}`).toBe(s.habitat);
    }
  });

  it('狩場の一覧は 21 で、どれも歩ける。どの種の狩場も、この一覧にある（種が居るのは、風礫盆地・根絡み湿原・霧灯樹海・白霧氷谷・硝砂海岸・銅苔段丘・沈根沢地・燠脈台地・重霧環谷・灰繭窪地）', () => {
    const b = content.bestiary;
    expect(b.fields.length).toBe(21);
    expect(b.fields.filter((f) => f.fieldId)).toHaveLength(21);
    for(const f of b.fields) expect(content.fields.get(f.fieldId!)?.name).toBe(f.name);
    const names = new Set(b.fields.map((f) => f.name));
    for (const s of b.species) expect(names.has(s.habitat), s.id).toBe(true);
    expect(b.fields.filter((f) => b.species.some((s) => s.habitat === f.name)).map((f) => f.name)).toEqual(['風礫盆地', '根絡み湿原', '硝砂海岸', '霧灯樹海', '燠脈台地', '雨裂断崖', '銅苔段丘', '枯響河床', '鉛雲高地', '沈根沢地', '玻璃裂原', '灰繭窪地', '冷銅洞庭', '響礫回廊', '重霧環谷', '伏熱石原', '錆星高原', '白霧氷谷']);
    expect(b.fields.every((f) => f.terrain.length > 5)).toBe(true);
  });

  it('依頼の標的は、どれも登録簿にある。骨格は 7 つで、体を作ってあるのは四足重獣だけ', () => {
    // 狩らない依頼（v0.27.0）には標的が無い
    for (const q of content.quests.values()) if (q.kind !== 'gather') expect(content.bestiary.species.some((s) => s.id === q.targetMonsterId), q.id).toBe(true);
    expect(content.bestiary.frames.map((f) => f.id)).toEqual(['frame.quad_heavy', 'frame.quad_light', 'frame.biped_wing', 'frame.crust_six', 'frame.crust_many', 'frame.long', 'frame.colossus']);
    expect(content.bestiary.frames.filter((f) => f.built).map((f) => f.name)).toEqual(['四足重獣']);
  });

  it('「実装済み」と書いた種が、遊べるデータに無ければ、検査で分かる', () => {
    const b = base();
    b.species.push({ ...clone(b.species[0]!), id: 'monster.nowhere', no: 4, title: '無居獣', name: 'ノーウェア', state: 'implemented' });
    expect(validateBestiary(b, env).join('\n')).toContain('public/data/monsters/ に無い');
  });
});

describe('案の取り込み', () => {
  it('決まりどおりの案（原種・亜種・幼体、新しい骨格）は入る。番号は空きへ付き、状態は「案」になる', () => {
    const r = mergeBestiary(base(), clone(sample), env, 'chatgpt:test');
    expect(r.errors).toEqual([]);
    expect(r.added).toEqual(['monster.test_base', 'monster.test_galdros_sub', 'monster.test_galdros_child']);
    expect(r.updated).toEqual([]);
    const added = r.bestiary.species.filter((s) => s.id.startsWith('monster.test_'));
    expect(added.map((s) => s.no)).toEqual([24, 25, 26]);
    expect(added.every((s) => s.state === 'planned' && s.source === 'chatgpt:test')).toBe(true);
    expect(r.bestiary.frames.find((f) => f.id === 'frame.test_hopper')).toMatchObject({ name: '跳脚獣', built: false });
    expect(validateBestiary(r.bestiary, env)).toEqual([]);
    // 数: 中級に 2 種（原種 1・亜種 1）。幼体は、種の数に入れない
    const c = bestiaryCounts(r.bestiary, env.ranks);
    expect(c[1]).toMatchObject({ have: 3, large: 3, subspecies: 2 }); // いまある亜種リムゲイル（v0.108.0）を含む
    expect(c[0]).toMatchObject({ have: 20, juveniles: 3 }); // いまある幼体 2 種（v0.118.0）を含む
    // 案に書いた新しい狩場も入る（v0.15.0。それまでは、検査を通るのに、黙って捨てていた）
    expect(r.addedFields).toEqual(['試しの原']);
    expect(r.bestiary.fields.find((f) => f.name === '試しの原')).toEqual({ name: '試しの原', terrain: '検査用', mood: '検査用', source: 'chatgpt:test' });
    // もとの登録簿は変えない
    expect(content.bestiary.species.length).toBe(23);
    expect(content.bestiary.fields.length).toBe(21);
  });

  it('いまある種の書き直し（生態を足す）は、番号・状態・原画の印を残して、上書きする', () => {
    const inc = { species: [{ ...clone(content.bestiary.species[1]!), organ: '熱を逃がす喉の皮膜', moves: ['突進', '尾払い', '喉袋の威嚇'], parts: ['頭', '喉袋'], gear: '棘鱗・喉膜 / 回避', state: 'planned' as const, art: 'x.png',
      ecology: { diet: 'a。', behavior: 'b。', territory: 'c。', rhythm: 'd。', nest: 'e。', relations: 'f。', juvenile: 'g。', signs: 'h。' } }] };
    const r = mergeBestiary(base(), inc, env, 'chatgpt:test');
    expect(r.errors).toEqual([]);
    expect(r.updated).toEqual(['monster.spinegale']);
    const s = r.bestiary.species.find((x) => x.id === 'monster.spinegale')!;
    expect(s.ecology!.diet).toBe('a。');
    // 案の側で「案」「原画」と書いてあっても、事実（実装済み）は変えない
    expect([s.no, s.state, s.art]).toEqual([2, 'implemented', 'spinegale_concept_v1.webp']);
  });

  it('生態・器官・部位・素材が欠けた案は、断る（どの種の、何が無いかを言う）', () => {
    expect(reject((s) => void delete s.ecology)).toContain('monster.test_base（試跳獣 テストホップ）: 生態の「食べ物」（ecology.diet）が無い');
    expect(reject((s) => void (s.ecology!.signs = ''))).toContain('生態の「痕跡」');
    expect(reject((s) => void (s.organ = ''))).toContain('organ');
    expect(reject((s) => void (s.moves = ['1', '2']))).toContain('moves は 3〜8 個');
    expect(reject((s) => void (s.parts = ['頭']))).toContain('parts は 2〜6 個');
    expect(reject((s) => void (s.materials = []))).toContain('materials は 2〜6 個');
  });

  it('段階の決まり: 亜種は中級から、希少種は上級から、超大型は中級から・25m 以上', () => {
    expect(reject((s) => void (s.rank = 'rank.1'), 1)).toContain('亜種は、中級から');
    expect(reject((s) => void (s.variant = 'rare'), 1)).toContain('希少種は、上級から');
    expect(reject((s) => { s.class = 'huge'; s.rank = 'rank.1'; s.size = 30; })).toContain('超大型は、中級から');
    expect(reject((s) => void (s.class = 'huge'))).toContain('全長 25m 以上');
    expect(reject((s) => void (s.size = 30))).toContain('超大型（class: huge）にする');
  });

  it('もとの種の決まり: 亜種・幼体には、もとの種が要り、同じ骨格。幼体は 7 割より小さく、群れの数がある', () => {
    expect(reject((s) => void delete s.baseId, 1)).toContain('baseId（もとの種）が無い');
    expect(reject((s) => void (s.baseId = 'monster.none'), 1)).toContain('baseId（もとの種）が無い');
    expect(reject((s) => void (s.frame = 'frame.long'), 1)).toContain('骨格が、もとの種と違う');
    expect(reject((s) => void (s.baseId = 'monster.test_galdros_sub'), 2)).toContain('原種の成体ではない');
    expect(reject((s) => void (s.size = 7), 2)).toContain('7 割より小さく');
    expect(reject((s) => void delete s.pack, 2)).toContain('pack');
    expect(reject((s) => void (s.pack = [3, 5]))).toContain('pack は、幼体だけ');
    expect(reject((s) => void (s.baseId = 'monster.galdros'))).toContain('原種の成体に baseId は付けない');
  });

  it('属性の決まり: 複合は上級・極級だけ。自分の属性は弱点にしない。弱点と耐性を重ねない。決まった言葉だけ', () => {
    expect(reject((s) => void (s.elements = ['wind', 'ice']))).toContain('複合属性');
    // 上級なら、複合属性でよい
    const upper = clone(sample);
    Object.assign(upper.species[0]!, { rank: 'rank.3', elements: ['wind', 'ice'], resist: [] });
    expect(mergeBestiary(base(), upper, env, 't').errors).toEqual([]);
    expect(reject((s) => void (s.weak = ['wind']))).toContain('自分の属性が弱点');
    expect(reject((s) => void (s.resist = ['fire']))).toContain('弱点と耐性の両方');
    expect(reject((s) => void (s.elements = ['dark' as never]))).toContain('elements は 1〜2 個');
    expect(reject((s) => void (s.statuses = ['burn' as never]))).toContain('statuses が不正');
  });

  it('名前・id・相手の決まり: 重なり、見本の例、居ない相手は断る', () => {
    expect(reject((s) => { s.title = '岩殻獣'; s.name = 'ガルドロス'; })).toContain('同じ名前の種がある');
    expect(reject((s) => void (s.id = 'Monster.Bad'))).toContain('monster.<英小文字・数字・_>');
    expect(reject((s, all) => void (all[1]!.id = s.id!))).toContain('同じ id が 2 つ');
    expect(reject((s) => void (s.id = 'monster.example_base'))).toContain('見本の例');
    expect(reject((s) => void (s.pairs = ['monster.nobody']))).toContain('pairs の相手');
    expect(reject((s) => void (s.frame = 'frame.none'))).toContain('frame "frame.none" が無い');
    expect(mergeBestiary(base(), {}, env, 't').errors).toEqual(['species（種の一覧）が無い']);
  });

  it('1 種でも決まりに合わなければ、ほかの正しい種も入れない（まとめて直してもらう）', () => {
    const inc = clone(sample);
    inc.species[2]!.pack = [1, 99];
    const r = mergeBestiary(base(), inc, env, 't');
    expect(r.errors.length).toBe(1);
    expect(r.added).toEqual([]);
    expect(r.bestiary.species.length).toBe(23);
  });

  it('狩場の決まり: 種の狩場は、狩場の一覧に無ければ断る。地形の無い狩場・見本の例・同じ名前 2 つも断る（どれも、何も入れない）', () => {
    // 新しい狩場の名前を使ったのに、fields に書いていない
    const noField = clone(sample);
    noField.fields = [];
    const r1 = mergeBestiary(base(), noField, env, 't');
    expect(r1.errors.join('\n')).toContain('habitat「試しの原」が、狩場の一覧（fields）に無い');
    expect(r1.bestiary).toEqual(content.bestiary);
    const bad = (edit: (f: Partial<FieldPlan>[]) => void): string => {
      const inc = clone(sample);
      edit(inc.fields);
      const r = mergeBestiary(base(), inc, env, 't');
      expect(r.bestiary).toEqual(content.bestiary);
      expect(r.added).toEqual([]);
      return r.errors.join('\n');
    };
    expect(bad((f) => void delete f[0]!.terrain)).toContain('狩場「試しの原」: terrain（地形）が無い');
    expect(bad((f) => void f.push({ terrain: '名前が無い' }))).toContain('name の無いものがある');
    expect(bad((f) => void f.push({ name: '（新しい狩場の名前を使った時だけ）', terrain: 'x' }))).toContain('見本の例');
    expect(bad((f) => void f.push({ ...f[0]! }))).toContain('同じ名前が 2 つある');
    expect(mergeBestiary(base(), { ...clone(sample), fields: 'x' }, env, 't').errors).toEqual(['fields は、狩場の一覧（配列）にする']);
  });

  it('いまある狩場を書き直す案は、地形と雰囲気だけを替える（歩ける狩場とのつながりは残す）。同じ内容なら、何も変えない', () => {
    const inc = clone(sample);
    inc.fields.push({ name: '風礫盆地', terrain: '草と岩の盆地。書き直し', mood: '風の音', fieldId: 'field.other' } as Partial<FieldPlan>);
    // fieldId は、歩ける狩場に無いものを書いても、案としては断る
    expect(mergeBestiary(base(), inc, env, 't').errors.join('\n')).toContain('fieldId "field.other" の歩ける狩場が無い');
    delete inc.fields[1]!.fieldId;
    const r = mergeBestiary(base(), inc, env, 'chatgpt:test');
    expect(r.errors).toEqual([]);
    expect(r.updatedFields).toEqual(['風礫盆地']);
    expect(r.bestiary.fields.find((f) => f.name === '風礫盆地')).toEqual({ name: '風礫盆地', terrain: '草と岩の盆地。書き直し', mood: '風の音', fieldId: 'field.basin', source: 'chatgpt:test' });
    // 同じ内容を、もう一度
    const again = mergeBestiary(r.bestiary, { species: clone(sample).species.slice(2), fields: [inc.fields[1]!] }, env, 'chatgpt:again');
    expect(again.errors).toEqual([]);
    expect(again.updatedFields).toEqual([]);
    expect(again.bestiary.fields.find((f) => f.name === '風礫盆地')!.source).toBe('chatgpt:test');
  });

  it('登録簿の検査: 狩場の一覧が無い・同じ名前がある・歩ける狩場に無い fieldId は、分かる', () => {
    const b = base();
    b.fields.push({ name: '風礫盆地', terrain: 'x' });
    expect(validateBestiary(b, env).join('\n')).toContain('狩場「風礫盆地」: 同じ名前の狩場がある');
    const c = base();
    c.fields[1]!.fieldId = 'field.nowhere';
    expect(validateBestiary(c, env).join('\n')).toContain('fieldId "field.nowhere" の歩ける狩場が無い');
    const d = base() as Partial<BestiaryDef>;
    delete d.fields;
    expect(validateBestiary(d as BestiaryDef, env).join('\n')).toContain('fields（狩場の一覧）が無い');
  });
});

describe('取り込みの道具（npm run bestiary:import）', () => {
  const run = (...args: string[]): { out: string; code: number } => {
    try {
      return { out: execFileSync('node', ['--experimental-strip-types', '--no-warnings', 'tools/bestiary-import.mjs', ...args], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] }), code: 0 };
    } catch (e) {
      const err = e as { stdout?: string; stderr?: string; status?: number };
      return { out: `${err.stdout ?? ''}${err.stderr ?? ''}`, code: err.status ?? 1 };
    }
  };

  it('--check: いまの登録簿を検査して、段階ごとの数を出す（数の計画は無いので、「あと何種」は出ない）', () => {
    const r = run('--check');
    expect(r.code).toBe(0);
    expect(r.out).toContain('登録簿は決まりどおりです（23 種、狩場の案 21）');
    expect(r.out).toContain('初級: 20 種　大型 20・超大型 0・亜種 0・希少種 0');
    expect(r.out).not.toContain('多い');
    expect(r.out).not.toContain('あと');
  });

  it('--dry: 前後に文章が付いた案でも読めて、足す種を出す。登録簿のファイルは変えない', () => {
    const before = readFileSync('public/data/bestiary.json', 'utf8');
    const r = run('tests/fixtures/bestiary-sample.json', '--dry', '--source', 'chatgpt:検査');
    expect(r.code).toBe(0);
    expect(r.out).toContain('足す種 3、書き換える種 0');
    expect(r.out).toContain('+  024 試跳獣 テストホップ（中級・大型）');
    expect(r.out).toContain('+  026 岩殻仔 ガルドロスの幼体（初級・幼体）');
    expect(r.out).toContain('足す狩場 1、書き換える狩場 0');
    expect(r.out).toContain('+  狩場 試しの原');
    expect(r.out).toContain('（--dry: 書き込んでいません）');
    expect(readFileSync('public/data/bestiary.json', 'utf8')).toBe(before);
  });

  it('--out: 別のファイルへ書いて読み直しても、足した種と狩場が残っている。登録簿のファイルは変えない', () => {
    const before = readFileSync('public/data/bestiary.json', 'utf8');
    const out = join(mkdtempSync(join(tmpdir(), 'vh-bestiary-')), 'out.json');
    const r = run('tests/fixtures/bestiary-sample.json', '--out', out);
    expect(r.code).toBe(0);
    expect(r.out).toContain('（登録簿 public/data/bestiary.json は変えていません）');
    const written = JSON.parse(readFileSync(out, 'utf8')) as BestiaryDef;
    expect(written.species.length).toBe(26);
    expect(written.fields.length).toBe(22);
    expect(written.fields.at(-1)).toMatchObject({ name: '試しの原', terrain: '検査用' });
    expect(validateBestiary(written, env)).toEqual([]);
    expect(readFileSync('public/data/bestiary.json', 'utf8')).toBe(before);
  });

  it('書き方の見本（docs/bestiary-template.json）は JSON として読めて、そのまま返されたら断る', () => {
    const t = JSON.parse(readFileSync('docs/bestiary-template.json', 'utf8')) as { species: { id: string }[] };
    expect(t.species.every((s) => s.id.startsWith('monster.example_'))).toBe(true);
    const r = run('docs/bestiary-template.json', '--dry');
    expect(r.code).toBe(1);
    expect(r.out).toContain('見本の例が入っている');
  });
});
