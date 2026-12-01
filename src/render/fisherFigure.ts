// 里の漁師ハマト（v0.114.0。海戦の入口。D-223）: 絵の板の代わりの、簡単な立体の人形と、沢に舫った小舟。
// 位置と向きと当たりは public/data/hub.json の npcs（figure: 'fisher'）と maps/hub_village.json の rocks が正本で、ここは描くだけ。
import { BoxGeometry, BufferGeometry, CapsuleGeometry, ConeGeometry, CylinderGeometry, DoubleSide, Group, Material, Mesh, MeshStandardMaterial, SphereGeometry, TorusGeometry } from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import type { HubNpcDef } from '../data/schemas';
import { groundAt } from '../game/world';

/** 入れ物の直下の形を、材質ごとに 1 つへまとめる（里の描画の呼び出しの数を抑える。D-165）。入れ物（Group）は残す */
function mergeByMaterial(g: Group): void {
  const byMat = new Map<Material, BufferGeometry[]>();
  for (const o of [...g.children]) {
    if (!(o instanceof Mesh) || o.children.length) continue;
    o.updateMatrix();
    const geo = (o.geometry as BufferGeometry).index ? (o.geometry as BufferGeometry).toNonIndexed() : (o.geometry as BufferGeometry).clone();
    for (const k of Object.keys(geo.attributes)) if (k !== 'position' && k !== 'normal' && k !== 'uv') geo.deleteAttribute(k);
    geo.applyMatrix4(o.matrix);
    const m = o.material as Material;
    byMat.set(m, [...(byMat.get(m) ?? []), geo]);
    g.remove(o);
  }
  for (const [m, list] of byMat) {
    const merged = mergeGeometries(list, false);
    if (!merged) continue;
    const mesh = new Mesh(merged, m);
    mesh.castShadow = true;
    g.add(mesh);
  }
}

/** 立体で描く里の人（figure の付いた npcs）と、舫った小舟。group.userData.tick(time) で小さく動く */
export function buildFisherFigures(npcs: readonly HubNpcDef[], platforms: Parameters<typeof groundAt>[0] = []): Group {
  const root = new Group();
  root.name = 'npc-figures';
  const ticks: ((t: number) => void)[] = [];
  for (const def of npcs) {
    if (def.figure !== 'fisher') continue;
    const floor = groundAt(platforms, def.x, def.z);
    const g = new Group();
    g.position.set(def.x, floor, def.z);
    g.rotation.y = def.yaw;
    const skin = new MeshStandardMaterial({ color: 0xb07a52, roughness: 0.75 });
    const coat = new MeshStandardMaterial({ color: 0x3b5866, roughness: 0.9 });
    const trousers = new MeshStandardMaterial({ color: 0x4a3f33, roughness: 0.95 });
    const straw = new MeshStandardMaterial({ color: 0xc9a764, roughness: 0.95, side: DoubleSide });
    const rope = new MeshStandardMaterial({ color: 0x8a6d45, roughness: 0.9 });
    const beard = new MeshStandardMaterial({ color: 0xd8d2c6, roughness: 1 });
    const boot = new MeshStandardMaterial({ color: 0x2a2420, roughness: 0.8 });
    for (const sx of [-1, 1]) {
      const leg = new Mesh(new CapsuleGeometry(0.11, 0.62, 4, 8), trousers);
      leg.position.set(0.13 * sx, 0.45, 0);
      const foot = new Mesh(new BoxGeometry(0.17, 0.12, 0.3), boot);
      foot.position.set(0.13 * sx, 0.06, 0.05);
      g.add(leg, foot);
    }
    const body = new Group();
    body.position.y = 0.88;
    const torso = new Mesh(new CapsuleGeometry(0.24, 0.42, 6, 12), coat);
    torso.position.y = 0.32;
    torso.scale.set(1.05, 1, 0.8);
    const belt = new Mesh(new TorusGeometry(0.235, 0.035, 6, 16), rope);
    belt.rotation.x = Math.PI / 2;
    belt.position.y = 0.12;
    body.add(torso, belt);
    const head = new Group();
    head.position.y = 0.86;
    const face = new Mesh(new SphereGeometry(0.15, 16, 12), skin);
    const chin = new Mesh(new SphereGeometry(0.13, 12, 8, 0, Math.PI * 2, Math.PI * 0.45, Math.PI * 0.55), beard);
    chin.position.set(0, -0.04, 0.03);
    const hat = new Mesh(new ConeGeometry(0.42, 0.22, 20, 1, true), straw);
    hat.position.y = 0.16;
    const crown = new Mesh(new CylinderGeometry(0.12, 0.15, 0.08, 12), straw);
    crown.position.y = 0.26;
    head.add(face, chin, hat, crown);
    body.add(head);
    // 右手に竿（肩にかつぐ）、左手は腰
    const armR = new Group();
    armR.position.set(-0.3, 0.55, 0);
    const upperR = new Mesh(new CapsuleGeometry(0.075, 0.3, 4, 8), coat);
    upperR.position.y = -0.18;
    armR.add(upperR);
    armR.rotation.set(-0.9, 0, -0.2);
    const pole = new Mesh(new CylinderGeometry(0.018, 0.03, 3.4, 6), rope);
    pole.position.set(0, -0.35, 0.9);
    pole.rotation.x = 1.15;
    armR.add(pole);
    const armL = new Group();
    armL.position.set(0.3, 0.55, 0);
    const upperL = new Mesh(new CapsuleGeometry(0.075, 0.3, 4, 8), coat);
    upperL.position.y = -0.18;
    armL.add(upperL);
    armL.rotation.set(0.1, 0, 0.45);
    body.add(armR, armL);
    // 腰の魚籠
    const creel = new Mesh(new CylinderGeometry(0.13, 0.1, 0.24, 10), straw);
    creel.position.set(0.28, 0.02, -0.06);
    body.add(creel);
    g.add(body);
    for (const part of [g, body, head, armR, armL]) mergeByMaterial(part);
    g.traverse((o) => { if (o instanceof Mesh) o.castShadow = true; });
    root.add(g);
    ticks.push((t) => {
      body.position.y = 0.88 + Math.sin(t * 1.6) * 0.012;
      head.rotation.y = Math.sin(t * 0.4) * 0.35;
      armR.rotation.x = -0.9 + Math.sin(t * 0.9) * 0.05;
    });
    // 沢に舫った小舟（漁師の背中の側 = 沢）
    const boat = new Group();
    const wood = new MeshStandardMaterial({ color: 0x6a4a2c, roughness: 0.85, side: DoubleSide });
    const hull = new Mesh(new CylinderGeometry(0.75, 0.55, 3.6, 14, 1, true, Math.PI * 0.5, Math.PI), wood);
    hull.rotation.x = Math.PI / 2;
    hull.rotation.z = Math.PI;
    hull.scale.set(1, 1, 0.55);
    const seat = new Mesh(new BoxGeometry(1.2, 0.06, 0.3), wood);
    seat.position.set(0, -0.05, 0.3);
    const oar = new Mesh(new CylinderGeometry(0.03, 0.03, 2.4, 6), wood);
    oar.rotation.z = 1.2;
    oar.position.set(0.5, 0.05, -0.4);
    boat.add(hull, seat, oar);
    mergeByMaterial(boat);
    const bx = def.x - Math.sin(def.yaw) * 4.2, bz = def.z - Math.cos(def.yaw) * 4.2;
    const water = groundAt(platforms, bx, bz) + 0.42;
    boat.position.set(bx, water, bz);
    root.add(boat);
    ticks.push((t) => {
      boat.position.y = water + Math.sin(t * 1.3) * 0.04;
      boat.rotation.z = Math.sin(t * 1.1) * 0.05;
    });
  }
  root.userData.tick = (t: number): void => { for (const f of ticks) f(t); };
  return root;
}
