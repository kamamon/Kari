// スパインゲイルの体の形（利用者が Hi3D で作ったモデル。v0.101.0。docs/spec.md の 41 章、D-211）の決まり。
//   - 元のモデル（art-source）のハッシュ
//   - 画面の無い所（この検査）では、これまでの体
//   - 作った GLB（npm run spinegale:build の後半 = tools/spinegale/hi3d_ensure.mjs。pretest で走る）が、
//     これまでの体（spinegale_v3_game.glb）と同じ節・骨 77 本・逆バインド・53 の動きを持ち、形だけが Hi3D のもの
//   - 大きさ（設定図: 全長 約 6.3m・全高 約 2.2m）と、足が地面
//   - 重み: 足して 1。腕（翼の膜）と脚、左右の腕、尾を切る節より先と手前は、同じ頂点で混ぜない
//     （膜が脚に引かれると歩く時に裂ける。尾を切った時、先が 1 点へ消える）
import { createHash } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import { SPINEGALE_CLASSIC_MODEL, SPINEGALE_HI3D_MODEL, spinegaleBody } from '../src/render/spinegaleRig';

const ROOT = resolve(__dirname, '..');
const SOURCE = resolve(ROOT, 'art-source/monster/spinegale/hi3d/spinegale_hi3d_source.glb');
const SOURCE_SHA = 'e6ba73fb6ff72d96c5934412332db99c297c50a41e1595a856d29ebb6496f498';
const MODEL = resolve(ROOT, 'public', SPINEGALE_HI3D_MODEL);
const CLASSIC = resolve(ROOT, 'public', SPINEGALE_CLASSIC_MODEL);

interface Node { name?: string; mesh?: number; skin?: number; children?: number[]; translation?: number[]; rotation?: number[]; scale?: number[] }
interface Gltf {
  nodes: Node[];
  meshes: { name?: string; primitives: { attributes: Record<string, number>; indices: number; material?: number }[] }[];
  skins: { joints: number[]; inverseBindMatrices: number; skeleton?: number }[];
  animations: { name: string; channels: { sampler: number; target: { node: number; path: string } }[]; samplers: { input: number; output: number }[] }[];
  accessors: { bufferView?: number; byteOffset?: number; componentType: number; count: number; type: string; min?: number[]; max?: number[] }[];
  bufferViews: { byteOffset?: number; byteLength: number }[];
  materials: unknown[];
}

function readGlb(path: string): { doc: Gltf; bin: Buffer } {
  const raw = readFileSync(path);
  expect(raw.toString('latin1', 0, 4)).toBe('glTF');
  const n = raw.readUInt32LE(12);
  return { doc: JSON.parse(raw.toString('utf8', 20, 20 + n)) as Gltf, bin: raw.subarray(28 + n) };
}

function read(doc: Gltf, bin: Buffer, i: number): Float32Array | Uint8Array | Uint32Array {
  const acc = doc.accessors[i]!, v = doc.bufferViews[acc.bufferView!]!;
  const k = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 }[acc.type as 'SCALAR']!;
  const size = acc.componentType === 5121 ? 1 : 4;
  const at = bin.byteOffset + (v.byteOffset ?? 0) + (acc.byteOffset ?? 0);
  const buf = bin.buffer.slice(at, at + acc.count * k * size);
  return acc.componentType === 5121 ? new Uint8Array(buf) : acc.componentType === 5125 ? new Uint32Array(buf) : new Float32Array(buf);
}

describe('スパインゲイルの Hi3D モデル', () => {
  it('元のモデルは、受け取ったもの（ハッシュ）', () => {
    expect(createHash('sha256').update(readFileSync(SOURCE)).digest('hex')).toBe(SOURCE_SHA);
  });

  it('画面の無い所では、これまでの体', () => {
    expect(spinegaleBody()).toBe('classic');
  });

  it('作った GLB: これまでの体と同じ節・骨 77 本・逆バインド・53 の動き。形は 1 つ（18 万三角形）', () => {
    expect(existsSync(MODEL), 'npm run spinegale:build で作る').toBe(true);
    const { doc, bin } = readGlb(MODEL);
    const old = readGlb(CLASSIC);
    // 節（骨）: 名前・親子・基準の姿勢が同じ。形の節だけが入れ替わる
    expect(doc.nodes.length).toBe(old.doc.nodes.length);
    const meshNodes = doc.nodes.flatMap((n, i) => (n.mesh !== undefined ? [i] : []));
    expect(meshNodes).toHaveLength(1);
    doc.nodes.forEach((n, i) => {
      if (i === meshNodes[0]) return;
      const o = old.doc.nodes[i]!;
      expect(n.name).toBe(o.name);
      expect(n.children ?? []).toEqual(o.children ?? []);
      expect(n.translation ?? [0, 0, 0]).toEqual(o.translation ?? [0, 0, 0]);
      expect(n.rotation ?? [0, 0, 0, 1]).toEqual(o.rotation ?? [0, 0, 0, 1]);
      expect(n.scale ?? [1, 1, 1]).toEqual(o.scale ?? [1, 1, 1]);
    });
    expect(doc.skins[0]!.joints).toEqual(old.doc.skins[0]!.joints);
    expect(doc.skins[0]!.joints).toHaveLength(77);
    expect([...read(doc, bin, doc.skins[0]!.inverseBindMatrices)]).toEqual([...read(old.doc, old.bin, old.doc.skins[0]!.inverseBindMatrices)]);
    // 動き: 名前と長さが同じ
    expect(doc.animations.map((a) => a.name)).toEqual(old.doc.animations.map((a) => a.name));
    expect(doc.animations).toHaveLength(53);
    doc.animations.forEach((a, k) => {
      const len = (g: Gltf, x: Gltf['animations'][number]): number => Math.max(...x.samplers.map((s) => g.accessors[s.input]!.max![0]!));
      expect(len(doc, a)).toBeCloseTo(len(old.doc, old.doc.animations[k]!), 6);
      expect(a.channels.length).toBe(old.doc.animations[k]!.channels.length);
    });
    // 形: 1 つ・18 万三角形・絵 2 枚の材質 1 つ
    expect(doc.meshes).toHaveLength(1);
    expect(doc.meshes[0]!.primitives).toHaveLength(1);
    const prim = doc.meshes[0]!.primitives[0]!;
    for (const a of ['POSITION', 'NORMAL', 'TEXCOORD_0', 'JOINTS_0', 'WEIGHTS_0']) expect(prim.attributes[a], a).toBeTypeOf('number');
    expect(doc.accessors[prim.indices]!.count / 3).toBe(180000);
    expect(doc.materials).toHaveLength(1);
  });

  it('大きさは設定図（全長 約 6.3m・全高 約 2.2m）に合い、足は地面', () => {
    const { doc } = readGlb(MODEL);
    const pos = doc.accessors[doc.meshes[0]!.primitives[0]!.attributes.POSITION!]!;
    const size = [0, 1, 2].map((k) => pos.max![k]! - pos.min![k]!);
    expect(size[2]).toBeGreaterThan(6.1);
    expect(size[2]).toBeLessThan(6.5);
    expect(pos.max![1]!).toBeGreaterThan(2.1);
    expect(pos.max![1]!).toBeLessThan(2.4);
    expect(size[0]).toBeGreaterThan(1.5);
    expect(size[0]).toBeLessThan(2.1);
    expect(pos.min![1]!).toBeGreaterThan(-0.02);
    expect(pos.min![1]!).toBeLessThan(0.05);
    // 鼻先が前（+Z）、尾扇が後ろ
    expect(pos.max![2]!).toBeGreaterThan(1.5);
    expect(pos.min![2]!).toBeLessThan(-4.3);
  });

  it('重み: 足して 1。腕と脚・左右の腕・尾を切る節より先と手前を、同じ頂点で混ぜない', () => {
    const { doc, bin } = readGlb(MODEL);
    const prim = doc.meshes[0]!.primitives[0]!;
    const names = doc.skins[0]!.joints.map((j) => doc.nodes[j]!.name!);
    const jo = read(doc, bin, prim.attributes.JOINTS_0!), wt = read(doc, bin, prim.attributes.WEIGHTS_0!);
    const n = doc.accessors[prim.attributes.POSITION!]!.count;
    const group = (pred: (name: string) => boolean): Set<number> => new Set(names.flatMap((x, i) => (pred(x) ? [i] : [])));
    const armL = group((x) => /^(fore_upper|fore_lower|wrist|palm|digit_\d)_l$/.test(x));
    const armR = group((x) => /^(fore_upper|fore_lower|wrist|palm|digit_\d)_r$/.test(x));
    const leg = group((x) => /^(hind_upper|hind_lower|hock|metatarsus|toe_|hind_twist)/.test(x));
    const tip = group((x) => /^(tail_(0[5-9]|10)|fan_[lr])$/.test(x));
    let worst = 0;
    const mixed = { armLeg: 0, leftRight: 0, tail: 0 };
    let tipVerts = 0;
    for (let i = 0; i < n; i++) {
      let sum = 0;
      const used: number[] = [];
      for (let k = 0; k < 4; k++) {
        const w = wt[4 * i + k]!;
        sum += w;
        if (w > 0) used.push(jo[4 * i + k]!);
      }
      worst = Math.max(worst, Math.abs(sum - 1));
      expect(Math.max(...used)).toBeLessThan(77);
      const has = (s: Set<number>): boolean => used.some((j) => s.has(j));
      if ((has(armL) || has(armR)) && has(leg)) mixed.armLeg++;
      if (has(armL) && has(armR)) mixed.leftRight++;
      if (has(tip)) {
        tipVerts++;
        if (used.some((j) => !tip.has(j))) mixed.tail++;
      }
    }
    expect(worst).toBeLessThan(1e-5);
    expect(mixed).toEqual({ armLeg: 0, leftRight: 0, tail: 0 });
    // 尾を切る節より先（尾の後ろ半分と尾扇）の頂点が、ある程度ある
    expect(tipVerts).toBeGreaterThan(8000);
  });
});
