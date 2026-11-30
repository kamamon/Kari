// ヴェノルカの Hi3D の体（docs/spec.md の 39.8、D-214）: 道具の出力が、これまでの体と同じ骨・動きを持つこと。
import { createHash } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import { venolkaModelPath } from '../src/render/venolkaRig';

const ROOT = resolve(__dirname, '..');
const M = (f: string) => resolve(ROOT, 'public/assets/models/monsters', f);

interface Doc {
  nodes: { name?: string; mesh?: number; skin?: number }[];
  skins: { joints: number[]; inverseBindMatrices: number }[];
  meshes: { primitives: { attributes: Record<string, number>; indices: number; material: number }[] }[];
  accessors: { bufferView: number; byteOffset?: number; componentType: number; count: number; type: string; min?: number[]; max?: number[]; normalized?: boolean }[];
  bufferViews: { byteOffset?: number; byteLength: number }[];
  animations: { name: string; channels: { target: { node: number; path: string } }[] }[];
  materials: { name: string; doubleSided?: boolean }[];
}

function readGlb(path: string): { doc: Doc; bin: Buffer } {
  const raw = readFileSync(path);
  const n = raw.readUInt32LE(12);
  const doc = JSON.parse(raw.subarray(20, 20 + n).toString('utf8')) as Doc;
  const o = 20 + n;
  return { doc, bin: raw.subarray(o + 8, o + 8 + raw.readUInt32LE(o)) };
}

function view(g: { doc: Doc; bin: Buffer }, i: number): Buffer {
  const a = g.doc.accessors[i]!;
  const v = g.doc.bufferViews[a.bufferView]!;
  const o = (v.byteOffset ?? 0) + (a.byteOffset ?? 0);
  return g.bin.subarray(o, o + v.byteLength - (a.byteOffset ?? 0));
}

const jointNames = (d: Doc) => d.skins[0]!.joints.map((j) => d.nodes[j]!.name);

describe('ヴェノルカの Hi3D の体', () => {
  const classic = readGlb(M('venolka_game.glb'));
  const g = readGlb(M('venolka_hi3d.glb'));

  it('元のモデル（減らしたもの）が、道具の照合するハッシュと同じ', () => {
    const src = readFileSync(resolve(ROOT, 'art-source/monster/venolka/hi3d/venolka_hi3d_review.glb'));
    const tool = readFileSync(resolve(ROOT, 'tools/venolka/hi3d_build.py'), 'utf8');
    expect(tool).toContain(createHash('sha256').update(src).digest('hex'));
  });

  it('骨 111 本と 56 の動きが、これまでの体と同じ並び・名前・行き先・逆バインド・キー', () => {
    expect(existsSync(M('venolka_hi3d.glb'))).toBe(true);
    expect(jointNames(g.doc)).toHaveLength(111);
    expect(jointNames(g.doc)).toEqual(jointNames(classic.doc));
    expect(g.doc.animations.map((a) => a.name)).toEqual(classic.doc.animations.map((a) => a.name));
    for (const [k, a] of g.doc.animations.entries()) {
      expect(a.channels.map((c) => [g.doc.nodes[c.target.node]!.name, c.target.path]))
        .toEqual(classic.doc.animations[k]!.channels.map((c) => [classic.doc.nodes[c.target.node]!.name, c.target.path]));
    }
    expect(view(g, g.doc.skins[0]!.inverseBindMatrices).equals(view(classic, classic.doc.skins[0]!.inverseBindMatrices))).toBe(true);
  });

  it('体: 24 万三角形・材質 1 つ（両面）・大きさは、これまでの体の骨に収まる・重みの合計 255', () => {
    expect(g.doc.meshes).toHaveLength(1);
    const [body] = g.doc.meshes[0]!.primitives;
    expect(g.doc.meshes[0]!.primitives).toHaveLength(1);
    expect(g.doc.accessors[body!.indices]!.count / 3).toBe(240_000);
    expect(g.doc.materials.map((m) => m.name)).toEqual(['venolka_hi3d']);
    expect(g.doc.materials[0]!.doubleSided).toBe(true);
    const pos = g.doc.accessors[body!.attributes.POSITION!]!;
    // 口先は、これまでの体の口先（+3.68m）の少し後ろ。尾の先は同じ所（−6.78m）。足は地面。全幅はこれまでの翼（±5.03m）の内
    expect(pos.max![2]).toBeGreaterThan(3.3);
    expect(pos.max![2]).toBeLessThan(3.75);
    expect(pos.min![2]).toBeGreaterThan(-7.0);
    expect(pos.min![2]).toBeLessThan(-6.0);
    expect(pos.min![1]).toBeGreaterThan(-0.3);
    expect(pos.max![1]).toBeLessThan(4.8);
    expect(Math.max(-pos.min![0], pos.max![0])).toBeLessThan(5.3);
    const w = view(g, body!.attributes.WEIGHTS_0!);
    const j = view(g, body!.attributes.JOINTS_0!);
    for (let i = 0; i < pos.count * 4; i += 4 * 97) {
      expect(w[i]! + w[i + 1]! + w[i + 2]! + w[i + 3]!).toBe(255);
      for (let k = 0; k < 4; k++) expect(j[i + k]!).toBeLessThan(111);
    }
  });

  it('壊れる所の骨（毒嚢・冠羽・尾扇）と、あごに、重みが付いている', () => {
    const [body] = g.doc.meshes[0]!.primitives;
    const w = view(g, body!.attributes.WEIGHTS_0!);
    const j = view(g, body!.attributes.JOINTS_0!);
    const names = jointNames(g.doc);
    const sum = new Map<string, number>();
    for (let i = 0; i < w.length; i++) sum.set(names[j[i]!]!, (sum.get(names[j[i]!]!) ?? 0) + w[i]! / 255);
    for (const n of ['sac_l', 'sac_r', 'crest_1_l', 'crest_1_r', 'tail_fan_1_l', 'tail_fan_3_r', 'jaw', 'wing_digit1_b_l', 'wing_digit1_b_r', 'tail_12']) {
      expect(sum.get(n) ?? 0, n).toBeGreaterThan(100);
    }
  });

  it('どの体を読むか（通常 = Hi3D。これまでの体も選べる）', () => {
    expect(venolkaModelPath('')).toBe('assets/models/monsters/venolka_hi3d.glb');
    expect(venolkaModelPath('?venolkaQuality=game')).toBe('assets/models/monsters/venolka_hi3d.glb');
    expect(venolkaModelPath('?venolka=classic')).toBe('assets/models/monsters/venolka_hd/venolka.gltf');
    expect(venolkaModelPath('?venolka=classic&venolkaQuality=game')).toBe('assets/models/monsters/venolka_game.glb');
  });
});
