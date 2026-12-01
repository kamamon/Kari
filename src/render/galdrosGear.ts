// ガルドロスの装備（岩殻・脈殻・晶殻・輝殻）の形を、利用者の Hi3D のモデルにする（v0.117.0。D-226。docs/spec.md の 51 章）。
// 形は tools/galdros_gear/build.py が、並べ図（art-source/gear/galdros/hi3d/）から切り出して、ゲームの決まりの向きと大きさへ合わせたもの
// （public/assets/models/gear/galdros/<名前>.glb。リポジトリに入れない）。
//   武器: 原点は握り、+Y が先、-Z が刃（各系統の仮の形と同じ長さ）。盾: 原点は裏面の中央、+Z が表。
//   防具: 体の座標（静止姿勢）。重みは、ここで骨の静止位置（bodySolve.ts の REST）から付ける。
// 読み込みは、使う時に 1 つずつ（出発や装備の変更の時）。読めるまでは、これまでの仮の形（岩の板）を出す。読めなければ、仮の形のまま。
// 当たり判定・技・装備の値は変えない（見た目だけ）。`?galdrosGear=classic` で、これまでの仮の形。
import { BufferGeometry, Float32BufferAttribute, Mesh, MeshStandardMaterial, SRGBColorSpace, Uint16BufferAttribute } from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { assetUrl } from '../core/assets';
import type { ArmorSlot } from '../data/schemas';
import { JOINTS, type JointName } from './bodySolve';
import type { WeaponModel } from './heavyBlade';

export const GALDROS_GEAR_DIR = 'assets/models/gear/galdros/';

export interface GearPiece {
  geometry: BufferGeometry;
  material: MeshStandardMaterial;
  triangles: number;
}

/** 画面のある所で、`?galdrosGear=classic` でなければ使う（検査の Node では使わない = これまでの仮の形） */
export function galdrosGearEnabled(): boolean {
  if (typeof window === 'undefined' || typeof document === 'undefined') return false;
  try { return new URLSearchParams(window.location.search).get('galdrosGear') !== 'classic'; } catch { return false; }
}

const loading = new Map<string, Promise<GearPiece | null>>();
const loaded = new Map<string, GearPiece | null>();

/** 1 つの形を読む（1 度だけ）。読めなければ null */
export function loadGearPiece(name: string): Promise<GearPiece | null> {
  let p = loading.get(name);
  if (!p) {
    p = new GLTFLoader().loadAsync(assetUrl(`${GALDROS_GEAR_DIR}${name}.glb`)).then((gltf) => {
      let mesh: Mesh | null = null;
      gltf.scene.traverse((o) => { if (!mesh && o instanceof Mesh) mesh = o; });
      const m = mesh as Mesh | null;
      if (!m || !(m.material instanceof MeshStandardMaterial)) throw new Error('形が無い');
      const mat = m.material;
      if (mat.map) { mat.map.colorSpace = SRGBColorSpace; mat.map.anisotropy = 4; }
      // 環境の映り込みが無いので、金属の値をそのまま使うと黒く沈む。青銅の帯は少しだけ金属に見せる
      mat.metalness = 0.35;
      mat.roughness = 1;
      const g = m.geometry;
      const piece: GearPiece = { geometry: g, material: mat, triangles: (g.index ? g.index.count : g.getAttribute('position').count) / 3 };
      loaded.set(name, piece);
      return piece;
    }).catch((e: unknown) => {
      console.warn(`ガルドロスの装備の形（${name}）を読めません。これまでの形で続けます:`, e);
      loaded.set(name, null);
      return null;
    });
    loading.set(name, p);
  }
  return p;
}

/** 読み終わった形（まだなら undefined、読めなかったら null） */
export const loadedGearPiece = (name: string): GearPiece | null | undefined => loaded.get(name);

// ---------------------------------------------------------------- 武器
/** 並べ図の 2 つの版がある系統（a = 1 枚目、b = 3 枚目）。岩殻・脈殻は a、晶殻・輝殻は b */
const TWO_VERSIONS = new Set(['heavy_blade', 'guard_blade', 'war_maul', 'twin_blades']);
const variant = (family: string, tier: number): string => (TWO_VERSIONS.has(family) ? (tier >= 4 ? '.b' : '.a') : '');

/** 武器のモデルの ID（model.weapon.<系統>.00<段>。段 2〜5）→ 手に持つ形の名前 */
export function gearWeaponName(family: string, tier: number): string { return `${family}${variant(family, tier)}`; }
/** 左手に持つ物の名前（盾・双剣の左）。無い系統は null */
export function gearOffhandName(family: string, tier: number): string | null {
  if (family === 'guard_blade') return `guard_shield${variant(family, tier)}`;
  if (family === 'twin_blades') return `twin_blades_left${variant(family, tier)}`;
  if (family === 'long_lance') return 'lance_shield';
  if (family === 'gunlance') return 'gunlance_shield';
  return null;
}

/**
 * 仮の形（fallback）を入れた入れ物を返し、Hi3D の形が読めたら、中身を入れ替える（同じ group のまま。手・背中の置き場所はそのまま）。
 */
export function galdrosWeapon(fallback: WeaponModel, name: string): WeaponModel {
  if (!galdrosGearEnabled()) return fallback;
  const model: WeaponModel = { group: fallback.group, art: fallback.art, triangles: fallback.triangles };
  void loadGearPiece(name).then((piece) => {
    if (!piece) return;
    const mesh = new Mesh(piece.geometry, piece.material);
    mesh.name = `galdros_gear_${name}`;
    mesh.castShadow = true;
    model.group.clear();
    model.group.add(mesh);
    model.triangles = piece.triangles;
  });
  return model;
}

// ---------------------------------------------------------------- 防具
/** 部位 → 形の名前（腕と脚は左右の 2 つ） */
export const GEAR_ARMOR: Record<ArmorSlot, string[]> = {
  head: ['armor_head'],
  chest: ['armor_chest'],
  arms: ['armor_arm_l', 'armor_arm_r'],
  waist: ['armor_waist'],
  legs: ['armor_leg_l', 'armor_leg_r'],
};

const J = Object.fromEntries(JOINTS.map((n, i) => [n, i])) as Record<JointName, number>;
const ss = (a: number, b: number, x: number): number => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };

/**
 * 体の座標の点の、骨と重み（4 つまで）。部位ごとの決まり（骨の静止位置: 肩 1.46・肘 1.17・手首 0.90・骨盤 0.92・膝 0.45・足首 0.04）。
 * 板は硬いので、関節の近くだけを 2 本の骨で混ぜる。
 */
export function gearWeights(slot: ArmorSlot, x: number, y: number, side?: 'l' | 'r'): [JointName, number][] {
  // 左右の 1 つずつの形（腕・脚）は、形ごとに左右を決める（真ん中を越えた点を、反対の脚の骨に付けない）
  const L = side ? side === 'l' : x >= 0;
  switch (slot) {
    case 'head': return [['head', 1]];
    case 'chest': {
      // 肩当て（外の上の板）は上腕に、胸の下は背骨に付いて行く
      const arm = ss(0.15, 0.24, Math.abs(x)) * ss(1.3, 1.4, y);
      const low = 1 - ss(1.05, 1.18, y);
      return [[L ? 'upperArmL' : 'upperArmR', arm], ['chest', (1 - arm) * (1 - low)], ['spine', (1 - arm) * low]];
    }
    case 'arms': {
      const up = ss(1.15, 1.21, y), hand = 1 - ss(0.86, 0.94, y);
      return [[L ? 'upperArmL' : 'upperArmR', up], [L ? 'handL' : 'handR', hand], [L ? 'forearmL' : 'forearmR', Math.max(0, 1 - up - hand)]];
    }
    case 'waist': {
      // 下へ垂れる草摺は、横の板ほど腿に付いて行く（真ん中の前垂れ・後ろ垂れは骨盤のまま）
      const t = (1 - ss(0.62, 0.86, y)) * 0.6 * ss(0.03, 0.1, Math.abs(x));
      return [[L ? 'thighL' : 'thighR', t], ['pelvis', 1 - t]];
    }
    case 'legs': {
      const foot = 1 - ss(0.08, 0.16, y), thigh = ss(0.44, 0.52, y);
      return [[L ? 'footL' : 'footR', foot], [L ? 'thighL' : 'thighR', thigh], [L ? 'shinL' : 'shinR', Math.max(0, 1 - foot - thigh)]];
    }
  }
}

/** 防具の形へ、骨と重みを付けた写し（体の SkinnedMesh と同じ骨に付けられる） */
export function skinGearArmor(piece: GearPiece, slot: ArmorSlot, name = ''): BufferGeometry {
  const side = name.endsWith('_l') ? 'l' : name.endsWith('_r') ? 'r' : undefined;
  const g = piece.geometry.clone();
  const pos = g.getAttribute('position');
  const si = new Uint16Array(pos.count * 4), sw = new Float32Array(pos.count * 4);
  for (let i = 0; i < pos.count; i++) {
    const ws = gearWeights(slot, pos.getX(i), pos.getY(i), side).filter(([, w]) => w > 1e-4).sort((a, b) => b[1] - a[1]).slice(0, 4);
    const sum = ws.reduce((s, [, w]) => s + w, 0) || 1;
    ws.forEach(([b, w], k) => { si[i * 4 + k] = J[b]; sw[i * 4 + k] = w / sum; });
    if (ws.length === 0) { si[i * 4] = J.pelvis; sw[i * 4] = 1; }
  }
  g.setAttribute('skinIndex', new Uint16BufferAttribute(si, 4));
  g.setAttribute('skinWeight', new Float32BufferAttribute(sw, 4));
  return g;
}
