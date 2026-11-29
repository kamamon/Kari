// 深い水場（v0.89.0。docs/spec.md の 37.3）の見た目。当たりは、マップ・フィールドのデータの pools（狩人も、ほかの生き物も、歩いては入れない円）。
// 平らな地面の上に、濡れた岸の輪 → 浅い所の輪 → 深い所の面、を重ねて描く（地面を掘っていない。水の底と、泳ぐ仕組みは、まだ無い）。
// 位置と大きさのもとは、ChatGPT の Pull Request #60 の integration/alvodaPoolView.ts。
import { CircleGeometry, DoubleSide, Group, Mesh, MeshBasicMaterial, MeshStandardMaterial, RingGeometry } from 'three';
import type { PoolDef } from '../data/schemas';

/** 水面の高さ（地面からの m）。地面の絵と重ならない高さ */
const SURFACE = 0.05;
/** さざ波の輪の数 */
const RINGS = 4;

export interface PoolView {
  group: Group;
  /** 毎フレーム: さざ波の輪を、外へゆっくり広げる（描画だけ） */
  update(time: number): void;
}

export function makePool(pool: PoolDef, groundY: number): PoolView {
  const group = new Group();
  group.name = 'deep-pool';
  group.position.set(pool.x, groundY + SURFACE, pool.z);
  const flat = (m: Mesh, y: number, order: number): Mesh => { m.rotation.x = -Math.PI / 2; m.position.y = y; m.renderOrder = order; group.add(m); return m; };
  // 濡れた岸（水場の外 1.6m。地面を暗くする）
  flat(new Mesh(new RingGeometry(pool.r - 0.2, pool.r + 1.6, 72, 1), new MeshBasicMaterial({ color: 0x2f3a30, transparent: true, opacity: 0.34, depthWrite: false, side: DoubleSide })), -0.03, 1);
  // 浅い所（縁から 2.4m。明るい青緑）と、深い所（暗い）
  flat(new Mesh(new CircleGeometry(pool.r, 72), new MeshStandardMaterial({ color: 0x2f8a8c, roughness: 0.22, metalness: 0.2, transparent: true, opacity: 0.9, depthWrite: false })), 0, 2);
  flat(new Mesh(new CircleGeometry(pool.r - 2.4, 72), new MeshStandardMaterial({ color: 0x103f4c, roughness: 0.16, metalness: 0.28, transparent: true, opacity: 0.94, depthWrite: false })), 0.004, 3);
  flat(new Mesh(new CircleGeometry(pool.r - 5.2, 56), new MeshStandardMaterial({ color: 0x092a36, roughness: 0.14, metalness: 0.3, transparent: true, opacity: 0.96, depthWrite: false })), 0.008, 4);
  const rings: Mesh[] = [];
  for (let i = 0; i < RINGS; i++) rings.push(flat(new Mesh(new RingGeometry(0.985, 1, 72, 1), new MeshBasicMaterial({ color: 0xa8d8d2, transparent: true, opacity: 0.2, depthWrite: false, side: DoubleSide })), 0.012, 5));
  return {
    group,
    update(time: number): void {
      for (const [i, r] of rings.entries()) {
        const u = (time * 0.07 + i / RINGS) % 1;
        r.scale.setScalar(pool.r * (0.25 + 0.72 * u));
        (r.material as MeshBasicMaterial).opacity = 0.22 * Math.sin(Math.PI * u);
      }
    },
  };
}
