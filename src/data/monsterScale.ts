// 種の大きさ（v0.98.0。docs/spec.md の 39.6、D-207）。MonsterDef.scale（無ければ 1）を、読み込みの時に、その種の長さの値へ掛ける。
//
// 掛けるもの: 体の円（bodyRadius）・押し合いの円（collision）・間合い取り（approach.stopDist）・近くで気づく距離（discover.closeRange）・
//   部位の形（parts の shapes と、切断の後の形）・追従の表（follow。cm の整数）・AI の間合い（choices の minDist・maxDist・clearAhead）、
//   その種の技（id が「種の id.」で始まる技）の、砂に沈めて休む間の押し合いの円（buried.collision）・進む距離（移動曲線）・判定の軌道（握り・太さ・長さ）・岩を打ち上げる所（体の座標）と弧の高さ。
// 掛けないもの: 時間（tick）・角度・体力・ダメージ・歩く速さ・向きを変える速さ・遠くで気づく距離（discover.range）・追う距離（ai.aggroRange）、
//   落ちる岩の散らばり（spread）と太さ（radius）: 岩は体から離れた物で、狙った所のまわりの広さは技の決まり（体に合わせて広げると、避ける所の広さが 2 倍を越える）。
// 技で進む距離を掛けるのは、追従の表（描画の骨で、倍率 1 の距離を進めて作った表）と、描画の脚の運びを合わせるため（体が大きいので、同じ動きで大きく進む）。
// 移動曲線と判定の軌道が、ほかの種・狩人の技と共有なら、写しを作って、その種の技だけを付け替える（共有の物は変えない）。
// DOM・Three.js に触れない（src/game と同じ決まり）。
import type { Content, CurveDef, FollowTable, HurtShapeDef, MonsterDef, ShapeTrackDef, Triple } from './schemas';

export function applyMonsterScales(content: Content): void {
  for (const m of content.monsters.values()) {
    const s = m.scale ?? 1;
    if (s !== 1) scaleMonster(content, m, s);
  }
}

function scaleFollow(t: FollowTable, s: number): void {
  const grid = (g: (Int16Array | null)[][] | null): void => {
    for (const row of g ?? []) {
      for (const a of row) {
        if (!a) continue;
        for (let i = 0; i < a.length; i++) a[i] = Math.round(a[i]! * s);
      }
    }
  };
  for (const g of t.actions.values()) grid(g);
  grid(t.sleep);
  for (const st of Object.values(t.states)) grid(st?.grid ?? null);
}

function scaleMonster(content: Content, m: MonsterDef, s: number): void {
  const L = (v: number): number => v * s;
  const P = (p: Triple): Triple => [p[0] * s, p[1] * s, p[2] * s];
  const shape = (h: HurtShapeDef): HurtShapeDef => ({ ...h, a: P(h.a), ...(h.b ? { b: P(h.b) } : {}), r: L(h.r) });
  m.bodyRadius = L(m.bodyRadius);
  if (m.collision) m.collision = m.collision.map((c) => ({ z: L(c.z), r: L(c.r) }));
  if (m.approach) m.approach = { ...m.approach, stopDist: L(m.approach.stopDist) };
  if (m.discover) m.discover = { ...m.discover, closeRange: L(m.discover.closeRange) };
  m.parts = m.parts.map((p) => ({ ...p, shapes: p.shapes.map(shape), ...(p.sever ? { sever: { ...p.sever, shapesAfter: p.sever.shapesAfter.map(shape) } } : {}) }));
  m.ai = {
    ...m.ai,
    choices: m.ai.choices.map((c) => ({ ...c, minDist: L(c.minDist), maxDist: L(c.maxDist), ...(c.clearAhead !== undefined ? { clearAhead: L(c.clearAhead) } : {}) })),
  };
  if (m.follow) scaleFollow(m.follow, s);
  // その種の技
  const prefix = `${m.id}.`;
  const own = [...content.actions.values()].filter((a) => a.actionId.startsWith(prefix));
  const others = [...content.actions.values()].filter((a) => !a.actionId.startsWith(prefix));
  const sharedCurve = new Set(others.map((a) => a.rootMotion?.curveId).filter((c): c is string => !!c));
  const sharedTrack = new Set(others.flatMap((a) => [...a.hitWindows.map((h) => h.shapeTrack), a.weaponTrack, a.offhandTrack]).filter((t): t is string => !!t));
  const curveFor = new Map<string, string>(), trackFor = new Map<string, string>();
  const curve = (id: string): string => {
    const had = curveFor.get(id);
    if (had) return had;
    const c = content.curves.get(id);
    if (!c) return id;
    const out: CurveDef = { id: sharedCurve.has(id) ? `${id}@${m.id}` : id, keys: c.keys.map(([t, d]) => [t, d * s] as [number, number]) };
    content.curves.set(out.id, out);
    curveFor.set(id, out.id);
    return out.id;
  };
  const track = (id: string): string => {
    const had = trackFor.get(id);
    if (had) return had;
    const t = content.tracks.get(id);
    if (!t) return id;
    const out: ShapeTrackDef = { ...t, id: sharedTrack.has(id) ? `${id}@${m.id}` : id, radius: L(t.radius), from: L(t.from), to: L(t.to), keys: t.keys.map((k) => ({ ...k, grip: P(k.grip) })) };
    content.tracks.set(out.id, out);
    trackFor.set(id, out.id);
    return out.id;
  };
  for (const a of own) {
    if (a.rootMotion?.curveId) a.rootMotion = { ...a.rootMotion, curveId: curve(a.rootMotion.curveId) };
    a.hitWindows = a.hitWindows.map((h) => ({ ...h, shapeTrack: track(h.shapeTrack) }));
    if (a.weaponTrack) a.weaponTrack = track(a.weaponTrack);
    if (a.offhandTrack) a.offhandTrack = track(a.offhandTrack);
    // 砂に沈めて休む間の押し合いの円（v0.107.0）
    if (a.buried?.collision) a.buried = { ...a.buried, collision: a.buried.collision.map((c) => ({ z: L(c.z), r: L(c.r) })) };
    if (a.hazards) {
      a.hazards = a.hazards.map((z) => ({ ...z, peak: L(z.peak ?? 6), ...(z.origin ? { origin: P(z.origin) } : {}) }));
    }
  }
}
