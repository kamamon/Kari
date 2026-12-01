// 石鎧獣グラバンツ（v0.106.0。docs/spec.md の 43 章、D-215）: Hi3D の体の GLB（npm run gravants:build の出力）と、戦闘データ・依頼・装備。
import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { beforeAll, describe, expect, it } from 'vitest';
import type { Content } from '../src/data/schemas';
import { gravantsModelPath } from '../src/render/gravantsRig';
import { loadContent } from './helpers';

const ROOT = resolve(__dirname, '..');
const M = (f: string) => resolve(ROOT, 'public/assets/models/monsters', f);

interface Doc {
  nodes: { name?: string; mesh?: number; skin?: number }[];
  skins: { joints: number[] }[];
  meshes: { primitives: { attributes: Record<string, number>; indices: number; material: number }[] }[];
  accessors: { bufferView: number; byteOffset?: number; count: number; min?: number[]; max?: number[] }[];
  bufferViews: { byteOffset?: number; byteLength: number }[];
  animations: { name: string; extras?: { durationTicks?: number } }[];
  materials: { name: string }[];
}

function readGlb(path: string): { doc: Doc; bin: Buffer } {
  const raw = readFileSync(path);
  const n = raw.readUInt32LE(12);
  const doc = JSON.parse(raw.subarray(20, 20 + n).toString('utf8')) as Doc;
  const o = 20 + n;
  return { doc, bin: raw.subarray(o + 8, o + 8 + raw.readUInt32LE(o)) };
}

let content: Content;
beforeAll(async () => { content = await loadContent(); });

describe('石鎧獣グラバンツの体（Hi3D）', () => {
  it('読む道: 通常は 50 万三角形、gravantsQuality=game で 20 万三角形', () => {
    expect(gravantsModelPath('')).toBe('assets/models/monsters/gravants_hi3d.glb');
    expect(gravantsModelPath('?gravantsQuality=game')).toBe('assets/models/monsters/gravants_hi3d_game.glb');
  });
  for (const [file, tris] of [['gravants_hi3d.glb', 500_000], ['gravants_hi3d_game.glb', 200_000]] as const) {
    it(`${file}: 骨 44・動き 27（技データの clip が全部あり、長さが同じ）・三角形・大きさ・重み・角の材質`, () => {
      expect(existsSync(M(file))).toBe(true);
      const g = readGlb(M(file));
      expect(g.doc.skins[0]!.joints).toHaveLength(44);
      const clips = new Map(g.doc.animations.map((a) => [a.name, a.extras?.durationTicks]));
      expect(clips.size).toBe(27);
      for (const a of content.actions.values()) {
        if (!a.actionId.startsWith('monster.gravants.')) continue;
        expect(clips.get(a.clip), a.actionId).toBe(a.durationTicks);
      }
      for (const n of ['gv_idle', 'gv_walk', 'gv_run', 'gv_limp', 'gv_death', 'gv_capture', 'gv_topple', 'gv_flinch_body', 'gv_stun', 'gv_sleep', 'gv_trap', 'gv_paralysis']) expect(clips.has(n), n).toBe(true);
      expect(g.doc.materials.map((m) => m.name)).toEqual(['body', 'horn']);
      const prims = g.doc.meshes[0]!.primitives;
      const count = prims.reduce((s, p) => s + g.doc.accessors[p.indices]!.count / 3, 0);
      expect(count).toBe(tris);
      // 角の面は、全体の 2〜6%（角の骨だけに付いた面）
      const horn = g.doc.accessors[prims[1]!.indices]!.count / 3;
      expect(horn / tris).toBeGreaterThan(0.02);
      expect(horn / tris).toBeLessThan(0.06);
      // 全長 7.5m（前後の中心が原点）・足は地面・角の先 約 4.8m
      const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
      for (const p of prims) {
        const a = g.doc.accessors[p.attributes.POSITION!]!;
        for (let k = 0; k < 3; k++) { lo[k] = Math.min(lo[k]!, a.min![k]!); hi[k] = Math.max(hi[k]!, a.max![k]!); }
      }
      expect(hi[2]! - lo[2]!).toBeCloseTo(7.5, 2);
      expect(lo[1]).toBeGreaterThan(-0.02);
      expect(hi[1]).toBeGreaterThan(4.5);
      expect(hi[1]).toBeLessThan(5);
      // 重みの合計は 255（正規化した 8 bit）
      for (const p of prims) {
        const a = g.doc.accessors[p.attributes.WEIGHTS_0!]!;
        const v = g.doc.bufferViews[a.bufferView]!;
        const w = new Uint8Array(g.bin.buffer, g.bin.byteOffset + (v.byteOffset ?? 0) + (a.byteOffset ?? 0), a.count * 4);
        for (let i = 0; i < a.count; i += 97) expect(w[i * 4]! + w[i * 4 + 1]! + w[i * 4 + 2]! + w[i * 4 + 3]!).toBe(255);
      }
    });
  }
});

describe('石鎧獣グラバンツのデータ', () => {
  it('技 9（攻撃）と向き直り 4・咆哮。攻撃には後隙の反撃の区間。弱点は氷と水。名前は「石鎧獣 グラバンツ」', () => {
    const d = content.monsters.get('monster.gravants')!;
    expect(d.name).toBe('石鎧獣 グラバンツ');
    expect(d.weak).toEqual(['ice', 'water']);
    expect(d.ai.choices).toHaveLength(9);
    for (const c of d.ai.choices) expect(content.actions.get(c.actionId)!.opening, c.actionId).toBeTruthy();
    expect(d.parts.map((p) => p.id)).toEqual(['head', 'horn', 'back', 'fore_l', 'fore_r', 'hind', 'body']);
  });
  it('依頼は初級〜上級の 3 つ（風礫盆地）。初級は ★3（ボルガムの緊急の後。v0.118.0）', () => {
    const qs = [1, 2, 3].map((r) => content.quests.get(`quest.gravants.r${r}`)!);
    expect(qs.map((q) => [q.rankId, q.fieldId])).toEqual([['rank.1', 'field.basin'], ['rank.2', 'field.basin'], ['rank.3', 'field.basin']]);
    expect(qs[0]!.requires).toEqual(['quest.borgam.r1']);
  });
  it('系列の装備: 武器 33（無属性）・防具 15・作る 16', () => {
    const w = [...content.weapons.values()].filter((x) => x.series === 'series.gravants');
    const a = [...content.armor.values()].filter((x) => x.series === 'series.gravants');
    expect([w.length, a.length]).toEqual([33, 15]);
    expect(w.every((x) => !x.element || x.element.type === 'none')).toBe(true);
  });
});
