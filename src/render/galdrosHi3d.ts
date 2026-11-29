// 岩殻獣ガルドロスの体の形（利用者が Hi3D で作ったモデル。v0.96.0。docs/spec.md の 39 章、D-204）。
//
// 形と絵は、利用者が Hi3D（画像から 3D を作る道具）で作ったモデルを、tools/galdros/hi3d_build.py が、いまの骨 79 本
// （src/render/galdrosBones.ts）へ付けたもの（npm run galdros:build が作る GLB。リポジトリに入れない）。
// 骨・動き・当たり判定は、これまでの体（src/render/galdrosRig.ts）のまま: ここは、形を読んで渡すだけ。
// 読めない時（ファイルが無い・骨の並びが違う）は null を返し、これまでの体で続ける（狩りを止めない）。
// `?galdros=classic` で、これまでの体（コードで作った形）を見られる。
import { type BufferGeometry, Mesh, MeshStandardMaterial, SkinnedMesh, SRGBColorSpace } from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { assetUrl } from '../core/assets';
import { GALDROS_BONES } from './galdrosBones';

export const GALDROS_HI3D_MODEL = 'assets/models/monsters/galdros_hi3d.glb';

export interface GaldrosHi3dAsset {
  /** 体（骨 79 本の重み。部位の番号 aPart・岩の印 aRock・壊した形のモーフ） */
  geometry: BufferGeometry;
  material: MeshStandardMaterial;
  /** モーフの名前 → 番号（head_broken・back_broken）。無ければ空 */
  morphs: Record<string, number>;
  /** 口の中と、尾の切り口（頂点の色。骨で動く）。無ければ null */
  flesh: BufferGeometry | null;
  /** 前脚の、隠れた上腕（そで）: 肩の位置・ひじへの向き（体の空間。基準の姿勢）と、動かす骨の名前。無ければ空 */
  sleeves: { origin: [number, number, number]; axis: [number, number, number]; bone: string; side: 'l' | 'r' }[];
  /** 切り落とした尾の先（骨なし。原点は切り口の中心・地面の高さ）。無ければ null */
  drop: { geometry: BufferGeometry; flesh: BufferGeometry | null } | null;
  triangles: number;
}

/** どちらの体を使うか。画面の無い所（Node の検査）は、これまでの体。 */
export function galdrosBody(): 'hi3d' | 'classic' {
  if (typeof window === 'undefined' || typeof document === 'undefined') return 'classic';
  return new URLSearchParams(window.location.search).get('galdros') === 'classic' ? 'classic' : 'hi3d';
}

let cached: Promise<GaldrosHi3dAsset | null> | null = null;
/** 読めたかどうか（検査と素材ビューア用）: 'none' = まだ・使わない、'ready'、'failed' */
export let galdrosHi3dState: 'none' | 'loading' | 'ready' | 'failed' = 'none';

function rename(geo: BufferGeometry, from: string, to: string): void {
  const a = geo.getAttribute(from);
  if (!a) return;
  geo.setAttribute(to, a);
  geo.deleteAttribute(from);
}

async function load(): Promise<GaldrosHi3dAsset | null> {
  const gltf = await new GLTFLoader().loadAsync(assetUrl(GALDROS_HI3D_MODEL));
  let body: SkinnedMesh | null = null, flesh: SkinnedMesh | null = null, drop: Mesh | null = null, dropFlesh: Mesh | null = null;
  gltf.scene.traverse((o) => {
    if (o instanceof SkinnedMesh && o.name === 'galdros_hi3d') body = o;
    else if (o instanceof SkinnedMesh && o.name === 'galdros_flesh') flesh = o;
    else if (o instanceof Mesh && o.name === 'tail_drop') drop = o;
    else if (o instanceof Mesh && o.name === 'tail_drop_flesh') dropFlesh = o;
  });
  const b = body as SkinnedMesh | null;
  if (!b) throw new Error('体のメッシュが無い');
  // 骨の名前と並びが、骨の表と同じこと（違えば、重みの番号が別の骨を指す）
  const names = b.skeleton.bones.map((x) => x.name);
  if (names.length !== GALDROS_BONES.length || names.some((n, i) => n !== GALDROS_BONES[i]!.name)) throw new Error('骨の並びが、骨の表と違う');
  const geo = b.geometry;
  for (const need of ['position', 'normal', 'uv', 'skinIndex', 'skinWeight']) if (!geo.getAttribute(need)) throw new Error(`体のメッシュに ${need} が無い`);
  rename(geo, '_part', 'aPart');
  rename(geo, '_rock', 'aRock');
  const mat = b.material as MeshStandardMaterial;
  if (!(mat instanceof MeshStandardMaterial)) throw new Error('体の素材が違う');
  if (mat.map) { mat.map.colorSpace = SRGBColorSpace; mat.map.anisotropy = 4; }
  const morphs: Record<string, number> = { ...(b.morphTargetDictionary ?? {}) };
  const f = flesh as SkinnedMesh | null, d = drop as Mesh | null, df = dropFlesh as Mesh | null;
  const raw = (b.userData as { sleeves?: Record<string, { origin?: number[]; axis?: number[]; bone?: string }> }).sleeves ?? {};
  const sleeves: GaldrosHi3dAsset['sleeves'] = [];
  for (const side of ['l', 'r'] as const) {
    const sv = raw[side];
    if (sv && sv.origin?.length === 3 && sv.axis?.length === 3 && typeof sv.bone === 'string' && names.includes(sv.bone)) {
      sleeves.push({ origin: [sv.origin[0]!, sv.origin[1]!, sv.origin[2]!], axis: [sv.axis[0]!, sv.axis[1]!, sv.axis[2]!], bone: sv.bone, side });
    }
  }
  return {
    geometry: geo, material: mat, morphs, sleeves, flesh: f ? f.geometry : null,
    drop: d ? { geometry: d.geometry, flesh: df ? df.geometry : null } : null,
    triangles: (geo.index ? geo.index.count : geo.getAttribute('position').count) / 3,
  };
}

/** モデルを読む（1 度だけ）。読めなければ null（これまでの体で続ける）。 */
export function loadGaldrosHi3d(): Promise<GaldrosHi3dAsset | null> {
  if (galdrosBody() !== 'hi3d') return Promise.resolve(null);
  if (!cached) {
    galdrosHi3dState = 'loading';
    cached = load().then((a) => { galdrosHi3dState = 'ready'; return a; }).catch((e: unknown) => {
      console.warn('ガルドロスの Hi3D モデルを読めません。これまでの体で続けます:', e);
      galdrosHi3dState = 'failed';
      return null;
    });
  }
  return cached;
}

/** 出発の前に読んでおく。読めなくても、出発は止めない。 */
export async function preloadGaldros(): Promise<void> { await loadGaldrosHi3d(); }
