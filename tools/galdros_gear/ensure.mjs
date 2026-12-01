// ガルドロスの装備（岩殻〜輝殻の武器と防具）の形を確かめ、無ければ作る（npm run galdrosgear:build。v0.117.0。D-226）。
//   node tools/galdros_gear/ensure.mjs [--force]
// Python の環境は、ほかの種と同じ（numpy・scipy・Pillow。合わなければ tools/out/spinegale-venv に入れる）。
import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, '../..');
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
run(py, [join(here, 'build.py'), ...(process.argv.includes('--force') ? [] : ['--if-needed'])]);
