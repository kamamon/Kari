// 狩りの通し（v0.85.0。D-186。docs/spec.md の 33.11）: 足した 4 系統で、初級のガルドロスの依頼を、始めから終わりまで遊ぶ。
// 利用者の指示（2026-11-29）「まだのこと」の「銃槍は、大型との狩りを通しては試していません」。決まった手順で動く狩人（tests/huntBot.ts）が遊ぶ。
// v0.98.0（D-207）: ガルドロスの体を 1.4655 倍にした（MonsterDef.scale）。この検査は武器の 4 系統を確かめるもので、相手は、倍率 1 の大きさのガルドロス
// （読み込みの unscaled。v0.97.0 までと同じ相手）。大きくした体との狩りは、下の「体を大きくしたガルドロス」と docs/spec.md の 39.6（この狩人は、響笛・重弩で多く被弾する）
import { beforeAll, describe, expect, it } from 'vitest';
import type { Content } from '../src/data/schemas';
import { loadContent } from './helpers';
import { hunt, type HuntLog } from './huntBot';

const FAMILIES = ['gunlance', 'hunting_horn', 'light_bowgun', 'heavy_bowgun'] as const;
let content: Content, game: Content;
const logs = {} as Record<(typeof FAMILIES)[number], HuntLog>;

beforeAll(async () => {
  content = await loadContent({ unscaled: true });
  game = await loadContent();
  for (const f of FAMILIES) logs[f] = hunt(content, f);
}, 120000);

describe('狩りの通し: 足した 4 系統の最初の武器で、初級のガルドロス（体力 1800）を狩り切る', () => {
  it('4 系統とも、制限時間（15 分）の内に討伐して、依頼が達成になる。力尽きるのは 1 度まで', () => {
    for (const f of FAMILIES) {
      const l = logs[f];
      expect([l.phase, l.reason], f).toEqual(['success', 'slay']);
      expect(l.monsterHp, f).toBe(0);
      expect(l.damage, f).toBeGreaterThanOrEqual(l.monsterMaxHp);
      expect(l.faints, f).toBeLessThanOrEqual(1);
      expect(l.ticks, f).toBeLessThan(54000);
      // 一方的ではない: 何度も被弾して、回復液を飲んでいる
      expect(l.hurt, f).toBeGreaterThan(5);
      expect(l.healed, f).toBeGreaterThan(0);
    }
    expect(logs.gunlance.monsterMaxHp).toBe(1800);
  });

  it('銃槍: 突き 3 段・砲撃・斬り上げ・上方砲撃・装填・大砲撃を、狩りの中で何度も使い、大盾で受ける。3 分ほどで狩り切る', () => {
    const l = logs.gunlance, n = l.started;
    for (const k of ['thrust', 'thrust2', 'thrust3', 'uppercut', 'shell_up', 'shell', 'reload']) expect(n[k] ?? 0, k).toBeGreaterThanOrEqual(3);
    expect(n.wyvern_fire ?? 0).toBeGreaterThanOrEqual(1);
    expect(l.guarded).toBeGreaterThan(10);
    expect(l.ticks).toBeLessThan(60 * 60 * 5);
    // 終わった時、砲弾は 0〜3、冷却は 0 以上（負や、込めすぎにならない）
    const x = l.extra as { loaded: number; cooldown: number };
    expect(x.loaded >= 0 && x.loaded <= 3 && x.cooldown >= 0).toBe(true);
  });

  it('響笛: 始めに攻撃の旋律を吹いてから、ぶん回し 2 つと叩きつけで狩り切る', () => {
    const n = logs.hunting_horn.started;
    expect([n.recital_enter, n.play_note1, n.play_note2, n.play_note3, n.recital_exit]).toEqual([1, 1, 1, 1, 1]);
    for (const k of ['swing_left', 'swing_right', 'slam']) expect(n[k] ?? 0, k).toBeGreaterThanOrEqual(10);
    expect(logs.hunting_horn.ticks).toBeLessThan(60 * 60 * 5);
  });

  it('軽弩: 通常弾（限りが無い）の射撃と速射、装填を繰り返して狩り切る。貫通弾・散弾の予備は減らない', () => {
    const l = logs.light_bowgun, n = l.started;
    expect(n.fire ?? 0).toBeGreaterThan(40);
    expect(n.rapid_fire ?? 0).toBeGreaterThan(20);
    expect(n.reload ?? 0).toBeGreaterThan(10);
    // 通常弾は 6 発ずつ込める。射った数は、最初から持つ 66 発（v0.80.0 の決まり）を超えている = 限りがあれば、狩り切れなかった
    expect((n.fire ?? 0) + (n.rapid_fire ?? 0)).toBeGreaterThan(66);
    expect((l.extra as { reserve: number[] }).reserve).toEqual([0, 30, 24]);
  });

  it('重弩: 射撃と、据え構えからの射撃で狩り切る。向きを入れた回避は前転', () => {
    const n = logs.heavy_bowgun.started;
    expect(n.fire ?? 0).toBeGreaterThan(15);
    expect(n.charge_stance ?? 0).toBeGreaterThan(5);
    expect(n.fire_braced ?? 0).toBeGreaterThan(5);
    expect(n.roll ?? 0).toBeGreaterThan(5);
    expect(n.dodge ?? 0).toBe(0);
  });

  it('同じ種（seed）なら、同じ狩りになる。別の種でも狩り切れる', () => {
    expect(hunt(content, 'gunlance')).toEqual(logs.gunlance);
    for (const f of FAMILIES) {
      const l = hunt(content, f, { seed: 3 });
      expect([f, l.phase, l.reason]).toEqual([f, 'success', 'slay']);
    }
  }, 120000);

  it('体を大きくしたガルドロス（v0.98.0。ゲームの大きさ）: 銃槍の狩人は、力尽きずに、制限時間の内に狩り切る（2 つの種）', () => {
    expect(game.monsters.get('monster.galdros')!.scale).toBeCloseTo(1.4655, 4);
    for (const seed of [7, 3]) {
      const l = hunt(game, 'gunlance', { seed });
      expect([seed, l.phase, l.reason, l.faints]).toEqual([seed, 'success', 'slay', 0]);
      expect(l.ticks).toBeLessThan(60 * 60 * 5);
    }
  }, 120000);

  it('最初の防具のままでは、この狩人（上手ではない）は狩り切れない（3 度力尽きる）。検査の防具は、段の道のいちばん上', () => {
    const l = hunt(content, 'gunlance', { armorTier: '001' });
    expect([l.phase, l.reason, l.faints]).toEqual(['failed', 'faints', 3]);
    // それでも、体力の 8 割は削っている（武器が弱いのではなく、避けられない）
    expect(l.damage).toBeGreaterThan(l.monsterMaxHp * 0.8);
  });
});
