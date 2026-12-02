/**
 * 物の説明（v0.82.0。D-182。docs/spec.md の 34 章）: 道具・素材・装備が「何か」を、収録データから組み立てる。
 * 絵の種類（2G と同じ考え方 = 種類ごとの絵文字を、希少度の色で塗る）、希少度、どこで手に入るか、何に使うか。
 * 画面（倉庫・工房）が読むだけで、戦闘・保存・報酬の計算は読まない。DOM に触れない（Node の検査で同じものを確かめる）。
 * 説明の文は、ここで組み立てる（素材のデータに、説明の欄は無い）。
 */
import { MEAL_COST, MIXES, VILLAGE_TASKS } from '../game/hubLife';
import { HUB_RESOURCE_POINTS } from '../game/hubResources';
import { ANIMALS } from './hubEstate';
import { recipeResult, type ArmorSlot, type Content, type LootDef, type LootRoll, type RecipeDef } from './schemas';

/** 道具・素材の絵の種類 */
export const ITEM_PICTOS = ['scale', 'shell', 'bone', 'claw', 'hide', 'feather', 'sac', 'gem', 'ore', 'leaf', 'fruit', 'bug', 'fish', 'potion', 'trap', 'orb', 'vial', 'whetstone', 'unknown'] as const;
export type ItemPicto = (typeof ITEM_PICTOS)[number];

/** 種類の言葉（説明の 1 行目） */
export const ITEM_PICTO_LABELS: Record<ItemPicto, string> = {
  scale: '鱗', shell: '甲殻', bone: '骨', claw: '爪・棘', hide: '皮・膜・尾など', feather: '羽', sac: '嚢', gem: '晶・核', ore: '鉱石', leaf: '草・繊維', fruit: '実・卵', bug: '虫', fish: '魚',
  potion: '薬', trap: '罠', orb: '玉', vial: 'ビン', whetstone: '砥石', unknown: '品',
};

/** 素材の id の最後のことば → 絵の種類（上から順に見る。crest_bone は骨、veined_shell・crystal_shell は甲殻、tail_crystal は晶、tail_plume は羽） */
const ID_WORDS: readonly (readonly [RegExp, ItemPicto])[] = [
  [/bone|marrow|pipe/, 'bone'], // marrow・pipe = 響髄・管角（オルガノス。v0.124.0）
  [/scale/, 'scale'],
  [/shell|plate|^leg$/, 'shell'], // leg = 節脚（アラグネル。v0.112.0）
  [/claw|spine|sheath|tusk|whisker|stinger/, 'claw'], // stinger = 毒針（スコルヴァ。v0.118.0）。whisker = 氷鬚（ナルヴァーグ。v0.113.0）
  [/feather|plume/, 'feather'], // crest（冠）は、名前の字で決める: 冠羽（ヴェノルカ）は羽、頭甲（デルヴァス）は甲殻。v0.88.0
  [/sac|brine|gland/, 'sac'], // gland = 痺れ腺（グラボッグ。v0.109.0）
  [/core|crystal|vein|lump|crown/, 'gem'],
  [/dewlap|membrane|tendon|mane|tail|wool|fur|sail|tongue|web|fluke|fin|snout|quill|^fan$/, 'hide'], // quill・fan = 棘毛・尾扇（オルガノス・ラメルザード。v0.124.0） // snout = 噴き鼻（ナズロク。v0.118.0）。sail = 背鰭の膜（アルヴォーダ。v0.89.0）。tongue・web = 舌・水かき（グラボッグ。v0.109.0）。fluke = 尾びれ（ナルヴァーグ。v0.113.0）。fin = 背鰭（アルドイド。v0.114.0）
  [/fang/, 'claw'],
  [/pearl/, 'gem'],
  [/egg|fruit/, 'fruit'],
  [/leaf|fiber|silk/, 'leaf'], // silk = 風糸・嵐糸（アラグネル。v0.112.0）
];
/** 名前の字 → 絵の種類（id で決まらない時） */
const NAME_WORDS: readonly (readonly [RegExp, ItemPicto])[] = [
  [/骨/, 'bone'], [/鱗/, 'scale'], [/殻|甲/, 'shell'], [/爪|牙|棘|角/, 'claw'], [/羽/, 'feather'], [/嚢/, 'sac'], [/核|晶|玉/, 'gem'], [/皮|膜|腱|毛|鬣|尾/, 'hide'],
  [/鉱|石/, 'ore'], [/実|卵/, 'fruit'], [/葉|草|繊維/, 'leaf'], [/虫|蛾|蛍/, 'bug'], [/魚/, 'fish'],
];
const SOURCE_PICTO: Record<string, ItemPicto> = { mine: 'ore', bone: 'bone', insect: 'bug', fish: 'fish' };
/** id の 2 つ目のことば（mat.ore.〜・mat.bone.〜・mat.fish.〜）で決まるもの */
const GROUP_PICTO: Record<string, ItemPicto> = { ore: 'ore', bone: 'bone', fish: 'fish' };

/** 道具・素材の絵の種類（採った場所の種類 → id のことば → 名前の字の順に見る） */
export function itemPicto(c: Content, id: string): ItemPicto {
  const it = c.items.get(id);
  if (it) return it.kind === 'heal' ? 'potion' : it.kind === 'trap' ? 'trap' : it.kind === 'whet' ? 'whetstone' : it.kind === 'coating' ? 'vial' : 'orb';
  const m = c.materials.get(id) as { name: string; sourceKind?: string } | undefined;
  if (!m) return 'unknown';
  if (m.sourceKind === 'plant') return /実/.test(m.name) ? 'fruit' : 'leaf';
  if (m.sourceKind && SOURCE_PICTO[m.sourceKind]) return SOURCE_PICTO[m.sourceKind]!;
  const segs = id.split('.');
  if (GROUP_PICTO[segs[1] ?? '']) return GROUP_PICTO[segs[1]!]!;
  // 最後のことば（級の印 r1・番号を除く）。種の名前（spinegale の spine）を拾わないように、種の所は見ない
  const key = segs.filter((x) => !/^r?\d+$/.test(x)).pop() ?? '';
  for (const [re, p] of ID_WORDS) if (re.test(key)) return p;
  for (const [re, p] of NAME_WORDS) if (re.test(m.name)) return p;
  return 'unknown';
}

/** その素材を落とすモンスターの id（剥ぎ取り・部位破壊・捕獲の表から。無ければ undefined） */
const OWNERS = new WeakMap<Content, Map<string, string>>();
export function itemOwner(c: Content, id: string): string | undefined {
  let map = OWNERS.get(c);
  if (!map) {
    map = new Map();
    for (const mon of c.monsters.values()) {
      for (const lootId of [mon.lootId, ...Object.values(mon.lootByRank ?? {})]) {
        const loot = lootId ? c.loot.get(lootId) : undefined;
        if (!loot) continue;
        for (const roll of [loot.carve, loot.capture, ...Object.values(loot.severed ?? {}), ...Object.values(loot.breaks ?? {})]) {
          for (const e of roll.table) if (!map.has(e.itemId)) map.set(e.itemId, mon.id);
        }
      }
    }
    // 海戦の報酬（v0.114.0）: 持ち主は海のモンスター
    for (const h of c.naval?.hunts ?? []) for (const r of [...h.rewards.fixed, ...h.rewards.table, ...Object.values(h.breakRewards).flat()]) if (!map.has(r.itemId)) map.set(r.itemId, h.monsterId);
    OWNERS.set(c, map);
  }
  return map.get(id);
}

/** 希少度（1〜10。素材のデータの rarity。無ければ 1。道具は 1） */
export function itemRarity(c: Content, id: string): number {
  return Math.max(1, Math.min(10, c.materials.get(id)?.rarity ?? 1));
}

/** 装備の絵の種類: 武器は系統、防具は部位 */
export function gearPicto(c: Content, id: string): { kind: 'weapon'; family: string } | { kind: 'armor'; slot: ArmorSlot } | null {
  const w = c.weapons.get(id);
  if (w) return { kind: 'weapon', family: w.family };
  const a = c.armor.get(id);
  return a ? { kind: 'armor', slot: a.slot } : null;
}

const costOf = (r: RecipeDef): { itemId: string; count: number }[] => r.cost.items;

/**
 * 装備の希少度（1〜10。v0.84.0。D-184）: 装備のデータの rarity（無ければ、読み込みが public/data/gear_rarity.json の決まりで入れた値）。
 * 表示と絵文字の色に使う。能力・強化に使わない。収録の無い id は 1
 */
export function gearRarity(c: Content, id: string): number {
  return (c.weapons.get(id) ?? c.armor.get(id))?.rarity ?? 1;
}

export interface ItemInfo {
  id: string;
  name: string;
  /** 道具か素材か（収録データに無ければ unknown） */
  kind: 'item' | 'material' | 'unknown';
  picto: ItemPicto;
  rarity: number;
  /** 1 行目（「素材（鱗）」「道具（薬）」） */
  kindLabel: string;
  /** 何か（道具は効き目の説明、素材は、何の・どこの素材か） */
  summary: string;
  /** 手に入れ方（多い時は、先の MAX_LINES 行と「ほか」） */
  sources: string[];
  /** 使い道（装備・調合・里の納品・食事・里の仕事・牧場の餌。里の施設の強化の材料は、段で変わるので並べない） */
  uses: string[];
  /** 売値（売れなければ null）と、ポーチに持てる数 */
  sell: number | null;
  carry: number;
}

/** 説明に並べる行の上限（入手・使い道のそれぞれ） */
export const INFO_MAX_LINES = 4;

const ROLL_WORDS = { carve: '剥ぎ取り', capture: '捕獲の報酬' } as const;

/** その素材が、表のどの取り方に入っているか（部位の名前は、モンスターの部位から） */
function waysIn(loot: LootDef, id: string, partName: (part: string) => string): string[] {
  const has = (r: LootRoll | undefined): boolean => !!r && r.table.some((e) => e.itemId === id);
  const out: string[] = [];
  if (has(loot.carve)) out.push(ROLL_WORDS.carve);
  for (const [part, r] of Object.entries(loot.severed ?? {})) if (has(r)) out.push(`切った${partName(part)}の剥ぎ取り`);
  for (const [part, r] of Object.entries(loot.breaks ?? {})) if (has(r)) out.push(`${partName(part)}の破壊`);
  if (has(loot.capture)) out.push(ROLL_WORDS.capture);
  return out;
}

const NODE_WORDS: Record<string, string> = { mine: '採掘', plant: '採集', insect: '虫網', fish: '釣り', bone: '骨拾い' };

function clip(lines: string[]): string[] {
  const uniq = [...new Set(lines)];
  return uniq.length > INFO_MAX_LINES ? [...uniq.slice(0, INFO_MAX_LINES - 1), `ほか ${uniq.length - (INFO_MAX_LINES - 1)}`] : uniq;
}

/** 道具・素材の説明 */
export function itemInfo(c: Content, id: string): ItemInfo {
  const it = c.items.get(id), m = c.materials.get(id);
  const picto = itemPicto(c, id), rarity = itemRarity(c, id);
  const name = it?.name ?? m?.name ?? `${id}（未収録）`;
  const sources: string[] = [], uses: string[] = [];
  let owner = '';

  // 入手: モンスター（級ごとの表。lootByRank に無い級は lootId の表）
  const ranksByOrder = [...c.ranks.values()].sort((a, b) => a.order - b.order);
  for (const mon of c.monsters.values()) {
    const partName = (part: string): string => mon.parts.find((p) => p.id === part)?.name ?? part;
    const ranks: string[] = [], ways: string[] = [];
    for (const rank of ranksByOrder) {
      const loot = c.loot.get(mon.lootByRank?.[rank.id] ?? mon.lootId ?? '');
      const w = loot ? waysIn(loot, id, partName) : [];
      if (w.length === 0) continue;
      ranks.push(rank.name);
      for (const x of w) if (!ways.includes(x)) ways.push(x);
    }
    if (ways.length === 0) continue;
    owner ||= mon.name;
    sources.push(`${mon.name}（${ranks.join('・')}）: ${ways.join('・')}`);
  }
  // 入手: 狩場の採取点（採掘・採集・虫網・釣り・骨拾い）。同じ取り方・級の狩場は 1 行にまとめる
  const catalogs = new Set([...(c.fieldGathering ? [c.fieldGathering] : []), ...(c.regionalGathering?.values() ?? [])]);
  const spots = new Map<string, string[]>();
  let place = '';
  for (const g of catalogs) {
    const hits = g.tables.filter((t) => t.entries.some((e) => e.itemId === id));
    if (hits.length === 0) continue;
    const field = c.fields.get(g.fieldId)?.name ?? g.fieldId;
    const kinds = [...new Set(hits.map((t) => NODE_WORDS[t.nodeKind] ?? t.nodeKind))];
    const ranks = ranksByOrder.filter((r) => hits.some((t) => t.rankId === r.id)).map((r) => r.name);
    place ||= field;
    const key = `の${kinds.join('・')}${ranks.length ? `（${ranks.join('・')}）` : ''}`;
    spots.set(key, [...(spots.get(key) ?? []), field]);
  }
  for (const [key, fields] of spots) sources.push(`${fields[0]}${fields.length > 1 ? `など ${fields.length} の狩場` : ''}${key}`);
  // 入手: 海戦の報酬（v0.114.0。剥ぎ取りは無く、終わった時の報酬）
  for (const h of c.naval?.hunts ?? []) {
    const mon = c.naval!.monsters.find((x) => x.id === h.monsterId);
    const ways: string[] = [];
    if ([...h.rewards.fixed, ...h.rewards.table].some((r) => r.itemId === id)) ways.push('報酬');
    for (const [part, list] of Object.entries(h.breakRewards)) if (list.some((r) => r.itemId === id)) ways.push(`${mon?.parts.find((p) => p.id === part)?.name ?? part}の破壊`);
    if (ways.length === 0) continue;
    owner ||= mon ? `${mon.title}${mon.name}` : '';
    sources.push(`海戦「${h.name}」（${c.ranks.get(h.rankId)?.name ?? ''}・漁師ハマト）: ${ways.join('・')}`);
  }
  // 入手: 依頼の採取点（v0.27.0 の採集・採掘の依頼）、商店、調合、依頼の報酬、工房からの支給
  for (const q of c.quests.values()) {
    if (q.gather?.nodes.some((n) => n.itemId === id)) sources.push(`依頼「${q.name}」の採取点`);
    if (q.rewards?.items.some((i) => i.itemId === id)) sources.push(`依頼「${q.name}」の報酬`);
  }
  const price = c.shop.goods.find((g) => g.itemId === id)?.price;
  if (price !== undefined) sources.push(`里の商店（${price} 通貨）`);
  for (const mix of MIXES) if (mix.out.itemId === id) sources.push(`調合（${mix.cost.items.map((s) => `${c.materials.get(s.itemId)?.name ?? c.items.get(s.itemId)?.name ?? s.itemId} ${s.count}`).join('・')}）`);
  for (const pack of c.support?.packs ?? []) if (pack.items.some((i) => i.itemId === id)) sources.push(`工房からの支給「${pack.name}」`);
  // 入手: 里の採取（狩場の採取の表のうち、ふつうの質の物を使う。src/game/hubResources.ts）と、里の牧場
  const village = HUB_RESOURCE_POINTS.filter((pt) => c.fieldGathering?.tables.some((t) => t.nodeKind === pt.kind && t.quality === 'ordinary' && t.entries.some((e) => e.itemId === id))).map((pt) => pt.name);
  if (village.length > 0) sources.push(`里の採取（${village.join('・')}）`);
  for (const a of Object.values(ANIMALS)) if (a.product === id) sources.push(`里の牧場（${a.name}）`);

  // 使い道: 装備のレシピ、調合、里の納品
  const gearName = (r: RecipeDef): string => c.weapons.get(recipeResult(r))?.name ?? c.armor.get(recipeResult(r))?.name ?? recipeResult(r);
  const made = [...new Set([...c.recipes.values()].filter((r) => costOf(r).some((i) => i.itemId === id)).map(gearName))];
  if (made.length > 0) uses.push(`装備 ${made.length} 件（${made.slice(0, 2).join('・')}${made.length > 2 ? ' など' : ''}）`);
  for (const mix of MIXES) if (mix.cost.items.some((s) => s.itemId === id)) uses.push(`調合: ${mix.name}`);
  for (const d of c.deliveries.values()) if (d.items.some((i) => i.itemId === id)) uses.push(`里の納品「${d.name}」`);
  if (Object.values(MEAL_COST).some((m0) => m0.items.some((x) => x.itemId === id))) uses.push('里の食事の材料');
  for (const t of VILLAGE_TASKS) if (t.cost.items.some((x) => x.itemId === id)) uses.push(`里の仕事「${t.name}」`);
  for (const a of Object.values(ANIMALS)) if (a.feed === id) uses.push(`里の牧場の餌（${a.name}）`);

  const sell = c.shop.sell.find((g) => g.itemId === id)?.price ?? (price !== undefined ? Math.max(1, Math.floor(price / 10)) : null);
  const kind: ItemInfo['kind'] = it ? 'item' : m ? 'material' : 'unknown';
  const summary = it
    ? it.summary
    : m
      ? owner
        ? `${owner}の素材（${ITEM_PICTO_LABELS[picto]}）。`
        : place
          ? `${place}で採れる素材（${ITEM_PICTO_LABELS[picto]}）。`
          : `素材（${ITEM_PICTO_LABELS[picto]}）。`
      : 'この版では使えない品です。データは保持します。';
  return {
    id, name, kind, picto, rarity,
    kindLabel: kind === 'unknown' ? '未収録' : `${kind === 'item' ? '道具' : '素材'}（${ITEM_PICTO_LABELS[picto]}）`,
    summary, sources: clip(sources), uses: clip(uses), sell,
    carry: it?.carryMax ?? (m ? 99 : 0),
  };
}
