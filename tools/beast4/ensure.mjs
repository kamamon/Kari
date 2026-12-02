// ★4 の 4 種と ★5 の緊急のムルガントのモデルを確かめ、無ければ作る（npm run durgand:build など）。--bake を付けると、続けて戦闘データを作り直す（npm run durgand:bake など）。
//   node tools/beast4/ensure.mjs <durgand|nazrok|skorva|balkadon|murgant> [--bake]
// Python の環境は、ほかの種と同じ（tools/frostald/requirements.txt。合わなければ tools/out/spinegale-venv に入れる）。作りは tools/grabog/ensure.mjs と同じ。
import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, '../..');
const species = process.argv[2];
if (!['durgand', 'nazrok', 'skorva', 'balkadon', 'murgant'].includes(species)) throw Error('種を指定する: durgand・nazrok・skorva・balkadon・murgant');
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
run(py, [join(here, 'ensure_assets.py'), species], bake ? { BEAST_BAKE: '1' } : {});
if (bake) {
  run(py, [join(here, 'bake_beast.py'), '--species', species]);
  run(py, [join(here, 'ensure_assets.py'), species]);
}
