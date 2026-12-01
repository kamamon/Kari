// 海戦の物の Hi3D の形（v0.121.0。D-230。docs/hi3d-naval.md）: tools/naval/hi3d_build.py の出力が、決まりの向きと大きさか
import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { NAVAL_MODELS } from '../src/render/navalModels';

const glb = (id: string) => {
  const b = readFileSync(new URL(`../public/assets/models/naval/${id}.glb`, import.meta.url));
  const n = b.readUInt32LE(12);
  const g = JSON.parse(b.subarray(20, 20 + n).toString('utf8'));
  const p = g.meshes[0].primitives[0];
  const pos = g.accessors[p.attributes.POSITION];
  return { min: pos.min as number[], max: pos.max as number[], tris: g.accessors[p.indices].count / 3, normals: 'NORMAL' in p.attributes, images: g.images.map((i: { mimeType: string }) => i.mimeType) };
};
const size = (m: { min: number[]; max: number[] }) => m.max.map((v, i) => v - m.min[i]!);

describe('海戦の物の Hi3D の形', () => {
  it('7 つあり、法線と JPEG の絵を持ち、1 つ 4 万三角形まで', () => {
    for (const id of NAVAL_MODELS) {
      const m = glb(id);
      expect(m.normals, id).toBe(true);
      expect(m.images, id).toEqual(['image/jpeg', 'image/jpeg']);
      expect(m.tris, id).toBeGreaterThan(5000);
      expect(m.tris, id).toBeLessThan(id === 'aldoid' ? 60000 : 40000);
    }
  });

  it('大きさと置き方（前が +Z・上が +Y）', () => {
    const ship = glb('ship');
    expect(size(ship)[2]).toBeCloseTo(16.5, 1);
    expect(ship.min[1]).toBeCloseTo(-2, 2);
    expect(size(ship)[1]).toBeGreaterThan(size(ship)[0]); // 帆柱が立っている
    expect(size(glb('cannon'))[2]).toBeCloseTo(2.3, 2);
    expect(size(glb('spear'))[2]).toBeCloseTo(3.6, 2);
    expect(size(glb('charge'))[1]).toBeCloseTo(0.85, 2);
    const isl = glb('islet');
    expect(Math.max(size(isl)[0]!, size(isl)[2]!)).toBeCloseTo(2, 2);
    for (const id of ['cannon', 'charge', 'islet', 'ballista']) expect(glb(id).min[1], id).toBeCloseTo(0, 3);
    const al = glb('aldoid');
    expect(size(al)[2]).toBeCloseTo(34, 1);
    expect(al.min[1] + al.max[1]).toBeCloseTo(0, 2);
    // 槍と船とアルドイドは、長い向きが Z
    for (const id of ['ship', 'spear', 'aldoid']) { const s = size(glb(id)); expect(s[2]!, id).toBeGreaterThan(s[0]!); }
  });
});
