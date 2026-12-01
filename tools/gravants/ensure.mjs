// 石鎧獣グラバンツのモデル（public/assets/models/monsters/gravants_hi3d.glb・gravants_hi3d_game.glb）を確かめ、無ければ・元か道具が変わっていれば作る
// （npm run gravants:build。dev・build・test・assets:validate の前に走る）。--bake を付けると、戦闘データ（public/data の gravants）も書き直す（npm run gravants:bake）。
// Python の環境は、フロストアルドと同じ（numpy・scipy・Pillow。合わなければ tools/out/spinegale-venv に入れる）。
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, '../..');
const bake = process.argv.includes('--bake');
const force = process.argv.includes('--force');
const run = (exe, args) => {
  const r = spawnSync(exe, args, { stdio: 'inherit', env: { ...process.env, OPENBLAS_NUM_THREADS: '1' } });
  if (r.error || r.status !== 0) throw r.error ?? Error(`${exe} ${args.join(' ')} failed ${r.status}`);
};
const probe = 'import numpy,scipy,PIL';
const valid = (exe) => spawnSync(exe, ['-c', probe], { stdio: 'ignore' }).status === 0;
const outs = ['gravants_hi3d.glb', 'gravants_hi3d_game.glb'].map((f) => join(root, 'public/assets/models/monsters', f));
const inputs = ['tools/gravants/build.py', 'tools/gaitkit.py', 'art-source/monster/gravants/hi3d/gravants_hi3d_mesh.npz', 'art-source/monster/gravants/hi3d/gravants_hi3d_game_mesh.npz']
  .map((f) => join(root, f));
const stampFile = join(root, 'tools/out/gravants/stamp.json');
const hash = createHash('sha256');
for (const f of inputs) hash.update(readFileSync(f));
const stamp = hash.digest('hex');
if (!bake && !force && outs.every(existsSync) && existsSync(stampFile) && readFileSync(stampFile, 'utf8') === stamp) process.exit(0);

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
}
run(py, [join(here, 'build.py'), ...(bake ? ['--bake'] : [])]);
mkdirSync(dirname(stampFile), { recursive: true });
writeFileSync(stampFile, stamp);
