// 段階（初級・中級・上級・極級）による個体の強さと、防具による軽減。計算だけ。
// 個体の強さは「元の定義へ倍率を掛けた定義」を作って渡す。モンスターの処理（monster.ts）は、段階を知らないまま動く。
import { ARMOR_SLOTS, type Content, type MonsterDef, type RankDef } from '../data/schemas';

/** ★4 の 4 種の体力と歩く速さ（初級・中級・上級。v0.119.0。tools/beast4/species.py の hp・speed と同じ） */
const BEAST4_HP: Record<string, readonly number[]> = {
  'monster.durgand': [4000, 6000, 9800], 'monster.nazrok': [3800, 5800, 9500], 'monster.skorva': [3600, 5400, 9000], 'monster.balkadon': [4000, 6000, 9800],
  'monster.murgant': [5000, 7200, 11000], // ★5 へ上がる緊急（v0.123.0。D-232）
  'monster.lamelzard': [4600, 7400, 11200], 'monster.organos': [4900, 7800, 11800], // ★6 の 2 種（v0.124.0。D-233。tools/beast6/species）
};
const BEAST4_SPEED: Record<string, readonly number[]> = {
  'monster.durgand': [2.8, 3.0, 3.2], 'monster.nazrok': [2.6, 2.8, 3.0], 'monster.skorva': [3.2, 3.4, 3.6], 'monster.balkadon': [2.4, 2.6, 2.8],
  'monster.murgant': [2.8, 3.0, 3.2],
  'monster.lamelzard': [2.5, 2.7, 2.9], 'monster.organos': [2.3, 2.5, 2.7],
};

/**
 * 初級（倍率がすべて 1 の段階）の個体を、元の定義から変える種（v0.118.0。D-227）。
 * 中級から出ていた種を、初級の ★4 にも出したもの: 元の定義は中級の値なので、初級の体力・速さをここに書く。
 */
const RANK1: Record<string, Partial<MonsterDef>> = {
  'monster.aragnel': { hp: 4200, moveSpeed: 3.0 },
  'monster.narvarg': { hp: 3600, moveSpeed: 2.5 },
  // 亜種（元の定義はスパインゲイルの写し = 1450）。★4 なので、原種の初級より硬い
  'monster.rimegale': { hp: 2800 },
  // ★4 の 4 種（v0.119.0。D-228。tools/beast4）: 元の定義は中級の値
  ...Object.fromEntries(Object.keys(BEAST4_HP).map((id) => [id, { hp: BEAST4_HP[id]![0]!, moveSpeed: BEAST4_SPEED[id]![0]! }])),
};

/**
 * その段階の個体の定義。体力・怒りの必要量・部位の耐久・怯みと切断の必要量・技と技の間隔を、段階の倍率で変える。
 * 倍率がすべて 1 なら、元の定義をそのまま返す（初級は v0.8.0 までと 1 tick も変わらない）。
 * 与えるダメージ（attackScale）は定義ではなく、simulation が当てる時に掛ける。
 */
export function scaleMonsterDef(def: MonsterDef, rank: RankDef): MonsterDef {
  const s = rank.monster;
  if (s.hpScale === 1 && s.partScale === 1 && s.cooldownScale === 1) return RANK1[def.id] ? { ...def, ...RANK1[def.id] } : def;
  const part = (v: number): number => Math.max(1, Math.round(v * s.partScale));
  const [lo, hi] = def.ai.cooldownTicks;
  const cool = (v: number): number => Math.max(1, Math.round(v * s.cooldownScale));
  return {
    ...def,
    ...(def.id === 'monster.spinegale' || def.id === 'monster.rimegale' ? { spinegaleRank: rank.order, moveSpeed: [2.8, 3.0, 3.2][Math.min(2,rank.order-1)]! } : {}),
    ...(def.id === 'monster.frostald' ? { frostaldRank: rank.order, moveSpeed: [2.45,2.65,2.85][Math.min(2,rank.order-1)]! } : {}),
    ...(def.id === 'monster.venolka' ? { venolkaRank: rank.order, moveSpeed: [3,3.2,3.4][Math.min(2,rank.order-1)]! } : {}),
    ...(def.id === 'monster.borgam' ? { borgamRank: rank.order, moveSpeed: [2.9, 3.1, 3.3][Math.min(2, rank.order - 1)]! } : {}),
    ...(def.id === 'monster.delvas' ? { moveSpeed: [2.7, 2.9, 3.1][Math.min(2, rank.order - 1)]! } : {}),
    ...(def.id === 'monster.alvoda' ? { moveSpeed: [2.9, 3.1, 3.3][Math.min(2, rank.order - 1)]! } : {}),
    ...(def.id === 'monster.grabog' ? { moveSpeed: [2.6, 2.8, 3.0][Math.min(2, rank.order - 1)]! } : {}),
    ...(BEAST4_SPEED[def.id] ? { moveSpeed: BEAST4_SPEED[def.id]![Math.min(2, rank.order - 1)]! } : {}),
    ...(def.id === 'monster.aragnel' ? { moveSpeed: [3.0, 3.2, 3.4][Math.min(2, rank.order - 1)]! } : {}),
    ...(def.id === 'monster.veilarn' ? { moveSpeed: [3.0, 3.2, 3.4][Math.min(2, rank.order - 1)]! } : def.id === 'monster.ignavorg' ? { moveSpeed: [2.6, 2.8, 3.0][Math.min(2, rank.order - 1)]! } : {}),
    ...(def.id === 'monster.gravants' ? { moveSpeed: [2.45, 2.6, 2.75][Math.min(2, rank.order - 1)]! } : {}),
    ...(def.id === 'monster.narvarg' ? { moveSpeed: [2.5, 2.7, 2.9][Math.min(2, rank.order - 1)]! } : {}), // 氷鬚獣（v0.113.0。tools/narvarg/spec.py の speed）
    hp: BEAST4_HP[def.id] ? BEAST4_HP[def.id]![Math.min(2, rank.order - 1)]! : def.id === 'monster.narvarg' ? [3600, 6000, 9800][Math.min(2, rank.order - 1)]! : def.id === 'monster.aragnel' ? [4200, 5600, 9200][Math.min(2, rank.order - 1)]! : def.id === 'monster.veilarn' ? [3200, 5900, 9600][Math.min(2, rank.order - 1)]! : def.id === 'monster.ignavorg' ? [3400, 6200, 10000][Math.min(2, rank.order - 1)]! : def.id === 'monster.grabog' ? [2500, 5200, 8800][Math.min(2, rank.order - 1)]! : def.id === 'monster.gravants' ? [2700, 5600, 9400][Math.min(2, rank.order - 1)]! : def.id === 'monster.alvoda' ? [2450, 5100, 8700][Math.min(2, rank.order - 1)]! : def.id === 'monster.delvas' ? [2350, 4900, 8300][Math.min(2, rank.order - 1)]! : def.id === 'monster.borgam' ? [2100, 4400, 7400][Math.min(2, rank.order - 1)]! : def.id === 'monster.venolka' ? [1950,4100,7000][Math.min(2,rank.order-1)]! : def.id === 'monster.frostald' ? [1750,3700,6400][Math.min(2,rank.order-1)]! : def.id === 'monster.spinegale' ? [1450, 3200, 5800][Math.min(2,rank.order-1)]! : def.id === 'monster.rimegale' ? [1900, 4200, 7500][Math.min(2, rank.order - 1)]! : Math.max(1, Math.round(def.hp * s.hpScale)),
    rage: def.rage ? { ...def.rage, threshold: Math.max(1, Math.round(def.rage.threshold * s.hpScale)) } : def.rage,
    parts: def.parts.map((p) => ({
      ...p,
      breakDurability: p.breakDurability === null ? null : part(p.breakDurability),
      flinch: p.flinch ? { ...p.flinch, threshold: part(p.flinch.threshold), growth: part(p.flinch.growth) } : p.flinch,
      sever: p.sever ? { ...p.sever, threshold: part(p.sever.threshold) } : p.sever,
    })),
    ai: { ...def.ai, cooldownTicks: [cool(lo), Math.max(cool(lo), cool(hi))] },
  };
}

/** 防御力の合計。部位ごとに 1 つだけ数える（同じ部位が 2 つ渡されたら、高い方）。この版に無い ID は数えない。 */
export function totalDefense(content: Content, armorIds: readonly string[]): number {
  let total = 0;
  for (const slot of ARMOR_SLOTS) {
    let best = 0;
    for (const id of armorIds) {
      const a = content.armor.get(id);
      if (a && a.slot === slot && a.defense > best) best = a.defense;
    }
    total += best;
  }
  return total;
}

/** 受けるダメージへ掛ける倍率: base / (base + 防御力)。防御力 0 なら 1。 */
export function defenseScale(content: Content, defense: number): number {
  const base = content.armorRules.base;
  return base / (base + Math.max(0, defense));
}
