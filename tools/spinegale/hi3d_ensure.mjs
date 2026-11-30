// スパインゲイルの Hi3D モデル（ゲームが読む GLB）を確かめ、無ければ・古ければ作る（npm run spinegale:build の後半。v0.101.0。docs/spec.md の 41 章）。
// 元のモデル（art-source/monster/spinegale/hi3d/spinegale_hi3d_source.glb。利用者が Hi3D で作った Hi3D-2.glb を、18 万三角形・絵 2K へ減らしたもの）を、
// tools/spinegale/hi3d_build.py が、これまでの体（spinegale_v3_game.glb。tools/spinegale/ensure.mjs が先に作る）の骨 77 本と 53 の動きへ付ける。
// Python は numpy・scipy・Pillow（ほかの種と同じ環境。合わなければ tools/out/spinegale-venv）。
// 作り直すのは、出力が無い時と、元のモデル・これまでの体・道具のどれかが変わった時（tools/out/spinegale_hi3d/stamp.json に控える）。
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, '../..');
const out = join(root, 'public/assets/models/monsters/spinegale_hi3d.glb');
const stampFile = join(root, 'tools/out/spinegale_hi3d/stamp.json');
const inputs = ['art-source/monster/spinegale/hi3d/spinegale_hi3d_source.glb', 'public/assets/models/monsters/spinegale_v3_game.glb', 'tools/spinegale/hi3d_build.py'];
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
  run(py, ['-m', 'pip', 'install', '-r', join(here, 'requirements.txt')]);
  run(py, ['-c', probe]);
}
run(py, ['-I', join(here, 'hi3d_build.py')]);
mkdirSync(dirname(stampFile), { recursive: true });
writeFileSync(stampFile, JSON.stringify({ inputs: want, output: createHash('sha256').update(readFileSync(out)).digest('hex') }) + '\n');
