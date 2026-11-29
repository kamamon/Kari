// Build rank-3 models with the same Python environment as the existing creatures.
import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHash } from 'node:crypto';
const here=dirname(fileURLToPath(import.meta.url)), root=join(here,'../..');
const bake=process.argv.includes('--bake');
const run=(exe,args)=>{const r=spawnSync(exe,args,{stdio:'inherit',env:{...process.env,OPENBLAS_NUM_THREADS:'1'}});if(r.error||r.status!==0)throw r.error??Error(exe+' failed: '+r.status);};
const valid=exe=>spawnSync(exe,['-c','import numpy,scipy'],{stdio:'ignore'}).status===0;
let py=process.env.PYTHON||(process.platform==='win32'?'python':'python3');
const venv=join(root,'tools/out/spinegale-venv'), exe=join(venv,process.platform==='win32'?'Scripts/python.exe':'bin/python');
const files=['dormeya','gravants'].map(x=>join(root,'public/assets/models/monsters',x+'_game.glb'));
const cache=join(root,'tools/out/rank3.sha256'), hash=createHash('sha256').update(readFileSync(join(here,'build.py'))).digest('hex');
if(!bake&&files.every(existsSync)&&existsSync(cache)&&readFileSync(cache,'utf8')===hash)process.exit(0);
if(existsSync(exe)&&valid(exe))py=exe;
else if(!valid(py)){if(!existsSync(exe)){mkdirSync(dirname(venv),{recursive:true});run(py,['-m','venv',venv]);}py=exe;run(py,['-m','pip','install','-r',join(root,'tools/frostald/requirements.txt')]);}
run(py,[join(here,'build.py'),root,...(bake?['--bake']:[])]);
mkdirSync(dirname(cache),{recursive:true});writeFileSync(cache,hash);
