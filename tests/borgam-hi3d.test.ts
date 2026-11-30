// ボルガムの体の形（利用者が Hi3D で作ったモデル Hi3D-5。v0.104.0。docs/spec.md の 42 章、D-213）の決まり。
//   - 作った GLB（npm run borgam:build。pretest で走る）が、これまでの体（ChatGPT の V2）と同じ骨 92 本・同じ並び・同じ 49 の動きを持つ
//     （骨・動き・技・当たり判定・追従の表は、これまでのまま。描画だけの変更）
//   - 重み・結晶の値（_CRYSTAL）・あご・大きさ（図鑑の全長 8.3m。当たりの形と重なる）
//   - 元のモデル（art-source）のハッシュ
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { beforeAll, describe, expect, it } from 'vitest';
import type { Content } from '../src/data/schemas';
import { BORGAM_HI3D_MODEL, BORGAM_MODEL, borgamBody } from '../src/render/borgamRig';
import { loadContent } from './helpers';

const ROOT = resolve(__dirname, '..');
const SOURCE = resolve(ROOT, 'art-source/monster/borgam/hi3d/borgam_hi3d_review.glb');
const SOURCE_SHA = '4f7de6cc3c8d648326161a478f596d01956b837cfa5d8364909194879210885f';

interface Gltf {
  nodes: { name?: string; mesh?: number; skin?: number }[];
  meshes: { primitives: { attributes: Record<string, number>; indices: number; material?: number }[] }[];
  skins: { joints: number[]; inverseBindMatrices: number }[];
  animations: { name: string; extras: { durationTicks: number } }[];
  materials: { name: string; emissiveTexture?: unknown }[];
  accessors: { bufferView?: number; byteOffset?: number; componentType: number; count: number; type: string; min?: number[]; max?: number[] }[];
  bufferViews: { byteOffset?: number; byteLength: number }[];
  extras: { monsterId: string; quality: string };
}

function readGlb(path: string): { doc: Gltf; bin: Buffer } {
  const raw = readFileSync(path);
  expect(raw.toString('latin1', 0, 4)).toBe('glTF');
  const n = raw.readUInt32LE(12);
  return { doc: JSON.parse(raw.toString('utf8', 20, 20 + n)) as Gltf, bin: raw.subarray(28 + n) };
}

function read(g: { doc: Gltf; bin: Buffer }, k: number): Float32Array | Uint16Array | Uint32Array {
  const a = g.doc.accessors[k]!, v = g.doc.bufferViews[a.bufferView!]!;
  const n = a.count * ({ SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 } as Record<string, number>)[a.type]!;
  const off = g.bin.byteOffset + (v.byteOffset ?? 0) + (a.byteOffset ?? 0);
  const buf = g.bin.buffer.slice(off, off + n * (a.componentType === 5123 ? 2 : 4));
  return a.componentType === 5126 ? new Float32Array(buf) : a.componentType === 5123 ? new Uint16Array(buf) : new Uint32Array(buf);
}

const names = (g: { doc: Gltf }): string[] => g.doc.skins[0]!.joints.map((j) => g.doc.nodes[j]!.name!);

let c: Content;
let hi: { doc: Gltf; bin: Buffer };
let base: { doc: Gltf; bin: Buffer };
beforeAll(async () => {
  c = await loadContent();
  hi = readGlb(resolve(ROOT, 'public', BORGAM_HI3D_MODEL));
  base = readGlb(resolve(ROOT, 'public', BORGAM_MODEL));
});

describe('ボルガムの Hi3D モデル', () => {
  it('元のモデル（Hi3D-5 を 18 万三角形・絵 2K へ減らしたもの）のハッシュ', () => {
    expect(createHash('sha256').update(readFileSync(SOURCE)).digest('hex')).toBe(SOURCE_SHA);
  });

  it('骨 92 本・並び・動き 49（名前と長さ）は、これまでの体と同じ。画面の無い所は、これまでの体', () => {
    expect(hi.doc.extras.monsterId).toBe('monster.borgam');
    expect(hi.doc.extras.quality).toBe('hi3d');
    expect(names(hi)).toHaveLength(92);
    expect(names(hi)).toEqual(names(base));
    expect(hi.doc.animations.map((a) => [a.name, a.extras.durationTicks])).toEqual(base.doc.animations.map((a) => [a.name, a.extras.durationTicks]));
    expect(Array.from(read(hi, hi.doc.skins[0]!.inverseBindMatrices))).toEqual(Array.from(read(base, base.doc.skins[0]!.inverseBindMatrices)));
    expect(borgamBody()).toBe('classic');
  });

  it('体: 1 つのメッシュ・18 万三角形・重みは 4 本まで（和が 1）・結晶の値・光る絵', () => {
    const pr = hi.doc.meshes[0]!.primitives;
    expect(pr).toHaveLength(1);
    const at = pr[0]!.attributes;
    expect(hi.doc.accessors[pr[0]!.indices]!.count / 3).toBe(180000);
    for (const k of ['POSITION', 'NORMAL', 'TEXCOORD_0', 'JOINTS_0', 'WEIGHTS_0', '_CRYSTAL']) expect(at[k], k).toBeDefined();
    expect(hi.doc.materials.map((m) => m.name)).toEqual(['hi3d_body']);
    expect(hi.doc.materials[0]!.emissiveTexture).toBeTruthy();
    const j = read(hi, at.JOINTS_0!), w = read(hi, at.WEIGHTS_0!), cr = read(hi, at._CRYSTAL!);
    let worst = 0, maxJ = 0;
    for (let i = 0; i < w.length; i += 4) worst = Math.max(worst, Math.abs(w[i]! + w[i + 1]! + w[i + 2]! + w[i + 3]! - 1));
    for (const x of j) maxJ = Math.max(maxJ, x);
    expect(worst).toBeLessThan(1e-4);
    expect(maxJ).toBeLessThan(92);
    const parts = new Set<number>();
    let lit = 0;
    for (let i = 0; i < cr.length; i += 2) { if (cr[i + 1]! > 0.5) { lit++; parts.add(cr[i]!); } }
    expect([...parts].sort()).toEqual([0, 1, 2]);   // 背・左腕・右腕
    expect(lit).toBeGreaterThan(1500);
  });

  it('大きさ: 全長は図鑑の 8.3m 前後・足の裏は地面・当たりの形（腕・頭・背・胴）に重なる', () => {
    const at = hi.doc.meshes[0]!.primitives[0]!.attributes;
    const p = hi.doc.accessors[at.POSITION!]!;
    const [lo, hi3] = [p.min!, p.max!];
    expect(hi3[2]! - lo[2]!).toBeGreaterThan(8.0);
    expect(hi3[2]! - lo[2]!).toBeLessThan(8.6);
    expect(lo[1]!).toBeGreaterThanOrEqual(0);
    expect(lo[1]!).toBeLessThan(0.05);
    expect(hi3[1]!).toBeGreaterThan(3.4);
    expect(hi3[1]!).toBeLessThan(3.9);
    // 当たりの形の端点の近く（0.6m 以内）に、体の頂点がある
    const pos = read(hi, at.POSITION!) as Float32Array;
    const near = (q: number[]): number => {
      let best = Infinity;
      for (let i = 0; i < pos.length; i += 3) best = Math.min(best, Math.hypot(pos[i]! - q[0]!, pos[i + 1]! - q[1]!, pos[i + 2]! - q[2]!));
      return best;
    };
    const def = c.monsters.get('monster.borgam')!;
    for (const part of def.parts) {
      for (const s of part.shapes) {
        const sh = s as { a?: number[]; b?: number[]; r?: number };
        if (!sh.a || !sh.b) continue;
        for (const q of [sh.a, sh.b]) expect(near(q), `${part.id} ${q.join(',')}`).toBeLessThan((sh.r ?? 0) + 0.6);
      }
    }
  });

  it('口: くちびるの線より下（下あご）は、あごの骨だけで動く。上あごの先には、あごの重みが無い', () => {
    const at = hi.doc.meshes[0]!.primitives[0]!.attributes;
    const pos = read(hi, at.POSITION!) as Float32Array, j = read(hi, at.JOINTS_0!), w = read(hi, at.WEIGHTS_0!);
    const jaw = names(hi).indexOf('jaw');
    let jawOnly = 0, upperWithJaw = 0, front = 0;
    for (let v = 0; v < pos.length / 3; v++) {
      let wj = 0;
      for (let k = 0; k < 4; k++) if (j[v * 4 + k] === jaw) wj += w[v * 4 + k]!;
      if (wj > 0.99) { jawOnly++; expect(pos[v * 3 + 2]!).toBeGreaterThan(2.3); }
      if (pos[v * 3 + 2]! > 3.0 && pos[v * 3 + 1]! > 2.7) { front++; if (wj > 0.01) upperWithJaw++; }
    }
    expect(jawOnly).toBeGreaterThan(1500);
    expect(front).toBeGreaterThan(200);
    expect(upperWithJaw).toBe(0);
  });
});
