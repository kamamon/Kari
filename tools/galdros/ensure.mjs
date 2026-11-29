// ガルドロスの Hi3D モデル（ゲームが読む GLB）を確かめ、無ければ・古ければ作る（npm run galdros:build）。
// 元のモデル（art-source/monster/galdros/hi3d/galdros_hi3d_review.glb。利用者が Hi3D で作り、ChatGPT が 18 万三角形へ減らしたもの）を、
// tools/galdros/hi3d_build.py が、いまの骨 79 本へ付ける。Python は numpy・scipy・Pillow（ほかの種と同じ環境。合わなければ tools/out/spinegale-venv）。
// 作り直すのは、出力が無い時と、元のモデル・骨の基準の姿勢・道具のどれかが変わった時（tools/out/galdros_hi3d/stamp.json に控える）。
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, '../..');
const out = join(root, 'public/assets/models/monsters/galdros_hi3d.glb');
const stampFile = join(root, 'tools/out/galdros_hi3d/stamp.json');
const inputs = ['art-source/monster/galdros/hi3d/galdros_hi3d_review.glb', 'tools/galdros/rig_rest.json', 'tools/galdros/hi3d_build.py'];
const h = createHash('sha256');
for (const f of inputs) h.update(readFileSync(join(root, f)));
const want = h.digest('hex');
const force = process.argv.includes('--force');
let have = '';
try { have = JSON.parse(readFileSync(stampFile, 'utf8')).inputs; } catch { /* まだ無い */ }
if (!force && existsSync(out) && have === want) process.exit(0);

const run = (exe, args) => {
  const r = spawnSync(exe, args, { stdio: 'inherit', env: { ...process.env, OPENBLAS_NUM_THREADS: '1' } });
  if (r.error || r.status !== 0) throw r.error ?? Error(`${exe} ${args.join(' ')} failed ${r.status}`);
};
const probe = 'import numpy,scipy,PIL';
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
run(py, ['-I', join(here, 'hi3d_build.py')]);
mkdirSync(dirname(stampFile), { recursive: true });
writeFileSync(stampFile, JSON.stringify({ inputs: want, output: createHash('sha256').update(readFileSync(out)).digest('hex') }) + '\n');
