// デルヴァスのモデルを確かめ、無ければ作る（npm run delvas:build）。v0.103.0 から、続けて Hi3D の体（delvas_hi3d.glb）も（--force で必ず作り直す）。--bake を付けると、続けて戦闘データを作り直す（npm run delvas:bake）。
// Python の環境は、フロストアルド・ヴェノルカと同じ（tools/frostald/requirements.txt。合わなければ tools/out/spinegale-venv に入れる）。
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, '../..');
const bake = process.argv.includes('--bake');
const run = (exe, args, env = {}) => {
  const r = spawnSync(exe, args, { stdio: 'inherit', env: { ...process.env, OPENBLAS_NUM_THREADS: '1', ...env } });
  if (r.error || r.status !== 0) throw r.error ?? Error(`${exe} ${args.join(' ')} failed ${r.status}`);
};
const probe = 'import numpy,scipy,PIL,skimage';
const valid = (exe) => spawnSync(exe, ['-c', probe], { stdio: 'ignore' }).status === 0;
let py = process.env.PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
const venv = join(root, 'tools/out/spinegale-venv');
const exe = join(venv, process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python');
if (existsSync(exe) && valid(exe)) py = exe;
else if (!valid(py)) {
  if (!existsSync(exe)) {
    mkdirSync(dirname(venv), { recursive: true });
    run(py, ['-m', 'venv', venv]);
  }
  py = exe;
  run(py, ['-m', 'pip', 'install', '-r', join(root, 'tools/frostald/requirements.txt')]);
  run(py, ['-c', probe]);
}
// 作り直す時は、戦闘データとモデルの照合を後に回す（動きの長さを変えた時に、古いデータで止まらないように）
run(py, [join(here, 'ensure_assets.py')], bake ? { DELVAS_BAKE: '1' } : {});
if (bake) {
  run(py, [join(here, 'bake_delvas.py')]);
  run(py, [join(here, 'ensure_assets.py')]);
}

// Hi3D の体（v0.103.0。D-212）: 利用者の Hi3D のモデルを、上の delvas_game.glb の骨と動きへ付ける（tools/delvas/hi3d_build.py）。
// 作り直すのは、出力が無い時と、元のモデル・道具・delvas_game.glb のどれかが変わった時（tools/out/delvas/hi3d_stamp.json に控える）。
const game = join(root, 'public/assets/models/monsters/delvas_game.glb');
const hi3d = join(root, 'public/assets/models/monsters/delvas_hi3d.glb');
const stampFile = join(root, 'tools/out/delvas/hi3d_stamp.json');
const h = createHash('sha256');
for (const f of ['art-source/monster/delvas/hi3d/delvas_hi3d_review.glb', 'tools/delvas/hi3d_build.py']) h.update(readFileSync(join(root, f)));
h.update(readFileSync(game));
const want = h.digest('hex');
let have = '';
try { have = JSON.parse(readFileSync(stampFile, 'utf8')).inputs; } catch { /* まだ無い */ }
if (process.argv.includes('--force') || !existsSync(hi3d) || have !== want) {
  run(py, ['-I', join(here, 'hi3d_build.py')]);
  mkdirSync(dirname(stampFile), { recursive: true });
  writeFileSync(stampFile, JSON.stringify({ inputs: want, output: createHash('sha256').update(readFileSync(hi3d)).digest('hex') }) + '\n');
}
