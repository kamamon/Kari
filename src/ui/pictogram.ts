/**
 * 絵文字（v0.82.0。D-182。docs/spec.md の 34 章）: 装備と物の「種類の絵」を、色で塗って描く。
 * 2G と同じ考え方（武器は系統・防具は部位・物は種類の絵で、色で段や持ち主を分ける）。絵そのものは Kari のもの（原作の絵を写していない）。
 * 24 × 24 の枠に、塗りの形・線・陰の線・光の線を重ねる（黒い縁 → 色 → 細部）。小さな枠（30px ほど）でも形で見分けられることを狙う。
 * 形の表と SVG の文字列は DOM に触れない（Node の検査で、どの種類にも絵があることを確かめる）。
 */
import type { ArmorSlot, Content } from '../data/schemas';
import { gearPicto, gearRarity, itemOwner, itemPicto, itemRarity, type ItemPicto } from '../data/itemInfo';

/** f: 塗り / l: 色の線 / d: 陰の線 / h: 光の線 / D: 陰の塗り / H: 光の塗り */
type Kind = 'f' | 'l' | 'd' | 'h' | 'D' | 'H';
interface Shape {
  k: Kind;
  d: string;
  /** 線の太さ（l・d・h） */
  w?: number;
  /** その形だけの変形 */
  t?: string;
}
interface Picto {
  shapes: Shape[];
  /** 全体を回す角度（度。枠の真ん中で）。武器は、立てて描いて斜めへ倒す */
  rot?: number;
  /** 全体の倍率（枠の真ん中で。斜めへ倒した長い武器が、枠からはみ出さないように縮める） */
  sc?: number;
}

const C = (cx: number, cy: number, r: number): string => `M${cx - r} ${cy}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0Z`;
const R = (x: number, y: number, w: number, h: number): string => `M${x} ${y}h${w}v${h}h${-w}Z`;
const f = (d: string, t?: string): Shape => ({ k: 'f', d, t });
const l = (d: string, w = 1.6, t?: string): Shape => ({ k: 'l', d, w, t });
const dk = (d: string, w = 0.9, t?: string): Shape => ({ k: 'd', d, w, t });
const hi = (d: string, w = 0.9, t?: string): Shape => ({ k: 'h', d, w, t });
const D = (d: string, t?: string): Shape => ({ k: 'D', d, t });

/** 短い剣（護刃・双剣で使う。原点が鍔の真ん中、刃は上） */
const shortSword = (t: string, len = 10): Shape[] => [
  f(`M-1.5 0V${-len + 2.4}L0 ${-len}L1.5 ${-len + 2.4}V0Z`, t),
  f(R(-3.3, 0, 6.6, 1.5), t),
  f(R(-0.95, 1.5, 1.9, 3.8), t),
  hi(`M0 ${-len + 1.6}V-0.6`, 0.6, t),
];

export const WEAPON_PICTOS: Record<string, Picto> = {
  // 断岳剣: 幅の広い刃・横に長い鍔・太い柄
  heavy_blade: { rot: 45, sc: 0.8, shapes: [f('M8.2 17V1.6L12 -3L15.8 1.6V17Z'), f(R(5.6, 17, 12.8, 2.3)), f(R(10.7, 19.3, 2.6, 6)), f(C(12, 26, 1.7)), dk('M12 0V16.2', 1), hi('M9.6 2.2V16.2', 0.7)] },
  // 太刀: 細く長い、反った刃・小さな鍔・長い柄
  long_blade: { rot: 45, sc: 0.84, shapes: [f('M10.9 17.6V2.4Q11 -2.4 13.9 -4.6Q14.2 3 13.5 17.6Z'), f(R(9.5, 17.6, 5.2, 1.5)), f(R(11, 19.1, 2.3, 7.4)), hi('M11.7 1.5V16.8', 0.6), dk('M11.2 21.2h1.9M11.2 23.4h1.9', 0.7)] },
  // 護刃: 丸い盾と短い剣
  guard_blade: { shapes: [f(C(9.3, 14.3, 6.6)), dk(C(9.3, 14.3, 4.1), 0.9), D(C(9.3, 14.3, 1.5)), ...shortSword('translate(15.6 11.4) rotate(42)', 10.5)] },
  // 双剣: 交差した 2 本の短い剣
  twin_blades: { shapes: [...shortSword('translate(8.6 16.4) rotate(42)', 14), ...shortSword('translate(15.4 16.4) rotate(-42)', 14)] },
  // 大槌: 大きな頭と柄
  war_maul: { rot: 45, sc: 0.78, shapes: [f(R(10.9, 6, 2.2, 20)), f('M5 -1.6h14a1.6 1.6 0 0 1 1.6 1.6v6.6a1.6 1.6 0 0 1 -1.6 1.6h-14a1.6 1.6 0 0 1 -1.6 -1.6v-6.6a1.6 1.6 0 0 1 1.6 -1.6Z'), dk('M7.4 -1.2V7.8M16.6 -1.2V7.8', 1), hi('M9 0.6h6', 0.8), f(R(10.3, 24, 3.4, 2.4))] },
  // 響笛: 上へ開いた鐘と管・指穴・横の細い管
  hunting_horn: { rot: 45, sc: 0.8, shapes: [f('M5.6 -2.4Q12 0.8 18.4 -2.4L15.2 6.4Q14 8.6 13.7 11.4h-3.4Q10 8.6 8.8 6.4Z'), f(R(10.4, 11.4, 3.2, 12.8)), f(R(9.6, 24.2, 4.8, 2)), l('M13.6 17.2Q17.6 16.6 17.6 12.6V9', 1.5), D(C(12, 14.6, 0.75)), D(C(12, 17.6, 0.75)), D(C(12, 20.6, 0.75)), D('M8 -0.6Q12 1.6 16 -0.6Q12 3 8 -0.6Z')] },
  // 長尖槍: 長い円錐と、手元の鍔
  long_lance: { rot: 45, sc: 0.84, shapes: [f('M12 -5L14.9 13.4H9.1Z'), f('M6.6 13.4h10.8L15.4 16.8H8.6Z'), f(R(10.9, 16.8, 2.2, 9.4)), dk('M12 -2V13', 0.8), hi('M10.6 6L10 12.8', 0.6)] },
  // 銃槍: 太い砲身・短い穂先・横の弾倉
  gunlance: { rot: 45, sc: 0.84, shapes: [f('M10.6 3.2L12 -4.6L13.4 3.2Z'), f(R(9.2, 3.2, 5.6, 12.6)), f(R(14.8, 8, 3.2, 5.6)), f('M7 15.8h10L15.4 18.8H8.6Z'), f(R(10.9, 18.8, 2.2, 7.4)), dk('M9.4 6.4h5.2M9.4 9.6h5.2M9.4 12.8h5.2', 0.9), D(C(12, 4.6, 0.8))] },
  // 環弓: 弓なり・弦・つがえた矢
  ring_bow: { rot: -45, sc: 0.82, shapes: [l('M6.4 1.4Q21 12 6.4 22.6', 2.4), l('M6.4 1.4V22.6', 0.7), l('M2.4 12H19', 1.1), f('M18.6 9.6L23.6 12L18.6 14.4Z'), dk('M11.2 7.4L12.6 6.2M11.2 16.6L12.6 17.8', 0.8)] },
  // 軽弩: 細い銃身・銃床・小さな弓
  light_bowgun: { rot: -38, sc: 0.86, shapes: [f('M0.6 12.2L6 10.6V15L1.8 17.2Z'), f(R(6, 10, 9.4, 4.6)), f(R(15.4, 10.9, 8.4, 2.6)), f('M8.6 14.6h2.8L10.4 19H7.6Z'), l('M17.4 6Q20.4 12.2 17.4 18.4', 1.3), dk('M9 10.2V14.4M12.6 10.2V14.4', 0.8), D(C(23.2, 12.2, 0.6))] },
  // 重弩: 太い銃身・照準器・大きな弓
  heavy_bowgun: { rot: -38, sc: 0.8, shapes: [f('M-0.4 11.4L5 9.4V16.2L1 18.4Z'), f(R(5, 8.8, 10.6, 7.2)), f(R(15.6, 9.6, 8.8, 5.2)), f(R(7.4, 5.4, 6.4, 2.4)), f('M8 16h3.2L10 20.4H6.8Z'), l('M18 3.4Q22.4 12.2 18 21', 1.9), dk('M8.6 9V15.8M12.4 9V15.8M22 9.8V14.6', 0.9), hi('M16 10.8h7', 0.7)] },
};

export const ARMOR_PICTOS: Record<ArmorSlot, Picto> = {
  // 頭: 兜（丸い鉢・目の隙間・頬当て）
  head: { shapes: [f('M4.6 13Q4.6 3 12 3Q19.4 3 19.4 13V20.4h-5V15.2H9.6v5.2h-5Z'), dk('M5.2 11.8h13.6', 1.1), hi('M12 3.6V10.6', 0.9), D(R(9.6, 13, 4.8, 2.2))] },
  // 胴: 胸当て（肩・胸・腹）
  chest: { shapes: [f('M3.6 5.4L9 3.4Q12 6.4 15 3.4L20.4 5.4L21.8 10.4L18 11.8L17.4 20.8H6.6L6 11.8L2.2 10.4Z'), dk('M12 6.6V20.4M7.4 14.4Q12 16.4 16.6 14.4M7 17.6Q12 19.4 17 17.6', 0.9), hi('M8.6 8.2Q10.2 9.6 10.8 8.8M15.4 8.2Q13.8 9.6 13.2 8.8', 0.8)] },
  // 腕: 籠手（広がった袖口・握った手・親指）
  arms: { shapes: [f('M6.6 2.6h10.8L16 12.6H8Z'), f('M8 12.6h8L17 17.2Q17 21.4 12 21.4Q7.4 21.4 7.4 17.2Z'), f('M7.6 13.2L4.2 15.4L5.6 18.8L8 17.4Z'), dk('M7.2 5.6h9.6M10.4 17V21M13.6 17V21', 0.9), hi('M9.6 7.4L10.2 11.6', 0.8)] },
  // 腰: 帯と、左右の垂れ
  waist: { shapes: [f(R(2.8, 5.6, 18.4, 4.4)), f('M3.6 10h7.2L9.8 20.4L4.6 18.6Z'), f('M13.2 10h7.2L19.4 18.6L14.2 20.4Z'), f('M10.8 10h2.4L12.8 16H11.2Z'), D(R(10, 6.4, 4, 2.8)), dk('M5 13.6L9.8 14.8M19 13.6L14.2 14.8', 0.8), hi('M4 6.8h4.6', 0.7)] },
  // 脚: 脛当てと靴
  legs: { shapes: [f('M7.6 2h7.8V13L20.8 16.4Q22.4 18 21.8 20.8H7.6Z'), f(R(6.6, 2, 9.8, 3.6)), dk('M7.8 18.6h13.8M7.8 9.4h7.4', 0.9), hi('M9.6 6.6V12.6', 0.8)] },
};

export const ITEM_PICTO_SHAPES: Record<ItemPicto, Picto> = {
  // 鱗: 下がとがった板に、縁に沿った線
  scale: { shapes: [f('M12 21.8Q4.4 16 4.6 8.6Q5 3.6 12 2.6Q19 3.6 19.4 8.6Q19.6 16 12 21.8Z'), dk('M7.6 9.2Q8.4 14.6 12 17.8Q15.6 14.6 16.4 9.2', 0.9), hi('M12 4.8V12.4', 0.9)] },
  // 甲殻: 丸く盛り上がった殻と、節の線
  shell: { shapes: [f('M3.2 16.4Q3.8 5.8 12 4.6Q20.2 5.8 20.8 16.4Q16.6 19.8 12 19.8Q7.4 19.8 3.2 16.4Z'), dk('M7.6 6.4Q6.2 12 7.2 18.6M12 4.8V19.6M16.4 6.4Q17.8 12 16.8 18.6', 0.9), hi('M9.2 8Q9 10.4 9.2 12.6', 0.8)] },
  // 骨: 両端にこぶのある骨
  bone: { shapes: [l('M7.4 16.6L16.6 7.4', 3.2), f(C(5.6, 15.6, 2.4)), f(C(8.4, 18.4, 2.4)), f(C(15.6, 5.6, 2.4)), f(C(18.4, 8.4, 2.4)), dk('M9.6 15.6L15.6 9.6', 0.7)] },
  // 爪・棘: 曲がった爪
  claw: { shapes: [f('M5.6 20.8Q4.4 9 18 2.6Q14.2 8.6 14.2 13Q14.2 18.2 10.4 21.2Z'), dk('M8 18.6Q7.6 11.4 13.6 6.4', 0.9), hi('M11.6 18Q12.4 15.6 12.4 13.4', 0.8)] },
  // 皮・膜: 四隅を引っぱって張った皮
  hide: { shapes: [f('M4.6 3.6L9 6h6L19.4 3.6L18.2 9L20.8 12L18.2 15L19.4 20.4L15 18H9L4.6 20.4L5.8 15L3.2 12L5.8 9Z'), dk('M9.4 9.4l1.3 1.8M13.4 9.4l1.3 1.8M11.2 13l1.3 1.8', 0.9)] },
  // 羽: 羽軸と、斜めの羽枝
  feather: { shapes: [f('M18.2 2.6Q7.6 4.6 6 14Q6 16.8 7.8 18Q17.6 15.8 18.2 2.6Z'), l('M17.4 3.8L4.4 20.8', 1.1), dk('M13.4 8.6L9.4 9.2M11.4 11.4L7.4 13M14 8.2L14.4 12.6M11.8 11L12.2 15.4', 0.8)] },
  // 嚢: 口をしばった袋
  sac: { shapes: [f('M12 2.8Q14.2 2.8 14.2 5.4Q14.2 7 15.8 8.4Q20.4 12 19.2 17Q17.6 21.2 12 21.2Q6.4 21.2 4.8 17Q3.6 12 8.2 8.4Q9.8 7 9.8 5.4Q9.8 2.8 12 2.8Z'), dk('M9.6 7.4h4.8', 1.1), hi('M7.6 14Q8 11.2 10.2 10', 0.9), dk('M13 16.4Q15.4 15.6 16 13.2', 0.8)] },
  // 晶・核: 面のある結晶
  gem: { shapes: [f('M7 3.6h10L21.4 9.4L12 21.8L2.6 9.4Z'), dk('M2.6 9.4h18.8M7 3.6L9.4 9.4L12 21.8M17 3.6L14.6 9.4L12 21.8', 0.8), hi('M9.4 9.4L12 3.6L14.6 9.4', 0.8)] },
  // 鉱石: 岩のかたまりと、きらめき
  ore: { shapes: [f('M3.4 15.4L6.6 8L13 5L19.4 8.6L20.8 16L16 20.8H7.4Z'), dk('M6.6 8L11 13.2L3.4 15.4M11 13.2L13 5M11 13.2L16 20.8M11 13.2L20.8 16', 0.8), hi('M14.6 8.6L16.6 10.8M15.6 8.2L15.6 11.2M8.4 16.4L9.8 17.8', 0.8)] },
  // 草・繊維: 葉と茎
  leaf: { shapes: [f('M20 3.4Q7.4 3.8 5.6 13.4Q5.4 17 8.4 18.6Q18.8 16.2 20 3.4Z'), l('M8.6 16.6L4.2 21.2', 1.3), dk('M18 5.6L8.2 16.4M14.6 9.4L10 9.8M12 12.2L7.6 13.4M14.8 9.2L15.2 13.4', 0.8)] },
  // 実・卵: 丸い実と、へたの葉
  fruit: { shapes: [f(C(11.6, 14.2, 7)), l('M11.8 7.6L12.8 3.4', 1.2), f('M12.8 4.6Q17.6 2.2 19 6Q15.2 7.8 12.8 4.6Z'), hi('M7.6 12.4Q8.4 9.8 10.6 9.2', 0.9), dk('M15.6 17.6Q17 16 17 13.8', 0.8)] },
  // 虫: 上から見た甲虫
  bug: { shapes: [l('M6.8 10.2L3 8M6.4 14L2.6 14.6M7 17.8L3.6 20.6M17.2 10.2L21 8M17.6 14L21.4 14.6M17 17.8L20.4 20.6', 1.1), l('M10.8 3.4L8.4 1.2M13.2 3.4L15.6 1.2', 0.9), f('M12 6.4Q17.6 6.4 17.6 13.8Q17.6 20.8 12 20.8Q6.4 20.8 6.4 13.8Q6.4 6.4 12 6.4Z'), f(C(12, 5, 2.6)), dk('M12 7.8V20.6M7 10.4h10', 0.9), hi('M8.8 12.6V17', 0.8)] },
  // 魚: 横向きの魚
  fish: { shapes: [f('M2.6 12Q8 5 15 7.2Q18 8.4 19 11L22.8 7.2V16.8L19 13Q18 15.6 15 16.8Q8 19 2.6 12Z'), D(C(7, 11.2, 0.95)), dk('M10.2 8.4Q11.8 12 10.2 15.6M13.6 10.4L16.4 12L13.6 13.6', 0.8), hi('M6 9.2Q9 7.4 12.4 7.6', 0.7)] },
  // 薬: 丸底の瓶
  potion: { shapes: [f('M9.4 2.4h5.2v2.2h-1v3.8Q19.2 11 19.2 15.6Q19.2 21.2 12 21.2Q4.8 21.2 4.8 15.6Q4.8 11 10.4 8.4V4.6h-1Z'), dk('M6 14.2Q9 12.8 12 14.2Q15 15.6 18 14.2', 0.9), hi('M7.8 17.4Q7.6 14.4 9 12.4', 0.9), dk('M10.4 6.4h3.2', 0.8)] },
  // 罠: 台と、歯のある 2 枚のあご
  trap: { shapes: [f(R(3, 17.4, 18, 3.2)), f('M4 17.4Q4 7.4 10.8 5L11.6 7.6L9.6 8.6L10.6 10.6L8.4 11.4L9.2 13.6L7.2 14.2L7.6 17.4Z'), f('M20 17.4Q20 7.4 13.2 5L12.4 7.6L14.4 8.6L13.4 10.6L15.6 11.4L14.8 13.6L16.8 14.2L16.4 17.4Z'), D(C(12, 19, 1)), hi('M5.4 15Q5.6 10.6 8.2 8', 0.8)] },
  // 玉: 口をしばった玉
  orb: { shapes: [f(C(12, 13.8, 7.2)), f('M10.2 7L9.2 3.2h5.6L13.8 7Z'), dk('M5.2 12.4Q12 16 18.8 12.4', 0.9), hi('M7.8 12Q8.6 9.4 10.8 8.8', 0.9), dk('M10 5h4', 0.8)] },
  // ビン: 栓をした細い瓶
  vial: { shapes: [f('M8 9.2Q8 7.4 9.8 7.4h4.4Q16 7.4 16 9.2V19.6Q16 21.4 14.2 21.4H9.8Q8 21.4 8 19.6Z'), f(R(10, 4.6, 4, 2.8)), f(R(9.2, 2.2, 5.6, 2.6)), dk('M8.2 12.4h7.6M8.2 17h7.6', 0.9), hi('M10 9.4V11.2', 0.9)] },
  // 砥石: 斜めに置いた四角い石
  whetstone: { shapes: [f('M3.2 13.8L15 5.6L20.8 8.8V12.6L9 20.8L3.2 17.6Z'), dk('M3.2 13.8L9 17L20.8 8.8M9 17V20.8', 0.9), hi('M7 13.6L14.6 8.2', 0.8)] },
  // 収録の無い品
  unknown: { shapes: [f('M6 4.4h12a1.6 1.6 0 0 1 1.6 1.6v12a1.6 1.6 0 0 1 -1.6 1.6H6a1.6 1.6 0 0 1 -1.6 -1.6V6A1.6 1.6 0 0 1 6 4.4Z'), dk('M9.4 9.6Q9.4 7 12 7Q14.6 7 14.6 9.4Q14.6 11 12 12.2V14M12 16.4V17', 1.3)] },
};

/** 段の色（1〜10。2G の並び: 白・紫・黄・桃・緑・青・赤・水色・橙・淡い桃紫） */
export const RARITY_COLORS: readonly string[] = ['#e9e6da', '#b58ce6', '#e8d24a', '#f291b6', '#7fd272', '#6f9ff2', '#ea6450', '#6fd8e2', '#f2a443', '#f0c2ee'];
export const rarityColor = (rarity: number): string => RARITY_COLORS[Math.max(1, Math.min(RARITY_COLORS.length, Math.round(rarity))) - 1]!;

/** 道具の色（種類ごと。同じ種類で分けたい物は id で） */
const ITEM_KIND_COLORS: Partial<Record<ItemPicto, string>> = { potion: '#6fd06a', trap: '#d9b262', orb: '#f291b6', vial: '#f0853f', whetstone: '#e8d24a' };
const ITEM_ID_COLORS: Record<string, string> = { 'item.antidote': '#6fa8f2', 'item.calm_orb': '#ea6450' };
/**
 * モンスターの素材の色（持ち主ごと。2G と同じく、同じ持ち主の素材は同じ色）。表に無い種は、希少度の色で塗る（種を足す時に、ここへ 1 行足すと色が付く）
 */
export const OWNER_COLORS: Record<string, string> = {
  'monster.galdros': '#d2a66a',
  'monster.spinegale': '#e6c43c',
  'monster.rimegale': '#9cc8e6',
  'monster.frostald': '#7cc2f2',
  'monster.venolka': '#b27ce2',
  'monster.borgam': '#f0a44a',
  'monster.grabog': '#7fa45a',
  'monster.veilarn': '#c9d6e0',
  'monster.ignavorg': '#b4623a',
  'monster.aragnel': '#b88a52',
  'monster.narvarg': '#b9c8d4',
  'monster.durgand': '#8a5a3a',
  'monster.nazrok': '#e0743a',
  'monster.skorva': '#d0502e',
  'monster.balkadon': '#6a4a3e',
  'monster.murgant': '#b4794a',
  'monster.lamelzard': '#7d86b8',
  'monster.organos': '#6b5446',
  'monster.delvas': '#d8c48a',
  'monster.alvoda': '#5fb6c8',
  'monster.gravants': '#a89a86',
  'sea.aldoid': '#4fa0b4',
};

const OUTLINE = '#15120c';

function draw(p: Picto, color: string): string {
  const tf = (s: Shape): string => (s.t ? ` transform="${s.t}"` : '');
  const out: string[] = [];
  // 黒い縁
  for (const s of p.shapes) {
    if (s.k === 'f') out.push(`<path d="${s.d}"${tf(s)} fill="${OUTLINE}" stroke="${OUTLINE}" stroke-width="2.3" stroke-linejoin="round"/>`);
    else if (s.k === 'l') out.push(`<path d="${s.d}"${tf(s)} fill="none" stroke="${OUTLINE}" stroke-width="${(s.w ?? 1.6) + 2.3}" stroke-linecap="round" stroke-linejoin="round"/>`);
  }
  // 色
  for (const s of p.shapes) {
    if (s.k === 'f') out.push(`<path d="${s.d}"${tf(s)} fill="${color}"/>`);
    else if (s.k === 'l') out.push(`<path d="${s.d}"${tf(s)} fill="none" stroke="${color}" stroke-width="${s.w ?? 1.6}" stroke-linecap="round" stroke-linejoin="round"/>`);
  }
  // 細部（陰と光）
  for (const s of p.shapes) {
    if (s.k === 'd' || s.k === 'h') out.push(`<path d="${s.d}"${tf(s)} fill="none" stroke="${s.k === 'd' ? '#000' : '#fff'}" stroke-opacity="${s.k === 'd' ? 0.5 : 0.62}" stroke-width="${s.w ?? 0.9}" stroke-linecap="round" stroke-linejoin="round"/>`);
    else if (s.k === 'D' || s.k === 'H') out.push(`<path d="${s.d}"${tf(s)} fill="${s.k === 'D' ? '#000' : '#fff'}" fill-opacity="${s.k === 'D' ? 0.55 : 0.6}"/>`);
  }
  const g = p.rot || p.sc ? `<g transform="rotate(${p.rot ?? 0} 12 12) translate(12 12) scale(${p.sc ?? 1}) translate(-12 -12)">${out.join('')}</g>` : out.join('');
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="-1 -1 26 26" aria-hidden="true" focusable="false">${g}</svg>`;
}

/** 絵の鍵（`weapon:<系統>`・`armor:<部位>`・`item:<種類>`）から、SVG の文字列 */
export function pictoSvg(key: string, color: string): string {
  const [group, name = ''] = key.split(':');
  const p = group === 'weapon' ? WEAPON_PICTOS[name] : group === 'armor' ? ARMOR_PICTOS[name as ArmorSlot] : ITEM_PICTO_SHAPES[name as ItemPicto];
  return draw(p ?? ITEM_PICTO_SHAPES.unknown, color);
}

/** 道具・素材の色: 道具は種類の色、モンスターの素材は持ち主の色、ほかは希少度の色 */
export function itemColor(c: Content, id: string): string {
  if (c.items.has(id)) return ITEM_ID_COLORS[id] ?? ITEM_KIND_COLORS[itemPicto(c, id)] ?? RARITY_COLORS[0]!;
  const owner = itemOwner(c, id);
  return (owner && OWNER_COLORS[owner]) || rarityColor(itemRarity(c, id));
}

/** 絵の鍵と色（装備・道具・素材のどれでも。収録の無い id は「？」の箱） */
export function pictoOf(c: Content, id: string): { key: string; color: string } {
  const g = gearPicto(c, id);
  if (g) return { key: g.kind === 'weapon' ? `weapon:${g.family}` : `armor:${g.slot}`, color: rarityColor(gearRarity(c, id)) };
  return { key: `item:${itemPicto(c, id)}`, color: itemColor(c, id) };
}

/** 絵の鍵と色から、絵文字の要素（span.picto の中に SVG）。文字を持たない（textContent を変えない） */
export function pictoKeyEl(key: string, color: string, cls = ''): HTMLSpanElement {
  const e = document.createElement('span');
  e.className = cls ? `picto ${cls}` : 'picto';
  e.dataset.picto = key;
  e.dataset.color = color;
  // 形の表と色の表から組み立てた文字列だけを入れる（利用者・保存データの文字は入らない）
  e.innerHTML = pictoSvg(key, color);
  return e;
}

/** 装備・道具・素材の id から、絵文字の要素 */
export function pictoEl(c: Content, id: string, cls = ''): HTMLSpanElement {
  const { key, color } = pictoOf(c, id);
  return pictoKeyEl(key, color, cls);
}

/** 絵文字を、画像の URL にしたもの（img の src・背景の絵に使う所。v0.84.0 のタッチの道具ボタン） */
export function pictoDataUrl(c: Content, id: string): string {
  const { key, color } = pictoOf(c, id);
  return `data:image/svg+xml,${encodeURIComponent(pictoSvg(key, color))}`;
}
