// ガルドロスの装備の形（Hi3D。v0.117.0。D-226。docs/spec.md の 51 章）。`npm run test` の前に `npm run galdrosgear:build` が形を作る。
import { existsSync, readFileSync } from 'node:fs';
import { Texture, TextureLoader } from 'three';
import { describe, expect, it, vi } from 'vitest';
import { ARMOR_SLOTS } from '../src/data/schemas';
import { GEAR_ARMOR, galdrosGearEnabled, gearOffhandName, gearWeaponName, gearWeights } from '../src/render/galdrosGear';
import { HunterRig } from '../src/render/rig';

const root = (p: string): string => new URL(`../${p}`, import.meta.url).pathname;
const dir = 'public/assets/models/gear/galdros/';
const manifest = JSON.parse(readFileSync(root(`${dir}manifest.json`), 'utf8')) as { pieces: Record<string, { triangles: number; min: number[]; max: number[] }> };
const FAMILIES = ['heavy_blade', 'guard_blade', 'war_maul', 'twin_blades', 'long_blade', 'long_lance', 'ring_bow', 'hunting_horn', 'gunlance', 'light_bowgun', 'heavy_bowgun'];

describe('ガルドロスの装備の形（Hi3D）', () => {
  it('11 系統・4 段の武器と左手の物、5 部位の防具の形が、どれもある', () => {
    const names = new Set<string>();
    for (const f of FAMILIES) for (const t of [2, 3, 4, 5]) {
      names.add(gearWeaponName(f, t));
      const off = gearOffhandName(f, t);
      if (off) names.add(off);
    }
    for (const s of ARMOR_SLOTS) for (const n of GEAR_ARMOR[s]) names.add(n);
    expect(names.size).toBe(28);
    for (const n of names) {
      expect(existsSync(root(`${dir}${n}.glb`)), n).toBe(true);
      expect(manifest.pieces[n]!.triangles, n).toBeGreaterThan(5000);
      expect(manifest.pieces[n]!.triangles, n).toBeLessThan(40000);
    }
  });

  it('2 つの版: 岩殻・脈殻は 1 枚目、晶殻・輝殻は 3 枚目の版。盾と双剣の左は、手に持つ物と同じ版', () => {
    expect([2, 3, 4, 5].map((t) => gearWeaponName('heavy_blade', t))).toEqual(['heavy_blade.a', 'heavy_blade.a', 'heavy_blade.b', 'heavy_blade.b']);
    expect(gearOffhandName('guard_blade', 5)).toBe('guard_shield.b');
    expect(gearOffhandName('twin_blades', 2)).toBe('twin_blades_left.a');
    expect(gearWeaponName('long_blade', 4)).toBe('long_blade');
    expect(gearOffhandName('gunlance', 3)).toBe('gunlance_shield');
    expect(gearOffhandName('ring_bow', 3)).toBeNull();
  });

  it('武器は、握りが原点で、これまでの仮の形と同じ長さ（響笛は短い）。盾は裏面が原点の近く', () => {
    const len = (n: string): [number, number] => [manifest.pieces[n]!.min[1]!, manifest.pieces[n]!.max[1]!];
    expect(len('heavy_blade.a')).toEqual([-0.155, 1.795]);
    expect(len('long_lance')).toEqual([-0.541, 2.354]);
    expect(len('heavy_bowgun')).toEqual([-0.31, 1.05]);
    expect(len('hunting_horn')).toEqual([-0.255, 1]);
    for (const n of ['guard_shield.a', 'lance_shield', 'gunlance_shield']) expect(manifest.pieces[n]!.min[2]).toBeLessThan(0);
  });

  it('防具は体の所に置いてある（兜は頭、脚は地面から、腕は左右）', () => {
    const p = manifest.pieces;
    expect(p.armor_head!.max[1]).toBeCloseTo(1.815, 3);
    expect(p.armor_leg_l!.min[1]).toBeCloseTo(0, 3);
    expect(p.armor_arm_l!.min[0]).toBeGreaterThan(0.05);
    expect(p.armor_arm_r!.max[0]).toBeLessThan(-0.05);
    expect(p.armor_chest!.max[0] - p.armor_chest!.min[0]).toBeCloseTo(0.6, 3);
  });

  it('重み: 足して 1、左右の形は自分の側の骨だけ、関節の近くで 2 本の骨を混ぜる', () => {
    for (const slot of ARMOR_SLOTS) for (const x of [-0.2, -0.01, 0.01, 0.2]) for (const y of [0.05, 0.45, 0.9, 1.17, 1.45, 1.7]) {
      const w = gearWeights(slot, x, y);
      expect(w.reduce((s, [, v]) => s + v, 0)).toBeCloseTo(1, 6);
    }
    // 真ん中を少し越えた右脚の点も、右脚の骨
    expect(gearWeights('legs', 0.015, 0.3, 'r').map(([b]) => b)).toEqual(['footR', 'thighR', 'shinR']);
    const knee = Object.fromEntries(gearWeights('legs', 0.1, 0.48, 'l'));
    expect(knee.thighL).toBeGreaterThan(0.2);
    expect(knee.shinL).toBeGreaterThan(0.2);
    expect(Object.fromEntries(gearWeights('head', 0, 1.7)).head).toBe(1);
  });

  it('画面の無い所（Node の検査）では使わない: これまでの仮の形のまま', () => {
    vi.spyOn(TextureLoader.prototype, 'load').mockImplementation(() => new Texture());
    expect(galdrosGearEnabled()).toBe(false);
    const rig = new HunterRig();
    rig.setFamily('heavy_blade', undefined, 'model.weapon.heavy_blade.002');
    rig.setArmor({ head: 2, chest: 2, arms: 2, waist: 2, legs: 2 });
    expect(rig.root.getObjectByName('hunter_armor')).toBeDefined();
    expect(rig.root.getObjectByName('hunter_armor_gear_0')).toBeUndefined();
    vi.restoreAllMocks();
  });
});
