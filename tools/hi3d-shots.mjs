// Hi3D（Hitem3D。画像から 3D モデルを作る道具）の「Multi-view to 3D」へ入れる画像を作る（v0.94.0。docs/spec.md の 38 章）。
// 遊べるモンスターの体（いまの 3D モデル）と、武器の形（素材ビューアの一覧）を、正面・背面・左・右の 4 方向から撮る。
//   ・平行投影（遠近なし）・4 方向とも同じ縮尺と同じ中心・無地の白い背景・影なし・カメラの側からの均一な光（Hi3D の入力の決まり）
//   ・左 = その物の左の面（頭が画面の左を向く）。右 = 右の面。art-source の設定図（galdros_left_v1 など）と同じ呼び方
// 使い方: npm run build の後で、 CHROME=<chrome> node tools/hi3d-shots.mjs [--only=monsters|weapons] [--list=galdros,alvoda] [--size=2048] [--pose=idle|bind]
// 出力: tools/out/hi3d/monsters/<種>/front.png … と weapons/<武器>/front.png …（リポジトリに入れない）。設定図の写しとまとめは tools/hi3d-pack.py
import { spawn } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { chromium } from 'playwright-core';

const arg = (k, d) => (process.argv.find((a) => a.startsWith(`--${k}=`)) ?? `--${k}=${d}`).split('=')[1];
const OUT = arg('out', new URL('./out/hi3d/', import.meta.url).pathname).replace(/\/?$/, '/');
const SIZE = Number(arg('size', 2048)), ONLY = arg('only', ''), LIST = arg('list', '').split(',').filter(Boolean), POSE = arg('pose', 'idle');
const PORT = 4188, BASE = '/Kari/';
const MONSTERS = [['galdros', 'quest.basin.003'], ['spinegale', 'quest.spinegale.r1'], ['frostald', 'quest.frostald.r1'], ['venolka', 'quest.venolka.r1'], ['borgam', 'quest.borgam.r1'], ['delvas', 'quest.delvas.r1'], ['alvoda', 'quest.alvoda.r1'], ['gravants', 'quest.gravants.r1'], ['grabog', 'quest.grabog.r1'], ['veilarn', 'quest.veilarn.r1'], ['ignavorg', 'quest.ignavorg.r1'], ['aragnel', 'quest.aragnel.r2'], ['narvarg', 'quest.narvarg.r2'], ['durgand', 'quest.durgand.r2'], ['nazrok', 'quest.nazrok.r2'], ['skorva', 'quest.skorva.r2'], ['balkadon', 'quest.balkadon.r2'], ['murgant', 'quest.murgant.r2'], ['lamelzard', 'quest.lamelzard.r2'], ['organos', 'quest.organos.r2']];
// 緊急（v0.110.0）は、★3 の 2 頭の狩猟の後に開く（撮る前に、その達成も書く）
const UNLOCK = ['quest.spinegale.r1.twin', 'quest.lamelzard.r1', 'quest.organos.r1'];   // v0.124.0: ★6 の 2 種の中級は、初級の後
// 素材ビューアの一覧の鍵 → 出力の名前。front = どちらの面を正面にするか（+1 / −1。薄い向きの、どちら側から見るか）
const WEAPONS = [
  ['heavyBlade', 'heavy_blade', 1], ['guardSword', 'guard_blade_sword', 1], ['guardShield', 'guard_blade_shield', 1], ['warMaul', 'war_maul', 1], ['twinBladeR', 'twin_blades', 1],
  ['longBlade', 'long_blade', 1], ['lance', 'long_lance', 1], ['greatShield', 'long_lance_shield', 1], ['bow', 'ring_bow', 1], ['arrow', 'ring_bow_arrow', 1], ['quiver', 'ring_bow_quiver', 1],
  ['huntingHorn', 'hunting_horn', 1], ['gunlance', 'gunlance', 1], ['lightBowgun', 'light_bowgun', 1], ['heavyBowgun', 'heavy_bowgun', 1],
];

/**
 * ページの中で走る: keep の物だけを残して、4 方向から平行投影で撮る。結果（PNG の data URL）は window.__hi3d に置く。
 * o = { scene, renderer, cam（写して使うカメラ）, keep: Object3D[], yaw（物の正面の向き。正面 = (sin, cos)）, at: [x, y, z]（おおよその中心）, span（おおよその大きさの半分 m）, size }
 */
function capture(o) {
  const { scene, renderer } = o;
  const F = [Math.sin(o.yaw), 0, Math.cos(o.yaw)], L = [Math.cos(o.yaw), 0, -Math.sin(o.yaw)];
  for (const c of scene.children) c.visible = o.keep.includes(c);
  for (const k of o.keep) for (let q = k; q; q = q.parent) q.visible = true;
  scene.fog = null;
  if (scene.background?.isColor) scene.background.set(0xffffff);
  // 光: 空からの均一な光と、カメラの側からの光（どの方向も同じ明るさ。影は付けない）
  let hemi = null, sun = null;
  scene.traverse((c) => { if (c.isHemisphereLight) hemi ??= c; else if (c.isDirectionalLight && !c.userData.hi3d) sun ??= c; });
  hemi.visible = true; hemi.color.set(0xffffff); hemi.groundColor.set(0xa8a8a8); hemi.intensity = o.hemi ?? 1.5;
  let head = scene.children.find((c) => c.userData.hi3d);
  if (!head) { head = sun.clone(); head.userData.hi3d = true; head.castShadow = false; scene.add(head, head.target); }
  head.visible = true; head.color.set(0xffffff); head.intensity = o.head ?? 1.6;
  const cam = o.cam.clone();
  cam.matrixAutoUpdate = true;
  const pix = document.createElement('canvas');
  const shoot = (dir, C, S, N) => {
    const D = 120;
    cam.position.set(C[0] + dir[0] * D, C[1] + dir[1] * D, C[2] + dir[2] * D);
    cam.up.set(0, 1, 0);
    cam.lookAt(C[0], C[1], C[2]);
    cam.updateMatrixWorld(true);
    cam.projectionMatrix.makeOrthographic(-S, S, S, -S, D - 60, D + 60);
    cam.projectionMatrixInverse.copy(cam.projectionMatrix).invert();
    head.position.set(C[0] + dir[0] * D, C[1] + dir[1] * D + D * 0.35, C[2] + dir[2] * D);
    head.target.position.set(C[0], C[1], C[2]);
    head.target.updateMatrixWorld(true);
    head.updateMatrixWorld(true);
    renderer.setRenderTarget(null);
    renderer.setPixelRatio(1);
    renderer.setSize(N, N, false);
    renderer.render(scene, cam);
    pix.width = pix.height = N;
    const g = pix.getContext('2d', { willReadFrequently: true });
    g.drawImage(renderer.domElement, 0, 0);
    return g;
  };
  // 1 回目（粗く）: 白でない所の範囲から、物の大きさと中心を測る（画面の右 = dir × 上）
  const bounds = (g, N) => {
    const d = g.getImageData(0, 0, N, N).data;
    let x0 = N, x1 = -1, y0 = N, y1 = -1;
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const i = (y * N + x) * 4; if (d[i] < 246 || d[i + 1] < 246 || d[i + 2] < 246) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; } }
    return x1 < 0 ? null : [x0, x1 + 1, y0, y1 + 1];
  };
  const N0 = 512, S0 = o.span, C0 = o.at;
  const unit = (p) => (p / N0 - 0.5) * 2 * S0;
  const bf = bounds(shoot(F, C0, S0, N0), N0), bl = bounds(shoot(L, C0, S0, N0), N0);
  if (!bf || !bl) return { error: 'nothing drawn' };
  // 正面: 画面の右 = 物の左（L）。左の面: 画面の右 = 物の後ろ（−F）
  const l = [unit(bf[0]), unit(bf[1])], yA = [-unit(bf[3]), -unit(bf[2])], f = [-unit(bl[1]), -unit(bl[0])], yB = [-unit(bl[3]), -unit(bl[2])];
  const y = [Math.min(yA[0], yB[0]), Math.max(yA[1], yB[1])];
  const mid = (r) => (r[0] + r[1]) / 2, len = (r) => r[1] - r[0];
  const C = [C0[0] + L[0] * mid(l) + F[0] * mid(f), C0[1] + mid(y), C0[2] + L[2] * mid(l) + F[2] * mid(f)];
  const S = Math.max(len(l), len(f), len(y)) / 2 / (o.fill ?? 0.82);
  const out = {};
  for (const [name, dir] of [['front', F], ['back', [-F[0], 0, -F[2]]], ['left', L], ['right', [-L[0], 0, -L[2]]]]) { shoot(dir, C, S, o.size); out[name] = pix.toDataURL('image/png'); }
  // 斜め前（左前 35°・上 18°）: 1 枚だけで作る時（Image to 3D）用。4 方向とは別の縮尺（全体が入る大きさ）
  const az = (35 * Math.PI) / 180, el = (18 * Math.PI) / 180;
  const q = [(F[0] * Math.cos(az) + L[0] * Math.sin(az)) * Math.cos(el), Math.sin(el), (F[2] * Math.cos(az) + L[2] * Math.sin(az)) * Math.cos(el)];
  // 粗く撮って、写った範囲から、中心と大きさを合わせる（カメラの右 = 行列の 1 列目、上 = 2 列目）
  const Sq = Math.hypot(len(l), len(f), len(y)) / 2 / 0.9, bq = bounds(shoot(q, C, Sq, N0), N0);
  if (bq) {
    const e = cam.matrixWorld.elements, un = (p) => (p / N0 - 0.5) * 2 * Sq;
    const u = [un(bq[0]), un(bq[1])], w = [-un(bq[3]), -un(bq[2])];
    const Cq = [C[0] + e[0] * mid(u) + e[4] * mid(w), C[1] + e[1] * mid(u) + e[5] * mid(w), C[2] + e[2] * mid(u) + e[6] * mid(w)];
    shoot(q, Cq, Math.max(len(u), len(w)) / 2 / (o.fill ?? 0.82), o.size);
    out.quarter = pix.toDataURL('image/png');
  }
  window.__hi3d = out;
  return { center: C.map((v) => +v.toFixed(3)), half: +S.toFixed(3), width: +len(l).toFixed(2), length: +len(f).toFixed(2), height: +len(y).toFixed(2), metersPerPixel: +((2 * S) / o.size).toFixed(5) };
}

const server = spawn(process.execPath, ['node_modules/vite/bin/vite.js', 'preview', '--port', String(PORT), '--strictPort', '--base', BASE], { stdio: 'pipe' });
await new Promise((resolve, reject) => { const t = setTimeout(() => reject(new Error('preview が起動しない')), 20000); server.stdout.on('data', (d) => String(d).includes('Local') && (clearTimeout(t), resolve())); });
const browser = await chromium.launch({ executablePath: process.env.CHROME, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const save = async (page, dir, meta) => {
  mkdirSync(dir, { recursive: true });
  for (const name of ['front', 'back', 'left', 'right', 'quarter']) {
    const url = await page.evaluate((k) => window.__hi3d[k], name);
    if (!url) continue;
    writeFileSync(`${dir}/${name}.png`, Buffer.from(url.slice(url.indexOf(',') + 1), 'base64'));
  }
  writeFileSync(`${dir}/size.json`, JSON.stringify(meta, null, 1) + '\n');
};
const report = {};
try {
  if (ONLY !== 'weapons') {
    const page = await (await browser.newContext({ viewport: { width: 844, height: 390 }, deviceScaleFactor: 1 })).newPage();
    page.on('pageerror', (e) => console.log('page error:', String(e).slice(0, 300)));
    await page.goto(`http://localhost:${PORT}${BASE}?hunt=arena&hub=menu`);
    await page.waitForSelector('#boot-start:not([hidden])', { timeout: 30000 });
    await page.click('#boot-start');
    await page.waitForFunction(() => !!window.__vh && !document.getElementById('base').hidden, null, { timeout: 30000 });
    // 依頼は、前の依頼の達成で開く（この検査用の保存に、達成を書く。ブラウザの保存は、この実行の中だけ）
    await page.evaluate(async (quests) => { for (const [i, q] of quests.entries()) await window.__vh.save.settle({ runId: 'hi3d-' + i, questId: q, money: 0, items: [] }); }, [...UNLOCK, ...MONSTERS.map((m) => m[1])]);
    for (const [key, quest] of MONSTERS) {
      if (LIST.length && !LIST.includes(key)) continue;
      await page.evaluate((q) => window.__vh.startHunt(q), quest);
      await page.waitForFunction((id) => {
        const v = window.__vh, m = v.sim?.monsters?.[0];
        if (!m || m.def.id !== id || v.sim.tick <= 5 || !v.view.monsterRig?.root.visible) return false;
        let n = 0;
        v.view.monsterRig.root.traverse((c) => { if (c.isMesh && c.visible && c.geometry?.attributes?.position?.count > 100) n++; });
        return n > 0;
      }, `monster.${key}`, { timeout: 240000, polling: 500 });
      // 気づいて、動かない。狩人は、正面のずっと先（目で追う向き = まっすぐ前）。戦闘の計算は止める
      await page.evaluate(() => {
        const v = window.__vh, s = v.sim, m = s.monsters[0], p = s.player;
        m.aware = true; m.aiEnabled = false; m.pendingRoar = false; m.action = null; m.cooldown = 99999; m.staggerTicks = 0;
        p.pos = { x: m.pos.x + Math.sin(m.yaw) * 30, y: 0, z: m.pos.z + Math.cos(m.yaw) * 30 }; p.prevPos = { ...p.pos };
      });
      // 立ち姿へ落ち着くまで（描画が 12 回りする）
      await page.evaluate(() => new Promise((r) => { let k = 0; const f = () => (++k > 12 ? r() : requestAnimationFrame(f)); requestAnimationFrame(f); }));
      const meta = await page.evaluate(({ src, pose, size }) => {
        const capture = new Function(`return (${src})`)();
        const v = window.__vh, m = v.sim.monsters[0], rig = v.view.monsterRig;
        // bind = 骨を、モデルの元の姿（動きを当てる前）へ戻して撮る（専用のモデルの種だけ）
        if (pose === 'bind') rig.root.traverse((c) => { if (c.isSkinnedMesh) c.skeleton.pose(); });
        rig.root.updateMatrixWorld(true);
        return capture({ scene: v.view.scene, renderer: v.view.renderer, cam: v.view.cam.camera, keep: [rig.root], yaw: m.yaw, at: [m.pos.x, m.pos.y + 3, m.pos.z], span: 17, size });
      }, { src: capture.toString(), pose: POSE, size: SIZE });
      if (meta.error) { console.log(key, meta.error); continue; }
      await save(page, `${OUT}monsters/${key}`, { subject: `monster.${key}`, pose: POSE, pixels: SIZE, ...meta });
      report[key] = meta;
      console.log(key, JSON.stringify(meta));
    }
    await page.context().close();
  }
  if (ONLY !== 'monsters') {
    const page = await (await browser.newContext({ viewport: { width: 844, height: 390 }, deviceScaleFactor: 1 })).newPage();
    page.on('pageerror', (e) => console.log('page error:', String(e).slice(0, 300)));
    await page.goto(`http://localhost:${PORT}${BASE}viewer.html?subject=weapons&shapes=0&bones=0`);
    await page.waitForFunction(() => !!window.__viewer?.renderer && Object.values(window.__viewer.rack).every((w) => w.art.every((a) => a.done || a.failed || a.ok !== undefined || true)), null, { timeout: 60000 });
    await page.waitForTimeout(4000);
    for (const [key, name, face] of WEAPONS) {
      if (LIST.length && !LIST.includes(name) && !LIST.includes(key)) continue;
      const meta = await page.evaluate(({ src, key, face, size }) => {
        const capture = new Function(`return (${src})`)();
        const V = window.__viewer, g = V.rack[key].group;
        V.scene.updateMatrixWorld(true);
        // 形の範囲（頂点から）: 薄い向きが、正面と背面
        let lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
        g.traverse((c) => {
          const p = c.isMesh && c.geometry?.attributes?.position;
          if (!p) return;
          const e = c.matrixWorld.elements;
          for (let i = 0; i < p.count; i++) {
            const x = p.getX(i), y = p.getY(i), z = p.getZ(i);
            const w = [e[0] * x + e[4] * y + e[8] * z + e[12], e[1] * x + e[5] * y + e[9] * z + e[13], e[2] * x + e[6] * y + e[10] * z + e[14]];
            for (let k = 0; k < 3; k++) { if (w[k] < lo[k]) lo[k] = w[k]; if (w[k] > hi[k]) hi[k] = w[k]; }
          }
        });
        const thinX = hi[0] - lo[0] < hi[2] - lo[2];
        const yaw = (thinX ? Math.PI / 2 : 0) + (face < 0 ? Math.PI : 0);
        const at = [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2];
        const span = Math.max(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]) * 0.75 + 0.2;
        // 一覧の入れ物（rack）ごと残して、ほかの武器を消す
        const rack = g.parent;
        for (const c of rack.children) c.visible = c === g;
        const r = capture({ scene: V.scene, renderer: V.renderer, cam: V.camera, keep: [rack], yaw, at, span, size, fill: 0.8 });
        for (const c of rack.children) c.visible = true;
        return r;
      }, { src: capture.toString(), key, face, size: SIZE });
      if (meta.error) { console.log(name, meta.error); continue; }
      await save(page, `${OUT}weapons/${name}`, { subject: name, viewerKey: key, pixels: SIZE, ...meta });
      report[name] = meta;
      console.log(name, JSON.stringify(meta));
    }
    await page.context().close();
  }
} finally { await browser.close(); server.kill(); }
