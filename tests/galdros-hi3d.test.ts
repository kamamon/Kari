// ガルドロスの体の形（利用者が Hi3D で作ったモデル。v0.96.0。docs/spec.md の 39 章、D-204）の決まり。
//   - 道具（tools/galdros/hi3d_build.py）が使う、骨の基準の姿勢の控え（tools/galdros/rig_rest.json）が、描画の骨と同じ
//     （骨の位置を変えたら、ここで落ちる。GALDROS_HI3D_WRITE=1 で控えを書き直し、npm run galdros:build で作り直す）
//   - 作った GLB（npm run galdros:build。pretest で走る）が、骨の表と同じ並びの 79 本・重み・部位の番号・壊した形・口の中と切り口・尾の先を持つ
//   - 元のモデル（art-source）のハッシュ
//   - 画面の無い所（この検査・追従の表の焼き付け）では、これまでの体のまま（戦闘の追従の表は、これまでの体から作る）
import { createHash } from 'node:crypto';
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import { SkinnedMesh, Vector3 } from 'three';
import { GALDROS_BONES } from '../src/render/galdrosBones';
import { GALDROS_HI3D_MODEL, galdrosBody } from '../src/render/galdrosHi3d';
import { GaldrosRig } from '../src/render/galdrosRig';

const ROOT = resolve(__dirname, '..');
const REST = resolve(ROOT, 'tools/galdros/rig_rest.json');
const SOURCE = resolve(ROOT, 'art-source/monster/galdros/hi3d/galdros_hi3d_review.glb');
const SOURCE_SHA = 'fc7500f35ff9e8e576457496c69e6c8e2878312aaad032e7bfba97172fe3507d';
const MODEL = resolve(ROOT, 'public', GALDROS_HI3D_MODEL);
const PART_IDS = ['head', 'tail', 'back', 'foreleg', 'hindleg', 'body'];

interface RestDoc { note: string; bones: { name: string; parent: string | null; pos: [number, number, number] }[] }

function rigRest(): RestDoc['bones'] {
  const rig = new GaldrosRig(PART_IDS);
  rig.root.updateMatrixWorld(true);
  const meshes: SkinnedMesh[] = [];
  rig.root.traverse((o) => { if (o instanceof SkinnedMesh) meshes.push(o); });
  return meshes[0]!.skeleton.bones.map((b, i) => {
    const p = new Vector3().setFromMatrixPosition(b.matrixWorld);
    return { name: b.name, parent: GALDROS_BONES[i]!.parent, pos: [p.x, p.y, p.z].map((v) => Math.round(v * 1e4) / 1e4) as [number, number, number] };
  });
}

interface Gltf {
  nodes: { name?: string; mesh?: number; skin?: number; children?: number[]; translation?: number[] }[];
  meshes: { name?: string; extras?: { targetNames?: string[]; sleeves?: Record<string, { bone: string; origin: number[]; axis: number[] }> }; primitives: { attributes: Record<string, number>; indices: number; targets?: Record<string, number>[] }[] }[];
  skins: { joints: number[] }[];
  accessors: { bufferView?: number; byteOffset?: number; componentType: number; count: number; type: string; min?: number[]; max?: number[] }[];
  bufferViews: { byteOffset?: number; byteLength: number }[];
}

function readGlb(path: string): { doc: Gltf; bin: Buffer } {
  const raw = readFileSync(path);
  expect(raw.toString('latin1', 0, 4)).toBe('glTF');
  const n = raw.readUInt32LE(12);
  return { doc: JSON.parse(raw.toString('utf8', 20, 20 + n)) as Gltf, bin: raw.subarray(28 + n) };
}

describe('ガルドロスの Hi3D モデル', () => {
  it('骨の基準の姿勢の控えが、描画の骨と同じ（79 本・名前・親・位置）', () => {
    const now = rigRest();
    if (process.env.GALDROS_HI3D_WRITE === '1') {
      const note = 'ガルドロスの骨 79 本の、基準の姿勢（体の空間、m）。tools/galdros/hi3d_build.py が読む。tests/galdros-hi3d.test.ts が、描画の骨（src/render/galdrosRig.ts）と同じことを確かめる（GALDROS_HI3D_WRITE=1 で書き直す）';
      writeFileSync(REST, ['{', ` "note": ${JSON.stringify(note)},`, ' "bones": [', now.map((b) => `  ${JSON.stringify(b)}`).join(',\n'), ' ]', '}', ''].join('\n'));
    }
    const doc = JSON.parse(readFileSync(REST, 'utf8')) as RestDoc;
    expect(doc.bones.length).toBe(79);
    expect(doc.bones.map((b) => b.name)).toEqual(GALDROS_BONES.map((b) => b.name));
    expect(doc.bones.map((b) => b.parent)).toEqual(GALDROS_BONES.map((b) => b.parent));
    doc.bones.forEach((b, i) => b.pos.forEach((v, k) => expect(Math.abs(v - now[i]!.pos[k]!), `${b.name} の位置`).toBeLessThan(2e-4)));
  });

  it('元のモデルは、受け取ったもの（ハッシュ）', () => {
    expect(createHash('sha256').update(readFileSync(SOURCE)).digest('hex')).toBe(SOURCE_SHA);
  });

  it('画面の無い所では、これまでの体（追従の表は、これまでの体から作る）', () => {
    expect(galdrosBody()).toBe('classic');
    const rig = new GaldrosRig(PART_IDS);
    expect(rig.hi3dActive).toBe(false);
  });

  it('作った GLB: 骨 79 本が骨の表と同じ並び・重み・部位の番号・壊した形・口の中と切り口・尾の先', () => {
    expect(existsSync(MODEL), 'npm run galdros:build で作る').toBe(true);
    const { doc, bin } = readGlb(MODEL);
    const joints = doc.skins[0]!.joints.map((j) => doc.nodes[j]!.name);
    expect(joints).toEqual(GALDROS_BONES.map((b) => b.name));
    const node = (name: string): Gltf['nodes'][number] | undefined => doc.nodes.find((x) => x.name === name && x.mesh !== undefined);
    const body = doc.meshes[node('galdros_hi3d')!.mesh!]!;
    const prim = body.primitives[0]!;
    for (const a of ['POSITION', 'NORMAL', 'TEXCOORD_0', 'JOINTS_0', 'WEIGHTS_0', '_PART', '_ROCK']) expect(prim.attributes[a], a).toBeTypeOf('number');
    expect(body.extras?.targetNames).toEqual(['head_broken', 'back_broken']);
    expect(prim.targets?.length).toBe(2);
    // 隠れた上腕（そで）は、眼の骨を借りる
    expect(body.extras?.sleeves?.l?.bone).toBe('eye_l');
    expect(body.extras?.sleeves?.r?.bone).toBe('eye_r');
    const read = (i: number): { a: Float32Array | Uint8Array | Uint32Array; n: number } => {
      const acc = doc.accessors[i]!, v = doc.bufferViews[acc.bufferView!]!;
      const k = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 }[acc.type as 'SCALAR']!;
      const at = bin.byteOffset + (v.byteOffset ?? 0) + (acc.byteOffset ?? 0);
      const buf = bin.buffer.slice(at, at + acc.count * k * (acc.componentType === 5121 ? 1 : 4));
      return { a: acc.componentType === 5121 ? new Uint8Array(buf) : acc.componentType === 5125 ? new Uint32Array(buf) : new Float32Array(buf), n: acc.count };
    };
    const pos = doc.accessors[prim.attributes.POSITION!]!;
    const tris = doc.accessors[prim.indices]!.count / 3;
    // 三角形の数（元は 18 万。口・尾の切り口と、隠れた上腕の分だけ増える）
    expect(tris).toBeGreaterThan(170000);
    expect(tris).toBeLessThan(200000);
    // 大きさは、設定図 v1（全長 5.8m・全高 2.45m・全幅 3.2m）に合う（v0.97.0。D-206。v0.96.0 は全高 2.23m・全幅 2.68m で、小さすぎた）。足は地面
    const size = [0, 1, 2].map((k) => pos.max![k]! - pos.min![k]!);
    expect(size[2]).toBeGreaterThan(5.5);
    expect(size[2]).toBeLessThan(5.95);
    expect(pos.max![1]!).toBeGreaterThan(2.38);
    expect(pos.max![1]!).toBeLessThan(2.6);
    expect(size[0]).toBeGreaterThan(2.75);
    expect(size[0]).toBeLessThan(3.4);
    expect(pos.min![1]!).toBeGreaterThan(-0.02);
    expect(pos.min![1]!).toBeLessThan(0.05);
    // 重み: 骨の番号は 79 未満・足して 1
    const jo = read(prim.attributes.JOINTS_0!).a, wt = read(prim.attributes.WEIGHTS_0!).a;
    let worst = 0, maxJoint = 0;
    for (let i = 0; i < pos.count; i++) {
      let sum = 0;
      for (let k = 0; k < 4; k++) {
        sum += wt[4 * i + k]!;
        if (wt[4 * i + k]! > 0) maxJoint = Math.max(maxJoint, jo[4 * i + k]!);
      }
      worst = Math.max(worst, Math.abs(sum - 1));
    }
    expect(worst).toBeLessThan(1e-4);
    expect(maxJoint).toBeLessThan(79);
    // 部位の番号は 0〜5 で、6 つとも使う。岩の印は、頭（1〜2）と背（3〜4）の両方がある
    const part = read(prim.attributes._PART!).a, rock = read(prim.attributes._ROCK!).a;
    const used = new Set<number>();
    let headRock = 0, backRock = 0;
    for (let i = 0; i < pos.count; i++) {
      used.add(part[i]!);
      if (rock[i]! >= 1 && rock[i]! <= 2) headRock++;
      if (rock[i]! >= 3) backRock++;
    }
    expect([...used].sort()).toEqual([0, 1, 2, 3, 4, 5]);
    expect(headRock).toBeGreaterThan(500);
    expect(backRock).toBeGreaterThan(5000);
    // 口の中と切り口（骨で動く）・切り落とした尾の先（骨なし）
    expect(node('galdros_flesh')?.skin).toBe(0);
    expect(node('tail_drop')?.skin).toBeUndefined();
    expect(node('tail_drop_flesh')).toBeTruthy();
    const drop = doc.accessors[doc.meshes[node('tail_drop')!.mesh!]!.primitives[0]!.attributes.POSITION!]!;
    // 尾の先は、切り口（原点）から後ろへ 0.9〜1.2m
    expect(drop.max![2]!).toBeLessThan(0.02);
    expect(drop.min![2]!).toBeLessThan(-0.9);
    expect(drop.min![2]!).toBeGreaterThan(-1.2);
  });
});
