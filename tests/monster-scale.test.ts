// 種の大きさの倍率（v0.98.0。MonsterDef.scale、docs/spec.md の 39.6、D-207。利用者の指示 2026-11-30「あと1.5倍くらい全幅も高さも大きくして」）。
// - 読み込み（src/data/monsterScale.ts）: その種の長さの値（体の円・押し合いの円・部位の形・追従の表・判定の軌道・技で進む距離・落石・AI の間合い）だけに倍率が掛かり、
//   時間・角度・体力・ダメージ・歩く速さ・向く速さ・遠くで気づく距離・追う距離・落ちる岩の散らばりと太さは変わらない。ほかの種と、狩人の技の値は変わらない
// - 描画（src/render/monsterRig.ts の mountMonsterRig）: 入れ物の中の体は、倍率 1 の体を、そのまま倍率だけ大きくした姿になる
//   （脚の運び・首の向き・技の振り付けの計算が、ワールドの座標と行き来する所で、倍率を取り違えていない）
import { Bone, Vector3 } from 'three';
import { beforeAll, describe, expect, it } from 'vitest';
import type { ActionDef, Content, CurveDef, MonsterDef, ShapeTrackDef } from '../src/data/schemas';
import { applyMonsterScales } from '../src/data/monsterScale';
import { newRun } from '../src/game/action';
import { createMonster, type MonsterState } from '../src/game/monster';
import { Simulation } from '../src/game/sim';
import { GaldrosRig } from '../src/render/galdrosRig';
import { mountMonsterRig, placeMonsterRig, type MonsterRigCtx } from '../src/render/monsterRig';
import { baseOptions, loadContent, run } from './helpers';

const G = 'monster.galdros';
let base: Content, scaled: Content, S = 1;
beforeAll(async () => {
  base = await loadContent({ unscaled: true });
  scaled = await loadContent();
  S = scaled.monsters.get(G)!.scale ?? 1;
});

const own = (c: Content, id: string): ActionDef[] => [...c.actions.values()].filter((a) => a.actionId.startsWith(`${id}.`));
const close = (a: number, b: number, what: string): void => expect(Math.abs(a - b), `${what}: ${a} と ${b}`).toBeLessThan(1e-9);

describe('種の大きさの倍率（読み込み）', () => {
  it('ガルドロスは 1.4655 倍（図鑑の全長 8.5m ÷ 設定図の体 5.8m）、霜棘竜リムゲイルは 1.2 倍（v0.108.0）。倍率は 0.5〜3 で、書いていない種は 1', () => {
    expect(S).toBeCloseTo(8.5 / 5.8, 3);
    const entry = scaled.bestiary.species.find((s) => s.id === G) as unknown as { size?: number };
    expect(entry.size).toBe(8.5);
    expect(scaled.monsters.get('monster.rimegale')!.scale).toBe(1.2);
    // 幼体（v0.118.0。D-227）: ガルドロスの幼体 0.6・スパインゲイルの幼体 0.5（親の体を小さくして描く）
    expect(scaled.monsters.get('monster.galdros_juv')!.scale).toBe(0.6);
    expect(scaled.monsters.get('monster.spinegale_juv')!.scale).toBe(0.5);
    for (const m of scaled.monsters.values()) if (m.id !== G && m.id !== 'monster.rimegale' && !m.herd) expect(m.scale ?? 1, m.id).toBe(1);
  });

  it('体の長さの値だけに倍率が掛かり、時間・角度・体力・速さ・気づく距離は変わらない', () => {
    const a = base.monsters.get(G)!, b = scaled.monsters.get(G)!;
    close(b.bodyRadius, a.bodyRadius * S, 'bodyRadius');
    b.collision!.forEach((c, i) => {
      close(c.z, a.collision![i]!.z * S, `collision[${i}].z`);
      close(c.r, a.collision![i]!.r * S, `collision[${i}].r`);
    });
    close(b.approach!.stopDist, a.approach!.stopDist * S, 'approach.stopDist');
    expect(b.approach!.faceDeg).toBe(a.approach!.faceDeg);
    close(b.discover!.closeRange, a.discover!.closeRange * S, 'discover.closeRange');
    expect(b.discover!.range).toBe(a.discover!.range);
    expect(b.discover!.fovDeg).toBe(a.discover!.fovDeg);
    for (const k of ['hp', 'moveSpeed', 'turnDegPerSec', 'breakStaggerTicks'] as const) expect(b[k], k).toBe(a[k]);
    expect(b.ai.aggroRange).toBe(a.ai.aggroRange);
    b.parts.forEach((p, i) => {
      const q = a.parts[i]!;
      p.shapes.forEach((s, j) => {
        const t = q.shapes[j]!;
        close(s.r, t.r * S, `${p.id}.r`);
        s.a.forEach((v, k) => close(v, t.a[k]! * S, `${p.id}.a`));
        s.b?.forEach((v, k) => close(v, t.b![k]! * S, `${p.id}.b`));
      });
      p.sever?.shapesAfter.forEach((s, j) => close(s.r, q.sever!.shapesAfter[j]!.r * S, `${p.id}.sever.r`));
      expect(p.hitzone).toEqual(q.hitzone);
      expect(p.breakDurability).toBe(q.breakDurability);
    });
    b.ai.choices.forEach((c, i) => {
      const d = a.ai.choices[i]!;
      close(c.minDist, d.minDist * S, `${c.actionId}.minDist`);
      close(c.maxDist, d.maxDist * S, `${c.actionId}.maxDist`);
      if (d.clearAhead !== undefined) close(c.clearAhead!, d.clearAhead * S, `${c.actionId}.clearAhead`);
      expect(c.weight).toBe(d.weight);
    });
  });

  it('追従の表（cm の整数）は、倍率を掛けて丸めた値', () => {
    const a = base.monsters.get(G)!.follow!, b = scaled.monsters.get(G)!.follow!;
    expect([...b.actions.keys()]).toEqual([...a.actions.keys()]);
    let n = 0;
    for (const [id, grid] of a.actions) {
      grid.forEach((row, i) => row.forEach((arr, j) => {
        const got = b.actions.get(id)![i]![j];
        if (!arr) return expect(got).toBeNull();
        for (let k = 0; k < arr.length; k++) {
          expect(got![k], `${id}[${i}][${j}][${k}]`).toBe(Math.round(arr[k]! * S));
          n++;
        }
      }));
    }
    expect(n).toBeGreaterThan(1000);
  });

  it('その種の技: 進む距離・判定の軌道（握り・太さ・長さ）・岩を打ち上げる所と弧の高さに倍率が掛かる。時間・向き・ダメージ・落ちる岩の散らばりと太さは変わらない', () => {
    const acts = own(scaled, G);
    expect(acts.length).toBe(27);
    let curves = 0, tracks = 0, hazards = 0;
    for (const b of acts) {
      const a = base.actions.get(b.actionId)!;
      expect(b.durationTicks).toBe(a.durationTicks);
      expect(b.phases).toEqual(a.phases);
      expect(b.hitWindows.map((h) => [h.from, h.to, h.baseDamage, h.reaction])).toEqual(a.hitWindows.map((h) => [h.from, h.to, h.baseDamage, h.reaction]));
      expect(b.opening).toEqual(a.opening);
      if (a.rootMotion.curveId) {
        const ca = base.curves.get(a.rootMotion.curveId)!, cb = scaled.curves.get(b.rootMotion.curveId!)!;
        cb.keys.forEach(([t, d], i) => {
          expect(t).toBe(ca.keys[i]![0]);
          close(d, ca.keys[i]![1] * S, `${cb.id}[${i}]`);
        });
        curves++;
      }
      for (const [ta, tb] of [[a.weaponTrack, b.weaponTrack], ...a.hitWindows.map((h, i) => [h.shapeTrack, b.hitWindows[i]!.shapeTrack])] as const) {
        if (!ta) continue;
        const x = base.tracks.get(ta)!, y = scaled.tracks.get(tb!)!;
        close(y.radius, x.radius * S, `${y.id}.radius`);
        close(y.from, x.from * S, `${y.id}.from`);
        close(y.to, x.to * S, `${y.id}.to`);
        y.keys.forEach((k, i) => {
          expect(k.t).toBe(x.keys[i]!.t);
          expect(k.dir).toEqual(x.keys[i]!.dir);
          k.grip.forEach((v, j) => close(v, x.keys[i]!.grip[j]! * S, `${y.id}.grip`));
        });
        tracks++;
      }
      (b.hazards ?? []).forEach((h, i) => {
        const z = a.hazards![i]!;
        expect(h.spread).toBe(z.spread);
        expect(h.radius).toBe(z.radius);
        close(h.peak!, (z.peak ?? 6) * S, 'hazard.peak');
        h.origin?.forEach((v, j) => close(v, z.origin![j]! * S, 'hazard.origin'));
        expect([h.tick, h.count, h.warnTicks, h.activeTicks, h.baseDamage]).toEqual([z.tick, z.count, z.warnTicks, z.activeTicks, z.baseDamage]);
        hazards++;
      });
    }
    expect(curves).toBe(5);
    expect(tracks).toBeGreaterThanOrEqual(19);
    expect(hazards).toBe(3);
  });

  it('ほかの種と、狩人・武器の技の値は変わらない（リムゲイルの技と分け合うスパインゲイルの軌道・曲線も、変わらない）', () => {
    for (const id of ['monster.spinegale', 'monster.frostald', 'monster.venolka', 'monster.borgam', 'monster.delvas', 'monster.alvoda', 'monster.gravants', 'monster.training_dummy']) {
      const a = base.monsters.get(id)!, b = scaled.monsters.get(id)!;
      expect(b.bodyRadius, id).toBe(a.bodyRadius);
      expect(b.parts.map((p) => p.shapes), id).toEqual(a.parts.map((p) => p.shapes));
    }
    for (const a of base.actions.values()) {
      if (a.actionId.startsWith(`${G}.`) || a.actionId.startsWith('monster.rimegale.') || a.actionId.startsWith('monster.galdros_juv.') || a.actionId.startsWith('monster.spinegale_juv.')) continue;
      const b = scaled.actions.get(a.actionId)!;
      if (a.rootMotion.curveId) expect(scaled.curves.get(b.rootMotion.curveId!)!.keys, a.actionId).toEqual(base.curves.get(a.rootMotion.curveId)!.keys);
      for (const h of a.hitWindows) expect(scaled.tracks.get(h.shapeTrack), a.actionId).toEqual(base.tracks.get(h.shapeTrack));
    }
  });

  it('移動曲線・判定の軌道を、ほかの種や狩人の技と分け合っていれば、写しを作って付け替える（分け合った物は変えない）', () => {
    const curve: CurveDef = { id: 'shared_curve', keys: [[0, 0], [10, 2]] };
    const track: ShapeTrackDef = { id: 'shared_track', radius: 0.5, from: 0, to: 1, keys: [{ t: 0, grip: [0, 1, 2], dir: [0, 0, 1] }] };
    const act = (id: string): ActionDef => ({ actionId: id, rootMotion: { mode: 'controller', curveId: 'shared_curve' }, hitWindows: [{ shapeTrack: 'shared_track' }], weaponTrack: 'shared_track' } as unknown as ActionDef);
    const mon = (id: string, scale?: number): MonsterDef => ({ id, scale, bodyRadius: 1, parts: [], ai: { choices: [] } } as unknown as MonsterDef);
    const c = {
      monsters: new Map([['m.big', mon('m.big', 2)], ['m.small', mon('m.small')]]),
      actions: new Map([['m.big.hit', act('m.big.hit')], ['m.small.hit', act('m.small.hit')]]),
      curves: new Map([['shared_curve', curve]]),
      tracks: new Map([['shared_track', track]]),
    } as unknown as Content;
    applyMonsterScales(c);
    const big = c.actions.get('m.big.hit')!, small = c.actions.get('m.small.hit')!;
    expect(small.rootMotion.curveId).toBe('shared_curve');
    expect(c.curves.get('shared_curve')!.keys).toEqual([[0, 0], [10, 2]]);
    expect(big.rootMotion.curveId).toBe('shared_curve@m.big');
    expect(c.curves.get('shared_curve@m.big')!.keys).toEqual([[0, 0], [10, 4]]);
    expect(small.hitWindows[0]!.shapeTrack).toBe('shared_track');
    expect(big.hitWindows[0]!.shapeTrack).toBe('shared_track@m.big');
    expect(big.weaponTrack).toBe('shared_track@m.big');
    expect(c.tracks.get('shared_track')!.keys[0]!.grip).toEqual([0, 1, 2]);
    expect(c.tracks.get('shared_track@m.big')!.keys[0]!.grip).toEqual([0, 2, 4]);
    expect(c.monsters.get('m.big')!.bodyRadius).toBe(2);
  });
});

describe('種の大きさの倍率（戦い）', () => {
  it('罠: 大きな体は、体の中心が罠から遠くても踏む（届く分 0.9m に倍率を掛ける。罠の大きさ 1.5m は変えない）', () => {
    const caught = (c: Content, d: number): boolean => {
      const sim = new Simulation(c, baseOptions({ questId: 'quest.basin.003' }));
      const m = sim.monsters[0]!;
      m.aiEnabled = false;
      m.pos = { x: 0, y: 0, z: 10 };
      m.prevPos = { ...m.pos };
      sim.player.pos = { x: 0, y: 0, z: -20 };
      sim.player.prevPos = { ...sim.player.pos };
      sim.traps.push({ id: 900, x: 0, z: 10 - d, radius: 1.5, holdTicks: 540, arm: 0, life: 9999, state: 'armed', target: null });
      run(sim, 1);
      return m.trapTicks > 0;
    };
    // 倍率 1 の体: 1.5 + 0.9 = 2.4m まで。大きな体: 1.5 + 0.9 × 1.4655 = 2.82m まで
    expect(caught(base, 2.3)).toBe(true);
    expect(caught(base, 2.6)).toBe(false);
    expect(caught(scaled, 2.6)).toBe(true);
    expect(caught(scaled, 2.9)).toBe(false);
  });
});

describe('種の大きさの倍率（描画）', () => {
  /** rig の骨のワールドの位置 */
  const bonesOf = (rig: GaldrosRig): Bone[] => (rig as unknown as { bones: Bone[] }).bones;
  const world = (rig: GaldrosRig): Vector3[] => bonesOf(rig).map((b) => b.getWorldPosition(new Vector3()));

  it('入れ物の中の体は、倍率 1 の体を倍率だけ大きくした姿（歩く・技・狩人を見る・命中ののけぞり・足音の位置）', () => {
    const mk = (c: Content): MonsterState => {
      const m = createMonster(c.monsters.get(G)!, { x: 0, z: 0, yaw: 0 }, 'g');
      m.aware = true;
      return m;
    };
    const ma = mk(base), mb = mk(scaled);
    const ids = ma.def.parts.map((p) => p.id);
    const A = new GaldrosRig(ids), B = new GaldrosRig(ids);
    const holder = mountMonsterRig(B, S);
    expect(holder).not.toBe(B.root);
    expect(holder.scale.x).toBeCloseTo(S, 9);
    const fa: number[][] = [], fb: number[][] = [];
    const fx = (out: number[][]): MonsterRigCtx['fx'] => ({ footfall: (x, y, z) => out.push([x, y, z]), puff: (x, y, z) => out.push([x, y, z]) });
    // 狩人（ワールド）: B には S 倍の位置。A には、胸の高さ（足元 + 1.1m。狩人の大きさは変わらない）が B と同じ所になる位置
    const hunterB = { x: 3 * S, y: 0, z: 9 * S };
    const hunterA = { x: 3, y: 1.1 / S - 1.1, z: 9 };
    const steps: { action: string | null; ticks: number; walk: number }[] = [
      { action: null, ticks: 50, walk: 1.2 }, // 歩く（体の単位で 1.2m/s）
      { action: `${G}.slam_l`, ticks: 120, walk: 0 }, // 前脚叩き（判定の軌道の握りを読む）
      { action: `${G}.tail_sweep`, ticks: 110, walk: 0 },
      { action: `${G}.charge`, ticks: 100, walk: 0 }, // 突進（体が速く動く。駆け足）
    ];
    let px = 0, pz = 0, t = 0;
    let worst = 0;
    for (const st of steps) {
      ma.action = st.action ? newRun(base.actions.get(st.action)!, 1, 0) : null;
      mb.action = st.action ? newRun(scaled.actions.get(st.action)!, 1, 0) : null;
      for (let k = 0; k < st.ticks; k++) {
        t++;
        for (const m of [ma, mb]) if (m.action) {
          m.action.tick = k;
          m.action.advanced = false;
        }
        // 技で進む距離（体の単位）: 突進は前へ
        pz += st.walk / 60 + (st.action?.endsWith('charge') ? 0.12 : 0);
        px += st.action === null ? 0.004 : 0;
        A.root.position.set(px, 0, pz);
        placeMonsterRig(B, S, px * S, 0, pz * S);
        expect(B.root.position.z).toBeCloseTo(pz, 9);
        A.update(ma, { alpha: 1, dt: 1 / 60, time: t / 60, content: base, lookAt: hunterA, fx: fx(fa) });
        B.update(mb, { alpha: 1, dt: 1 / 60, time: t / 60, content: scaled, lookAt: hunterB, fx: fx(fb) });
        if (k === 30 && st.action === `${G}.tail_sweep`) {
          A.hitReact(0, px + 1, pz + 2, 1);
          B.hitReact(0, (px + 1) * S, (pz + 2) * S, 1);
        }
        holder.updateMatrixWorld(true);
        A.root.updateMatrixWorld(true);
        const wa = world(A), wb = world(B);
        wa.forEach((p, i) => { worst = Math.max(worst, p.clone().multiplyScalar(S).distanceTo(wb[i]!)); });
      }
    }
    // 骨の位置は、A の S 倍（浮動小数の誤差だけ）
    expect(worst).toBeLessThan(1e-4);
    // 足音・土ぼこりの位置（ワールド）も S 倍
    expect(fa.length).toBeGreaterThan(8);
    expect(fb.length).toBe(fa.length);
    fa.forEach((p, i) => p.forEach((v, j) => expect(Math.abs(fb[i]![j]! - v * S)).toBeLessThan(1e-4)));
  });

  it('落ちた尾は、倍率だけ大きく置く。倍率 1 なら入れ物を作らない', () => {
    const ids = base.monsters.get(G)!.parts.map((p) => p.id);
    const one = new GaldrosRig(ids);
    expect(mountMonsterRig(one, 1)).toBe(one.root);
    const big = new GaldrosRig(ids);
    mountMonsterRig(big, S);
    big.placeSevered(4, 0.5, -2, 1);
    const drop = big.extras[0]!;
    expect(drop.scale.x).toBeCloseTo(S, 9);
    expect([drop.position.x, drop.position.y, drop.position.z]).toEqual([4, 0.5, -2]);
  });
});
