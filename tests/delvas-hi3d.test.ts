// 砂潜蛇デルヴァスの Hi3D の体（D-212。docs/spec.md の 36.9）。利用者の指示（2026-12-01）「６体目のモンスター実装」（Hi3D-6.glb を添付）。
// 形と絵は、利用者が Hi3D で作ったモデル（art-source/monster/delvas/hi3d/）を、tools/delvas/hi3d_build.py が、これまでの体（delvas_game.glb）の
// 骨 67 本・動き 42 へ付けたもの。骨・動き・技・当たり・追従の表は変えない。
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';

type Gltf = {
  nodes: { name?: string; translation?: number[]; rotation?: number[]; children?: number[]; mesh?: number; skin?: number }[];
  skins: { joints: number[]; inverseBindMatrices: number }[];
  animations: { name: string; channels: { target: { node: number; path: string } }[]; extras?: { durationTicks: number } }[];
  meshes: { primitives: { indices: number; material: number; targets?: { POSITION: number }[]; attributes: Record<string, number> }[]; extras?: { targetNames?: string[]; sourceSha256?: string; triangles?: number } }[];
  accessors: { count: number; min?: number[]; max?: number[]; sparse?: { count: number } }[];
  materials: { name: string; pbrMetallicRoughness?: { baseColorTexture?: unknown } }[];
  images: unknown[];
};
const root = (p: string): URL => new URL(`../${p}`, import.meta.url);
const read = (p: string): Gltf => {
  const raw = readFileSync(root(p));
  return JSON.parse(raw.toString('utf8', 20, 20 + raw.readUInt32LE(12))) as Gltf;
};
const HI3D = 'public/assets/models/monsters/delvas_hi3d.glb';
const GAME = 'public/assets/models/monsters/delvas_game.glb';

describe('デルヴァスの Hi3D の体', () => {
  const h = read(HI3D), g = read(GAME);
  const names = (x: Gltf): string[] => x.skins[0]!.joints.map((j) => x.nodes[j]!.name!);

  it('元のモデルは、manifest のハッシュのまま（利用者の Hi3D-6.glb を 20 万三角形へ減らしたもの）', () => {
    const man = JSON.parse(readFileSync(root('art-source/monster/delvas/hi3d/manifest.json'), 'utf8')) as { sha256: string; triangles: number; source_sha256: string };
    const sha = createHash('sha256').update(readFileSync(root('art-source/monster/delvas/hi3d/delvas_hi3d_review.glb'))).digest('hex');
    expect(sha).toBe(man.sha256);
    expect(man.triangles).toBe(200000);
    expect(h.meshes[0]!.extras!.sourceSha256).toBe(sha);
  });

  it('骨 67 本の名前・並び・基準の姿勢と、動き 42 の名前・長さ・動かす骨は、これまでの体と同じ', () => {
    expect(names(h)).toEqual(names(g));
    expect(names(h)).toHaveLength(67);
    for (const j of h.skins[0]!.joints) {
      const a = h.nodes[j]!, b = g.nodes[j]!;
      expect([a.translation, a.rotation, a.children]).toEqual([b.translation, b.rotation, b.children]);
    }
    expect(h.animations.map((a) => [a.name, a.extras?.durationTicks])).toEqual(g.animations.map((a) => [a.name, a.extras?.durationTicks]));
    expect(h.animations).toHaveLength(42);
    for (const [i, a] of h.animations.entries()) expect(a.channels).toEqual(g.animations[i]!.channels);
  });

  it('形: 約 20 万三角形・材質 4（体 hi3d・背殻の鱗板 shell・口の中 mouth・歯 tooth）・背殻を壊した形のモーフ back_broken', () => {
    const m = h.meshes[0]!;
    const tris = m.primitives.reduce((s, p) => s + h.accessors[p.indices]!.count / 3, 0);
    expect(tris).toBe(m.extras!.triangles);
    expect(tris).toBeGreaterThan(195000);
    expect(tris).toBeLessThan(206000);
    expect(h.materials.map((x) => x.name)).toEqual(['hi3d', 'shell', 'mouth', 'tooth']);
    expect(new Set(m.primitives.map((p) => h.materials[p.material]!.name))).toEqual(new Set(['hi3d', 'shell', 'mouth', 'tooth']));
    expect(m.extras!.targetNames).toEqual(['back_broken']);
    // 鱗板（shell）の形だけが、モーフで下がる（ほかは 0）
    for (const p of m.primitives) {
      const t = h.accessors[p.targets![0]!.POSITION]!;
      const moves = (t.sparse?.count ?? 0) > 0;
      if (h.materials[p.material]!.name === 'shell') expect(moves && t.min![1]! < -0.1 && t.max![1]! <= 0).toBe(true);
      else if (h.materials[p.material]!.name !== 'hi3d') expect(moves).toBe(false);
    }
    expect(h.images).toHaveLength(2);
  });

  it('大きさ: 骨の空間で、尾の先から鼻先まで約 13.4m（これまでの体と同じ）・腹は地面の近く', () => {
    const body = h.meshes[0]!.primitives.filter((p) => ['hi3d', 'shell'].includes(h.materials[p.material]!.name));
    const lo = [0, 1, 2].map((k) => Math.min(...body.map((p) => h.accessors[p.attributes.POSITION!]!.min![k]!)));
    const hi = [0, 1, 2].map((k) => Math.max(...body.map((p) => h.accessors[p.attributes.POSITION!]!.max![k]!)));
    expect(hi[2]! - lo[2]!).toBeGreaterThan(13.0);
    expect(hi[2]! - lo[2]!).toBeLessThan(13.9);
    expect(lo[2]!).toBeLessThan(-7.8);
    expect(hi[2]!).toBeGreaterThan(5.1);
    expect(lo[1]!).toBeGreaterThan(-0.35);
    expect(hi[1]!).toBeLessThan(3.0);
    expect(hi[0]! - lo[0]!).toBeGreaterThan(3.6);
    expect(hi[0]! - lo[0]!).toBeLessThan(4.8);
  });
});
