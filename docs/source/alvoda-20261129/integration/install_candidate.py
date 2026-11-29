"""Apply only on a dedicated integration branch AFTER Claude reviews. Default dry-run; never pushes.
python integration/install_candidate.py --repo /path/to/Kari [--apply]
Requires original package alongside integration/, source/, data/. Model builds on npm pre hooks.
"""
import argparse,json,shutil,subprocess,sys
from pathlib import Path
P=Path(__file__).resolve().parent;PKG=P.parent
p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,required=True);p.add_argument('--apply',action='store_true');a=p.parse_args();root=a.repo.resolve()
assert (root/'AGENTS.md').is_file() and (root/'public/data/content.json').is_file(),'Kari root required'
if a.apply:
 branch=subprocess.check_output(['git','branch','--show-current'],cwd=root,text=True).strip();assert branch and branch not in ('main','master'),'Use dedicated integration branch';assert not subprocess.check_output(['git','status','--porcelain'],cwd=root,text=True).strip(),'Clean working tree required'
if not (PKG/'data/monsters/alvoda.json').is_file():
 subprocess.run([sys.executable,str(PKG/'source/bake_alvoda.py')],check=True)
write={};copies={}
def js(rel):return json.loads((root/rel).read_text(encoding='utf8'))
def put(rel,obj):write[rel]=json.dumps(obj,ensure_ascii=False,indent=2)+'\n'
def copy(src,dst):assert src.is_file(),src;assert not (root/dst).exists(),f'Already exists: {dst}';copies[dst]=src
def patch(rel,old,new):
 text=write.get(rel,(root/rel).read_text(encoding='utf8'));assert text.count(old)==1,f'Expected anchor once: {rel}: {old}';write[rel]=text.replace(old,new,1)
for rel in ['build_alvoda.py','bake_alvoda.py','ensure_assets.py','blender_prepare.py','validate_alvoda.py']:copy(PKG/'source'/rel,'tools/alvoda/'+rel)
copy(P/'alvodaRig.ts','src/render/alvodaRig.ts')
c=js('public/data/content.json');files=c['files'];names={'actions':'actions/alvoda.json','tracks':'tracks/alvoda.json','curves':'curves_alvoda.json','monsters':'monsters/alvoda.json','quests':'quests_alvoda.json','items':'items_alvoda.json','loot':'loot_alvoda.json','follow':'follow/alvoda.json'}
for kind,rel in names.items():assert rel not in files[kind];files[kind].append(rel);copy(PKG/'data'/rel,'public/data/'+rel)
put('public/data/content.json',c)
b=js('public/data/quest_board.json');new=json.loads((P/'quest_board_entries.json').read_text());assert not any(q['questId'].startswith('quest.alvoda.') for q in b['quests']);b['quests']+=new;put('public/data/quest_board.json',b)
from patch_runtime import patch_runtime
patch_runtime(patch)
copy(P/'alvodaWater.ts','src/game/alvodaWater.ts')
copy(P/'alvodaPoolView.ts','src/render/alvodaPoolView.ts')
copy(P/'alvoda-water.test.ts','tests/alvoda-water.test.ts')
pack=js('package.json');scripts=pack['scripts'];scripts['alvoda:build']='python3 tools/alvoda/ensure_assets.py';scripts['alvoda:bake']='python3 tools/alvoda/bake_alvoda.py --out public/data'
for k in ['predev','prebuild','pretest','preassets:validate']:scripts[k]+=' && npm run alvoda:build'
put('package.json',pack)
print('candidate files:',*sorted(set(write)|set(copies)),sep='\n');print('Manual: bestiary:import --dry / import; register assets and smoke counts; review single-area water hunt, update docs, run acceptance tests.')
if a.apply:
 for dst,src in copies.items():path=root/dst;path.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,path)
 for dst,data in write.items():(root/dst).write_text(data,encoding='utf8')
 # Import catalog via existing supported command after validation, never hand-edit generated registration.
 subprocess.run(['npm','run','bestiary:import','--',str(PKG/'data/bestiary_alvoda.json'),'--dry'],cwd=root,check=True)
 print('Applied candidate files locally; no commit/push. Run the remaining documented acceptance gates.')
else: print('DRY RUN: no file changed')
