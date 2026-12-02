// 海戦（v0.114.0。利用者の指示 2026-12-01。D-223。docs/spec.md の 49 章）: データの形・解放の決まり・報酬の抽選・検査。
// 正本は public/data/naval.json。DOM・Three.js・現在時刻に触れない（Node のテストと同じコードで動かす）。
import { SeededRng } from '../core/seededRng';
import type { Content, ItemStack, QuestDef } from './schemas';

/** 船の調整値（机上の値。秒・m・m/s） */
export interface NavalShipDef {
  hull: number;
  /** 速さの段（後進・停止・微速・半速・全速）。順番どおりに 5 つ */
  speeds: number[];
  speedNames: string[];
  accel: number;
  decel: number;
  /** 進んでいる時の、最大の旋回（rad/s）と、止まっている時の旋回 */
  turn: number;
  turnStill: number;
  cannon: { reload: number; damage: number; partDamage: number; minRange: number; maxRange: number; arcDeg: number; balls: number };
  harpoon: { reload: number; damage: number; partDamage: number; speed: number; range: number; stunSec: number };
  charge: { stock: number; interval: number; fuse: number; radius: number; damage: number; partDamage: number; surfaceFactor: number; selfDamage: number; selfRadius: number };
  /** 大破に近い時の応急修理（回数・直る量・かかる秒） */
  repair: { uses: number; amount: number; seconds: number };
}

export interface NavalPartDef { id: string; name: string; hp: number }

/** 海のモンスター。技の値（ダメージ・間合い）だけをデータに持ち、動きの組み立ては src/game/naval.ts */
export interface SeaMonsterDef {
  id: string;
  name: string;
  /** 別名（「渦鰭竜」など）。図鑑の代わりに漁師の話と結果に出す */
  title: string;
  hp: number;
  /** 体力がこの割合を切ると怒る（技が速く・渦潮を使う） */
  rageAt: number;
  /** 体の長さ（m）と、節の数（当たりと描画が同じ節を使う） */
  length: number;
  nodes: number;
  /** 泳ぐ速さ（水面・潜航）m/s */
  swim: number;
  dive: number;
  parts: NavalPartDef[];
  attacks: {
    rise: { damage: number; radius: number; warnSec: number };
    charge: { damage: number; speed: number; windSec: number; dashSec: number };
    jet: { damage: number; range: number; width: number; windSec: number; brokenRange: number; brokenDamage: number };
    tail: { damage: number; radius: number; windSec: number; reach: number };
    whirl: { damagePerSec: number; radius: number; core: number; pull: number; seconds: number; brokenSeconds: number };
  };
}

export interface NavalRewardRoll { itemId: string; count: number; weight: number }

/** 海の狩り（1 体を狩る依頼）。questClears には id で記録する（依頼の一覧には出ない） */
export interface NavalHuntDef {
  id: string;
  monsterId: string;
  name: string;
  /** 解放: その級を終えたら（D-223。各級の解放ごとに、新しい海のモンスター） */
  unlock: { rankCleared: string };
  /** 強さの目安の級（報酬の素材の級。工房の「その級の装備」の検査に使う） */
  rankId: string;
  timeLimitSec: number;
  client: string;
  text: string;
  rewards: { money: number; fixed: ItemStack[]; draws: number; table: NavalRewardRoll[] };
  /** 部位を壊すと、終わった時に足される報酬 */
  breakRewards: Record<string, ItemStack[]>;
}

export interface NavalDef {
  schemaVersion: number;
  note?: string;
  /** 話しかける漁師（hub.json の npcs の id） */
  fisherNpcId: string;
  ship: NavalShipDef;
  monsters: SeaMonsterDef[];
  hunts: NavalHuntDef[];
}

type Progress = { progress: { questClears: Readonly<Record<string, number>> } };

/**
 * その級を終えたか: その級の依頼のうち、いちばん上の星にある緊急（lane が urgent・promotion）を、全部達成した。
 * 緊急が無ければ、いちばん上の星の main。どちらも無ければ、いちばん上の星の全部。
 * 級に依頼を足しても（初級の ★6 の緊急など）、ここを直さずに「最後の関所」へ付いていく。
 */
export function rankFinalQuests(content: Pick<Content, 'quests'>, rankId: string): QuestDef[] {
  // 準備中の緊急（progression の plans）の後に置いた依頼は、まだ開けないので数えない（v0.124.0。D-233。★6 の依頼）
  const quests = [...content.quests.values()].filter((q) => q.rankId === rankId && q.kind !== 'gather' && (q.requires ?? []).every((id) => content.quests.has(id)));
  if (quests.length === 0) return [];
  const top = Math.max(...quests.map((q) => q.board?.stars ?? 0));
  const atTop = quests.filter((q) => (q.board?.stars ?? 0) === top);
  const urgent = atTop.filter((q) => q.board?.lane === 'urgent' || q.board?.lane === 'promotion');
  if (urgent.length) return urgent;
  const main = atTop.filter((q) => q.board?.lane === 'main');
  return main.length ? main : atTop;
}

export function rankCleared(doc: Progress, content: Pick<Content, 'quests'>, rankId: string): boolean {
  const finals = rankFinalQuests(content, rankId);
  return finals.length > 0 && finals.every((q) => (doc.progress.questClears[q.id] ?? 0) > 0);
}

export function navalHuntUnlocked(doc: Progress, content: Pick<Content, 'quests'>, hunt: NavalHuntDef): boolean {
  return rankCleared(doc, content, hunt.unlock.rankCleared);
}

/** 海戦そのものが開いているか（どれか 1 つの海の狩りが開いている） */
export function navalOpen(doc: Progress, content: Pick<Content, 'quests' | 'naval'>): boolean {
  return (content.naval?.hunts ?? []).some((h) => navalHuntUnlocked(doc, content, h));
}

/** 報酬を決める（seed から決まる。部位を壊した数だけ足す） */
export function rollNavalRewards(hunt: NavalHuntDef, broken: readonly string[], seed: number): { money: number; items: ItemStack[] } {
  const rng = new SeededRng(seed ^ 0x5ea5ea);
  const bag = new Map<string, number>();
  const add = (s: ItemStack): void => { bag.set(s.itemId, (bag.get(s.itemId) ?? 0) + s.count); };
  hunt.rewards.fixed.forEach(add);
  const total = hunt.rewards.table.reduce((n, r) => n + r.weight, 0);
  for (let i = 0; i < hunt.rewards.draws && total > 0; i++) {
    let pick = rng.next() * total;
    for (const r of hunt.rewards.table) {
      pick -= r.weight;
      if (pick < 0) { add(r); break; }
    }
  }
  for (const p of broken) (hunt.breakRewards[p] ?? []).forEach(add);
  return { money: hunt.rewards.money, items: [...bag].map(([itemId, count]) => ({ itemId, count })) };
}

/** 海の狩りで手に入る素材（工房の「どこかで手に入る」の検査に足す） */
export function navalMaterials(naval: NavalDef | undefined): Map<string, string> {
  const out = new Map<string, string>();
  for (const h of naval?.hunts ?? []) {
    const ids = [...h.rewards.fixed, ...h.rewards.table, ...Object.values(h.breakRewards).flat()].map((s) => s.itemId);
    for (const id of ids) if (!out.has(id)) out.set(id, h.rankId);
  }
  return out;
}

const isNum = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v);
const pos = (v: unknown): boolean => isNum(v) && v > 0;

/** 検査（読み込みの時。間違いは文で返す） */
export function validateNaval(n: NavalDef, content: Pick<Content, 'materials' | 'ranks' | 'hub' | 'quests'>): string[] {
  const e: string[] = [];
  const s = n.ship;
  if (!s || !pos(s.hull) || s.speeds?.length !== 5 || s.speedNames?.length !== 5) e.push('naval: ship の hull・speeds（5 段）・speedNames が不正');
  else {
    for (let i = 1; i < 5; i++) if (!(s.speeds[i]! > s.speeds[i - 1]!)) e.push('naval: speeds は後進から全速へ、だんだん速く');
    if (s.speeds[1] !== 0) e.push('naval: speeds の 2 つ目は停止（0）');
    for (const [k, v] of Object.entries({ ...s.cannon, ...s.harpoon, ...s.charge, ...s.repair, accel: s.accel, decel: s.decel, turn: s.turn, turnStill: s.turnStill })) if (!(isNum(v) && v >= 0)) e.push(`naval: ship の ${k} が不正`);
  }
  if (!(content.hub.npcs ?? []).some((p) => p.id === n.fisherNpcId)) e.push(`naval: 漁師 ${n.fisherNpcId} が hub.json の npcs に無い`);
  const monsters = new Set<string>();
  for (const m of n.monsters ?? []) {
    if (monsters.has(m.id)) e.push(`naval: モンスター ${m.id} が重複`);
    monsters.add(m.id);
    if (!pos(m.hp) || !pos(m.length) || !(Number.isInteger(m.nodes) && m.nodes >= 6) || !pos(m.swim) || !pos(m.dive)) e.push(`naval: ${m.id} の体力・長さ・節・速さが不正`);
    if (!(m.rageAt > 0 && m.rageAt < 1)) e.push(`naval: ${m.id} の rageAt は 0〜1`);
    for (const p of ['head', 'fin', 'tail']) if (!m.parts.some((x) => x.id === p && pos(x.hp))) e.push(`naval: ${m.id} に部位 ${p} が無い`);
  }
  const ids = new Set<string>();
  for (const h of n.hunts ?? []) {
    const w = `naval hunt ${h.id}`;
    if (ids.has(h.id) || content.quests.has(h.id)) e.push(`${w}: id が重複（依頼の id とも重ならない）`);
    ids.add(h.id);
    if (!monsters.has(h.monsterId)) e.push(`${w}: モンスター ${h.monsterId} が無い`);
    if (!content.ranks.has(h.unlock?.rankCleared) || !content.ranks.has(h.rankId)) e.push(`${w}: 級が無い`);
    if (!pos(h.timeLimitSec)) e.push(`${w}: timeLimitSec が不正`);
    const stacks = [...h.rewards.fixed, ...h.rewards.table, ...Object.values(h.breakRewards).flat()];
    for (const st of stacks) {
      if (!content.materials.has(st.itemId)) e.push(`${w}: 素材 ${st.itemId} が無い`);
      if (!(Number.isInteger(st.count) && st.count > 0)) e.push(`${w}: 素材 ${st.itemId} の数が不正`);
    }
    for (const r of h.rewards.table) if (!pos(r.weight)) e.push(`${w}: 抽選の重み ${r.itemId} が不正`);
    const mon = n.monsters.find((m) => m.id === h.monsterId);
    for (const p of Object.keys(h.breakRewards)) if (mon && !mon.parts.some((x) => x.id === p)) e.push(`${w}: 部位 ${p} が無い`);
  }
  // 各級の解放ごとに 1 体（同じ級の解放に 2 体を置かない）
  const byRank = new Set<string>();
  for (const h of n.hunts ?? []) {
    if (byRank.has(h.unlock.rankCleared)) e.push(`naval: ${h.unlock.rankCleared} の解放に、海の狩りが 2 つある`);
    byRank.add(h.unlock.rankCleared);
  }
  return e;
}
