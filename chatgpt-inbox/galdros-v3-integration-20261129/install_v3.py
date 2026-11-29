#!/usr/bin/env python3
"""Install the exact approved Galdros V3 GLB and an opt-in renderer on a working branch.
No change to main, combat data, save data or legacy GaldrosRig. Default is dry-run.
"""
from pathlib import Path
import argparse, hashlib, json, struct, subprocess, zipfile

EXPECTED = "c31614de5957fa57ca792d5834cc77e0cfcea660bc8092013d4af1ef47ac5301"
SIZE = 28866980
P = Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument("--repo", type=Path, default=Path.cwd())
ap.add_argument("--asset", type=Path, required=True, help="approved GLB or Galdros_V3_game_asset.zip")
ap.add_argument("--apply", action="store_true")
a = ap.parse_args()
root = a.repo.resolve()
asset = a.asset.resolve()
if asset.suffix.lower() == ".zip":
    with zipfile.ZipFile(asset) as z:
        names = [n for n in z.namelist() if Path(n).name == "galdros_v3.glb" and not n.endswith("/")]
        if len(names) != 1 or z.getinfo(names[0]).file_size != SIZE:
            raise SystemExit("exactly one approved-size galdros_v3.glb is required")
        raw = z.read(names[0])
else:
    raw = asset.read_bytes()
if len(raw) != SIZE or hashlib.sha256(raw).hexdigest() != EXPECTED:
    raise SystemExit("approved V3 hash/size mismatch; nothing written")
magic, version, length = struct.unpack_from("<4sII", raw)
n, kind = struct.unpack_from("<I4s", raw, 12)
if (magic, version, length, kind) != (b"glTF", 2, SIZE, b"JSON"):
    raise SystemExit("invalid GLB")
g = json.loads(raw[20:20+n])
clips = {x["name"]: x["extras"]["durationTicks"] for x in g["animations"]}
if len(clips) != 39 or len(g["skins"][0]["joints"]) != 79:
    raise SystemExit("unexpected V3 structure")
actions = []
for f in ("galdros.json", "galdros_ext.json"):
    actions.extend(json.loads((root/"public/data/actions"/f).read_text())["actions"])
bad = [(x["actionId"], x["clip"], x["durationTicks"], clips.get(x["clip"])) for x in actions
       if x["durationTicks"] != clips.get(x["clip"])]
if bad:
    raise SystemExit("action clip duration mismatch: " + repr(bad))

def replace(s, old, new):
    if s.count(new) == 1: return s
    if s.count(old) == 1: return s.replace(old, new, 1)
    raise SystemExit("source anchor changed; review manually: " + old[:150])
view = root/"src/render/view.ts"
app = root/"src/app.ts"
v = view.read_text()
v = replace(v, "import { GaldrosRig } from './galdrosRig';",
    "import { GaldrosRig } from './galdrosRig';\nimport { GaldrosV3Rig, galdrosV3Mode } from './galdrosV3Rig';")
v = replace(v, "const rig: MonsterRig = m.def.id === 'monster.venolka'",
    "const galdrosMode = galdrosV3Mode();\n    const rig: MonsterRig = m.def.id === 'monster.venolka'")
v = replace(v, "m.def.id === 'monster.galdros' ? new GaldrosRig(ids) : new DummyRig(ids);",
    "m.def.id === 'monster.galdros' ? (galdrosMode ? new GaldrosV3Rig(ids, galdrosMode) : new GaldrosRig(ids)) : new DummyRig(ids);")
s = app.read_text()
s = replace(s, "import { preloadVenolka } from './render/venolkaRig';",
    "import { preloadVenolka } from './render/venolkaRig';\nimport { preloadGaldrosV3, galdrosV3Mode } from './render/galdrosV3Rig';")
s = replace(s, "if (quest.targetMonsterId === 'monster.spinegale' || quest.targetMonsterId === 'monster.frostald' || quest.targetMonsterId === 'monster.venolka') {",
    "if (quest.targetMonsterId === 'monster.spinegale' || quest.targetMonsterId === 'monster.frostald' || quest.targetMonsterId === 'monster.venolka' || (quest.targetMonsterId === 'monster.galdros' && galdrosV3Mode())) {")
s = replace(s, "void (quest.targetMonsterId==='monster.venolka'?preloadVenolka():quest.targetMonsterId==='monster.frostald'?preloadFrostald():preloadSpinegale()).then(async()=>{",
    "void (quest.targetMonsterId==='monster.galdros'?preloadGaldrosV3():quest.targetMonsterId==='monster.venolka'?preloadVenolka():quest.targetMonsterId==='monster.frostald'?preloadFrostald():preloadSpinegale()).then(async()=>{")
dst = root/"public/assets/models/monsters/galdros_v3.glb"
adapter = root/"src/render/galdrosV3Rig.ts"
ts = (P/"galdrosV3Rig.ts").read_text()
for path, data in ((dst, raw), (adapter, ts.encode())):
    if path.exists() and path.read_bytes() != data:
        raise SystemExit("refusing to overwrite a different existing file: " + str(path))
print("Approved GLB SHA256 OK:", EXPECTED)
print(f"Live actions checked: {len(actions)}; unique action clips: {len(set(x['clip'] for x in actions))}; model clips: {len(clips)}")
print("Will install:", dst, adapter, view, app, sep="\n  ")
if not a.apply:
    print("DRY RUN: no writes")
else:
    branch = subprocess.check_output(["git","-C",str(root),"branch","--show-current"], text=True).strip()
    if not branch or branch in ("main","master","gh-pages"):
        raise SystemExit("use a non-public working branch, not main/master/gh-pages")
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(raw)
    adapter.write_text(ts)
    view.write_text(v)
    app.write_text(s)
    print("Installed on",branch,"; run npm ci, npm run typecheck, npm run test, npm run build, browser smoke and acceptance tests before merging.")
