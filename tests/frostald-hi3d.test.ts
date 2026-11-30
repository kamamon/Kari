// フロストアルドの Hi3D の体（v0.99.0。docs/spec.md の 39.7、D-208）: 道具の出力が、これまでの体と同じ骨・動きを持つこと。
import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import { frostaldModelPath } from '../src/render/frostaldRig';

const ROOT = resolve(__dirname, '..');
const M = (f: string) => resolve(ROOT, 'public/assets/models/monsters', f);

interface Doc {
  nodes: { name?: string; mesh?: number; skin?: number }[];
  skins: { joints: number[]; inverseBindMatrices: number }[];
  meshes: { primitives: { attributes: Record<string, number>; indices: number; material: number }[] }[];
  accessors: { bufferView: number; byteOffset?: number; componentType: number; count: number; type: string; min?: number[]; max?: number[]; normalized?: boolean }[];
  bufferViews: { byteOffset?: number; byteLength: number }[];
  animations: { name: string; channels: { target: { node: number; path: string } }[] }[];
  materials: { name: string }[];
  extras?: Record<string, unknown>;
}

function readGlb(path: string): { doc: Doc; bin: Buffer } {
  const raw = readFileSync(path);
  const n = raw.readUInt32LE(12);
  const doc = JSON.parse(raw.subarray(20, 20 + n).toString('utf8')) as Doc;
  const o = 20 + n;
  return { doc, bin: raw.subarray(o + 8, o + 8 + raw.readUInt32LE(o)) };
}

function u8(g: { doc: Doc; bin: Buffer }, i: number): Uint8Array {
  const a = g.doc.accessors[i]!;
  const v = g.doc.bufferViews[a.bufferView]!;
  return new Uint8Array(g.bin.buffer, g.bin.byteOffset + (v.byteOffset ?? 0) + (a.byteOffset ?? 0), a.count * 4);
}

const jointNames = (d: Doc) => d.skins[0]!.joints.map((j) => d.nodes[j]!.name);

describe('フロストアルドの Hi3D の体', () => {
  const classic = readGlb(M('frostald_game.glb'));
  for (const [file, tris] of [['frostald_hi3d.glb', 2_000_000], ['frostald_hi3d_game.glb', 400_000]] as const) {
    it(`${file}: 骨 79 本と 56 の動きが、これまでの体と同じ並び・名前`, () => {
      expect(existsSync(M(file))).toBe(true);
      const g = readGlb(M(file));
      expect(jointNames(g.doc)).toEqual(jointNames(classic.doc));
      expect(g.doc.animations.map((a) => a.name)).toEqual(classic.doc.animations.map((a) => a.name));
      // 動きの行き先の節も同じ（節の並びを写している）
      for (const [k, a] of g.doc.animations.entries()) {
        expect(a.channels.map((c) => [g.doc.nodes[c.target.node]!.name, c.target.path]))
          .toEqual(classic.doc.animations[k]!.channels.map((c) => [classic.doc.nodes[c.target.node]!.name, c.target.path]));
      }
    });
    it(`${file}: 体の三角形の数・大きさ・重み`, () => {
      const g = readGlb(M(file));
      const [body, mouth] = g.doc.meshes[0]!.primitives;
      expect(g.doc.accessors[body!.indices]!.count / 3).toBe(tris);
      expect(g.doc.materials.map((m) => m.name)).toEqual(['frostald_hi3d', 'frostald_mouth']);
      expect(mouth).toBeDefined();
      const pos = g.doc.accessors[body!.attributes.POSITION!]!;
      // 全長は、これまでの体と同じ（口先 +3.17m）。足は地面（0）。背の棘の先は 3m 未満
      expect(pos.max![2]).toBeCloseTo(3.17, 2);
      expect(pos.min![1]).toBeGreaterThan(-0.05);
      expect(pos.max![1]).toBeLessThan(3.0);
      // 重みは、どの頂点も合計 255（4 つ）。骨の番号は 79 未満
      const w = u8(g, body!.attributes.WEIGHTS_0!);
      const j = u8(g, body!.attributes.JOINTS_0!);
      for (let i = 0; i < w.length; i += 4 * 97) {
        expect(w[i]! + w[i + 1]! + w[i + 2]! + w[i + 3]!).toBe(255);
        for (let k = 0; k < 4; k++) expect(j[i + k]!).toBeLessThan(79);
      }
    });
  }
  it('どの体を読むか（通常 = Hi3D の高密度版。軽い版・これまでの体も選べる）', () => {
    expect(frostaldModelPath('')).toBe('assets/models/monsters/frostald_hi3d.glb');
    expect(frostaldModelPath('?frostaldQuality=game')).toBe('assets/models/monsters/frostald_hi3d_game.glb');
    expect(frostaldModelPath('?frostald=classic')).toBe('assets/models/monsters/frostald_hd/frostald.gltf');
    expect(frostaldModelPath('?frostald=classic&frostaldQuality=game')).toBe('assets/models/monsters/frostald_game.glb');
  });
});
