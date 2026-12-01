// 海戦（v0.114.0。D-223。docs/spec.md の 49 章）の物を、Hi3D（画像から 3D を作る道具）へ入れる画像にする（v0.115.0）。
// いまの手続きで作った形（src/render/navalView.ts）を、tools/hi3d-shots.mjs と同じ決まりで撮る:
//   平行投影・どの向きも同じ縮尺と中心・無地の白い背景・影なし・カメラの側からの均一な光。
//   左 = その物の左の面（頭・舳先が画面の左を向く）。右 = 右の面。ほかに上と、斜め前（左前・少し上）を足す。
// 撮る物: ship（船）・aldoid（渦鰭竜アルドイドの全身）・aldoid_head（頭の寄り）・islet（岩の小島）・cannon（舷側の大砲）・ballista（舳先の槍と弩）・charge（爆雷の樽）
// 使い方: npm run build の後で、 CHROME=<chrome> node tools/naval/hi3d-shots.mjs [--size=2048] [--list=ship,aldoid]
// 出力: tools/out/hi3d/naval/<物>/front.png …（リポジトリに入れない）。まとめと一覧の絵は tools/naval/hi3d-pack.py
import { spawn } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { chromium } from 'playwright-core';

const arg = (k, d) => (process.argv.find((a) => a.startsWith(`--${k}=`)) ?? `--${k}=${d}`).split('=')[1];
const OUT = new URL('../out/hi3d/naval/', import.meta.url).pathname;
const SIZE = Number(arg('size', 2048));
const LIST = arg('list', '').split(',').filter(Boolean);
const PORT = 4189, BASE = '/Kari/';
const ITEMS = ['ship', 'aldoid', 'aldoid_head', 'islet', 'cannon', 'ballista', 'charge'];
const VIEWS = ['front', 'back', 'left', 'right', 'top', 'three_quarter'];

const server = spawn(process.execPath, ['node_modules/vite/bin/vite.js', 'preview', '--port', String(PORT), '--strictPort', '--base', BASE], { stdio: 'pipe' });
await new Promise((resolve, reject) => { const t = setTimeout(() => reject(new Error('preview が起動しない')), 20000); server.stdout.on('data', (d) => String(d).includes('Local') && (clearTimeout(t), resolve())); });
const browser = await chromium.launch({ executablePath: process.env.CHROME ?? '/usr/bin/google-chrome', args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
  page.on('pageerror', (e) => console.error('PAGEERROR', e.message));
  await page.goto(`http://localhost:${PORT}${BASE}`);
  await page.waitForSelector('#boot-start:not([hidden])', { timeout: 120000 });
  await page.click('#boot-start');
  await page.waitForFunction(() => !!window.__vh, null, { timeout: 60000 });
  // 海へ出て、simulation と描画の毎フレームを止める（ここからは撮るためだけに描く）
  await page.evaluate(() => {
    const a = window.__vh, nm = a.naval;
    nm.depart(a.content.naval.hunts[0]);
    nm.frame = () => {};
    nm.hud.hidden = true;
  });
  await page.waitForTimeout(500);
  for (const item of ITEMS) {
    if (LIST.length && !LIST.includes(item)) continue;
    const shots = await page.evaluate(([item, N, VIEWS]) => {
      const a = window.__vh, v = a.naval.view, sim = a.naval.sim, scene = v.scene, renderer = v.renderer;
      v.refPose = true;
      v.time = 1.3;
      // アルドイド: まっすぐ伸ばした体（頭 = +Z、体の中心が原点、背が上）
      const L = sim.mdef.length, n = sim.mon.nodes.length;
      const nodes = sim.mon.nodes.map((p, i) => ({ ...p, x: 0, y: 0, z: L / 2 - (i / (n - 1)) * L }));
      sim.mon.yaw = 0; sim.mon.state = 'swim'; sim.mon.enraged = false;
      for (const k of Object.keys(sim.mon.parts)) sim.mon.parts[k].broken = false;
      v.curNodes = nodes; v.prevNodes = nodes; v.renderNodes = nodes;
      v.updateBeast(0.016);
      // 船: 原点・舳先 = +Z・水平。帆は張った形、槍と樽は全部見せる
      sim.ship.speed = 0; sim.ship.rudder = 0; sim.ship.charges = 10; sim.ship.spearAt = 0; sim.ship.lastHitTick = -9999;
      v.updateShip(0, 0, 0, 0.016);
      const sg = v.ship.group;
      sg.position.set(0, 0, 0); sg.quaternion.identity(); sg.rotation.set(0, 0, 0); sg.updateMatrixWorld(true);
      v.ship.spear.visible = true;
      for (const b of v.ship.barrels) b.visible = true;
      for (const c of v.ship.cannons) c.mesh.position.x = c.rest;
      // 撮る物
      const extra = [];
      const solo = (obj) => { const c = obj.clone(true); c.position.set(0, 0, 0); c.rotation.set(0, 0, 0); c.quaternion.identity(); c.scale.set(1, 1, 1); c.visible = true; c.traverse((o) => { o.visible = true; }); scene.add(c); extra.push(c); return c; };
      let keep = [], focus = null, front = 0;
      if (item === 'ship') keep = [sg];
      else if (item === 'aldoid') keep = [v.beast.group];
      else if (item === 'aldoid_head') {
        // 頭だけ（胴・鰭は隠す）
        keep = [v.beast.group]; focus = v.beast.head;
        for (const c of v.beast.group.children) if (c !== v.beast.head) { c.userData.hid = c.visible; c.visible = false; }
      }
      else if (item === 'islet') {
        const isl = scene.children.find((c) => c.isMesh && c.material?.flatShading);
        const c = solo(isl); keep = [c];
      } else if (item === 'cannon') {
        // 大砲は、向きを戻すと砲口が +X。正面 = 砲口の向き
        const c = solo(v.ship.cannons.find((x) => x.side === 1).mesh); keep = [c]; front = Math.PI / 2;
      } else if (item === 'ballista') {
        const g = new sg.constructor();
        const bow = sg.children.filter((c) => c.position.z > 5.6 && c.position.z < 7.6 && Math.abs(c.position.x) < 1.2 && c.position.y > 1.5);
        for (const b of bow) { const c = b.clone(true); c.visible = true; g.add(c); }
        g.position.set(0, -bow[0].position.y, -6.3);
        const wrap = new sg.constructor(); wrap.add(g); scene.add(wrap); extra.push(wrap); keep = [wrap];
      } else if (item === 'charge') { const c = solo(v.ship.barrels[0]); keep = [c]; }
      // 残すもの以外を隠す（空・海・粒・警告も）
      const vis = new Map();
      for (const c of scene.children) { vis.set(c, c.visible); c.visible = keep.includes(c) || !!c.isLight; }
      scene.fog = null;
      const bg = scene.background; scene.background = bg.clone().set(0xffffff);
      // 光: 空からの均一な光 + カメラの側からの光
      let hemi = null, sun = null;
      scene.traverse((c) => { if (c.isHemisphereLight) hemi ??= c; else if (c.isDirectionalLight) sun ??= c; });
      const hemiState = [hemi.color.getHex(), hemi.groundColor.getHex(), hemi.intensity];
      hemi.color.set(0xffffff); hemi.groundColor.set(0xb0b0b0); hemi.intensity = 1.6;
      const sunState = [sun.position.clone(), sun.target.position.clone(), sun.intensity, sun.castShadow];
      sun.intensity = 1.5; sun.castShadow = false;
      // 中心と大きさ（全部の向きで同じ）
      scene.updateMatrixWorld(true);
      const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
      const target = focus ?? null;
      const roots = target ? [target] : keep;
      for (const r of roots) r.traverse((o) => {
        if (!o.isMesh || !o.visible || !o.geometry) return;
        o.geometry.computeBoundingBox();
        const bb = o.geometry.boundingBox; o.updateMatrixWorld(true);
        for (let i = 0; i < 8; i++) {
          const p = o.position.clone().set(i & 1 ? bb.max.x : bb.min.x, i & 2 ? bb.max.y : bb.min.y, i & 4 ? bb.max.z : bb.min.z).applyMatrix4(o.matrixWorld);
          min[0] = Math.min(min[0], p.x); min[1] = Math.min(min[1], p.y); min[2] = Math.min(min[2], p.z);
          max[0] = Math.max(max[0], p.x); max[1] = Math.max(max[1], p.y); max[2] = Math.max(max[2], p.z);
        }
      });
      const C = [(min[0] + max[0]) / 2, (min[1] + max[1]) / 2, (min[2] + max[2]) / 2];
      const S = Math.max(max[0] - min[0], max[1] - min[1], max[2] - min[2]) / 2 * 1.08;
      const cam = v.camera.clone();
      const out = {};
      const F = [Math.sin(front), 0, Math.cos(front)], Lf = [Math.cos(front), 0, -Math.sin(front)];
      const dirs = {
        front: F, back: [-F[0], 0, -F[2]], left: Lf, right: [-Lf[0], 0, -Lf[2]], top: [0, 1, 0],
        three_quarter: (() => { const d = [F[0] + Lf[0], 0.75, F[2] + Lf[2]]; const l = Math.hypot(...d); return d.map((x) => x / l); })(),
      };
      const D = Math.max(200, S * 4);
      for (const name of VIEWS) {
        const dir = dirs[name];
        cam.position.set(C[0] + dir[0] * D, C[1] + dir[1] * D, C[2] + dir[2] * D);
        if (name === 'top') cam.up.set(F[0], 0, F[2]); else cam.up.set(0, 1, 0);
        cam.lookAt(C[0], C[1], C[2]);
        cam.updateMatrixWorld(true);
        cam.projectionMatrix.makeOrthographic(-S, S, S, -S, D - S * 3, D + S * 3);
        cam.projectionMatrixInverse.copy(cam.projectionMatrix).invert();
        sun.position.set(C[0] + dir[0] * D + (name === 'top' ? F[0] * D * 0.3 : 0), C[1] + dir[1] * D + D * 0.35, C[2] + dir[2] * D);
        sun.target.position.set(C[0], C[1], C[2]); sun.target.updateMatrixWorld(true); sun.updateMatrixWorld(true);
        renderer.setRenderTarget(null);
        renderer.setPixelRatio(1);
        renderer.setSize(N, N, false);
        renderer.render(scene, cam);
        out[name] = renderer.domElement.toDataURL('image/png');
      }
      // 元に戻す
      for (const [c, on] of vis) c.visible = on;
      for (const e of extra) scene.remove(e);
      for (const c of v.beast.group.children) if ('hid' in c.userData) { c.visible = c.userData.hid; delete c.userData.hid; }
      scene.background = bg;
      hemi.color.setHex(hemiState[0]); hemi.groundColor.setHex(hemiState[1]); hemi.intensity = hemiState[2];
      sun.position.copy(sunState[0]); sun.target.position.copy(sunState[1]); sun.intensity = sunState[2]; sun.castShadow = sunState[3];
      return { out, size: [max[0] - min[0], max[1] - min[1], max[2] - min[2]] };
    }, [item, SIZE, VIEWS]);
    mkdirSync(`${OUT}${item}`, { recursive: true });
    for (const [name, url] of Object.entries(shots.out)) writeFileSync(`${OUT}${item}/${name}.png`, Buffer.from(url.split(',')[1], 'base64'));
    writeFileSync(`${OUT}${item}/size.json`, JSON.stringify({ widthX: +shots.size[0].toFixed(2), heightY: +shots.size[1].toFixed(2), lengthZ: +shots.size[2].toFixed(2) }) + '\n');
    console.log(item, shots.size.map((x) => x.toFixed(2)).join(' × '), 'm');
  }
} finally {
  await browser.close();
  server.kill();
}
