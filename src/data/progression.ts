// 級の中の星の進め方（v0.118.0。D-227。docs/spec.md の 52 章）。
// 依頼の星・分類（緊急）・受けられる条件を、掲示の progression の表から決める。ここは計算だけ（DOM・保存・時刻に触れない）。
//
// 決まり:
// - 星 N の緊急（urgent）は、星 N-1 の狩りの依頼（狩らない依頼は数えない）と、星 N-1 の緊急を、全部達成すると開く。
// - 星 N の緊急を全部達成すると、狩人の星が N へ上がる。緊急は、上がった先の星 N の一覧に出る。
// - 星 N のほかの依頼は、星 N の緊急を全部達成すると、まとめて開く（★1 は最初から）。
// - 準備中（plans）の緊急は、達成できない（その先の星へは、まだ上がれない）。
import type { Content, ProgressionDef, QuestDef } from './schemas';

/** 狩りの依頼か（緊急の条件に数える）。狩らない依頼（採集・採掘・納品・採取ツアー）は数えない */
const isHunt = (q: QuestDef | undefined): boolean => !!q && q.kind !== 'gather';

/** 検査と、依頼への当てはめ（読み込みの時に 1 回）。errors を返す */
export function applyProgression(content: Pick<Content, 'quests' | 'ranks' | 'board'>): string[] {
  const p = content.board.progression;
  if (!p) return [];
  const e: string[] = [];
  const w = 'board progression';
  if (!content.ranks.has(p.rankId)) e.push(`${w}: 級 ${p.rankId} が無い`);
  for (const r of p.hiddenRanks ?? []) {
    if (!content.ranks.has(r)) e.push(`${w}: 隠す級 ${r} が無い`);
    if (r === p.rankId) e.push(`${w}: 進め方の級 ${r} は隠せない`);
  }
  const planIds = new Set<string>();
  for (const pl of p.plans ?? []) {
    if (!pl.id || planIds.has(pl.id) || content.quests.has(pl.id)) e.push(`${w}: 準備中の id ${pl.id} が空か重複`);
    planIds.add(pl.id);
    if (!pl.name || !pl.target || !pl.client || !pl.text) e.push(`${w}: 準備中 ${pl.id} の名前・標的・依頼人・話が無い`);
  }
  const steps = [...(p.steps ?? [])].sort((a, b) => a.stars - b.stars);
  const seen = new Set<string>();
  const usedPlans = new Set<string>();
  steps.forEach((s, i) => {
    if (s.stars !== i + 1) e.push(`${w}: 星は 1 から順に、抜けずに並べる（${s.stars}）`);
    if (s.stars === 1 && s.urgent.length) e.push(`${w}: ★1 に緊急は置かない`);
    if (s.stars > 1 && !s.urgent.length) e.push(`${w}: ★${s.stars} へ上がる緊急が無い`);
    // 緊急が準備中の星にも、ほかの依頼を置ける（v0.124.0。D-233）: 受けられる条件に準備中の id が入るので、緊急ができるまで開かない
    for (const id of [...s.urgent, ...s.quests]) {
      if (seen.has(id)) e.push(`${w}: ${id} が 2 か所にある`);
      seen.add(id);
      if (planIds.has(id)) {
        if (!s.urgent.includes(id)) e.push(`${w}: 準備中 ${id} は緊急にだけ置ける`);
        usedPlans.add(id);
        continue;
      }
      const q = content.quests.get(id);
      if (!q) { e.push(`${w}: 依頼 ${id} が無い`); continue; }
      if (q.rankId !== p.rankId) e.push(`${w}: 依頼 ${id} の級 ${q.rankId} が、進め方の級と違う`);
      if (s.urgent.includes(id) && !isHunt(q)) e.push(`${w}: 緊急 ${id} は狩りの依頼にする`);
    }
  });
  for (const id of planIds) if (!usedPlans.has(id)) e.push(`${w}: 準備中 ${id} が、どの星にも無い`);
  for (const q of content.quests.values()) {
    if (q.rankId === p.rankId && isHunt(q) && !seen.has(q.id)) e.push(`${w}: ${p.rankId} の狩りの依頼 ${q.id} が、どの星にも無い`);
  }
  if (e.length) return e;

  // 当てはめ
  const hidden = new Set(p.hiddenRanks ?? []);
  for (const q of content.quests.values()) if (hidden.has(q.rankId)) q.hidden = true;
  const realQuests = (ids: string[]): string[] => ids.filter((id) => content.quests.has(id));
  steps.forEach((s, i) => {
    const prev = steps[i - 1];
    const urgentNeeds = prev ? [...realQuests(prev.urgent), ...prev.quests.filter((id) => isHunt(content.quests.get(id)))] : [];
    for (const id of realQuests(s.urgent)) {
      const q = content.quests.get(id)!;
      q.requires = urgentNeeds;
      if (q.board) q.board = { ...q.board, stars: s.stars, lane: 'urgent' };
    }
    for (const id of s.quests) {
      const q = content.quests.get(id)!;
      // 準備中の緊急（plans の id）も条件に入れる = 達成の記録に無いので、緊急ができるまで開かない（v0.124.0。D-233）
      q.requires = [...s.urgent];
      if (q.board) q.board = { ...q.board, stars: s.stars, lane: q.board.lane === 'urgent' ? 'free' : q.board.lane };
    }
  });
  return [];
}

/** 依頼の達成回数から、狩人の星（進め方の級の中）。進め方が無ければ null */
export function hunterStars(content: Pick<Content, 'board'>, clears: Readonly<Record<string, number>>): number | null {
  const p = content.board.progression;
  if (!p) return null;
  let stars = 1;
  for (const s of [...p.steps].sort((a, b) => a.stars - b.stars)) {
    if (s.stars === 1) continue;
    if (!s.urgent.every((id) => (clears[id] ?? 0) > 0)) break;
    stars = s.stars;
  }
  return stars;
}

/** 次の星へ上がる緊急（いまの星の次）。最後の星まで上がっていれば null */
export function nextPromotion(content: Pick<Content, 'board' | 'quests'>, clears: Readonly<Record<string, number>>): { stars: number; urgent: { id: string; name: string; done: boolean; plan: boolean }[] } | null {
  const p = content.board.progression;
  const now = hunterStars(content, clears);
  if (!p || now === null) return null;
  const s = p.steps.find((x) => x.stars === now + 1);
  if (!s) return null;
  return {
    stars: s.stars,
    urgent: s.urgent.map((id) => {
      const plan = p.plans.find((x) => x.id === id);
      return { id, name: plan ? plan.name : content.quests.get(id)?.name ?? id, done: (clears[id] ?? 0) > 0, plan: !!plan };
    }),
  };
}

/** 受けられる条件の id の名前（依頼の名前。準備中の緊急なら、その名前に「（準備中）」）。v0.124.0 */
export function requireName(content: Pick<Content, 'board' | 'quests'>, id: string): string {
  const q = content.quests.get(id);
  if (q) return q.name;
  const plan = content.board.progression?.plans.find((x) => x.id === id);
  return plan ? `${plan.name}（準備中）` : id;
}

/** 準備中の依頼が置かれた星 */
export function planStars(p: ProgressionDef, planId: string): number | null {
  return p.steps.find((s) => s.urgent.includes(planId))?.stars ?? null;
}
