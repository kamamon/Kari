// 海戦の物の形を、利用者の Hi3D のモデルにする（v0.121.0。D-230。docs/hi3d-naval.md）。
// 形は tools/naval/hi3d_build.py が並べ図（art-source/naval/hi3d/）から切り出して、向きと大きさを合わせたもの（public/assets/models/naval/<名前>.glb）。
//   どれも前が +Z・上が +Y。船は下の端（竜骨）が y = -2、ほかは下の端が y = 0（槍とアルドイドは真ん中が 0）。岩は幅の半分が 1。
//   アルドイドは全長 34m のまっすぐの形で、描画が節の道に沿って曲げる（navalView.ts の BeastSkin）。
// 読めるまで・読めない時・`?naval=classic` は、これまでの手続きの形のまま（当たり・値は変えない。見た目だけ）。
import { BufferGeometry, Mesh, MeshStandardMaterial, SRGBColorSpace } from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { assetUrl } from '../core/assets';

export const NAVAL_MODEL_DIR = 'assets/models/naval/';
export const NAVAL_MODELS = ['ship', 'cannon', 'ballista', 'spear', 'charge', 'islet', 'aldoid'] as const;
export type NavalModelId = (typeof NAVAL_MODELS)[number];
export interface NavalPiece { geometry: BufferGeometry; material: MeshStandardMaterial }
export type NavalPieces = Record<NavalModelId, NavalPiece>;

/** 画面のある所で、`?naval=classic` でなければ使う */
export function navalModelsEnabled(): boolean {
  if (typeof window === 'undefined' || typeof document === 'undefined') return false;
  try { return new URLSearchParams(window.location.search).get('naval') !== 'classic'; } catch { return false; }
}

let all: Promise<NavalPieces | null> | null = null;

/** 6 つの形を読む（1 度だけ）。1 つでも読めなければ null（全部これまでの形） */
export function loadNavalModels(): Promise<NavalPieces | null> {
  all ??= Promise.all(NAVAL_MODELS.map(async (id) => {
    const gltf = await new GLTFLoader().loadAsync(assetUrl(`${NAVAL_MODEL_DIR}${id}.glb`));
    let mesh: Mesh | null = null;
    gltf.scene.traverse((o) => { if (!mesh && o instanceof Mesh) mesh = o; });
    const m = mesh as Mesh | null;
    if (!m || !(m.material instanceof MeshStandardMaterial)) throw new Error(`${id} に形が無い`);
    const mat = m.material;
    if (mat.map) { mat.map.colorSpace = SRGBColorSpace; mat.map.anisotropy = 4; }
    // 環境の映り込みが無いので、金属の値をそのまま使うと黒く沈む（装備と同じ扱い）
    mat.metalness = id === 'cannon' || id === 'spear' ? 0.45 : id === 'aldoid' ? 0.25 : 0.15;
    mat.roughness = 1;
    return [id, { geometry: m.geometry, material: mat }] as const;
  })).then((list) => Object.fromEntries(list) as NavalPieces).catch((e: unknown) => {
    console.warn('海戦の物の形を読めません。これまでの形で続けます:', e);
    return null;
  });
  return all;
}
