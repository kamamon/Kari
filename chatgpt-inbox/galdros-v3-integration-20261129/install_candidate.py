#!/usr/bin/env python3
"""Verified launcher for the approved V3 integration package. No third-party packages needed."""
import argparse, hashlib, pathlib, shutil, subprocess, sys, tempfile, zipfile
P=pathlib.Path(__file__).resolve().parent
ZIP_SHA='70708113c883f537a4076f7fd50a2cb2114350056abf6e2efb409d6cd75122f8'
SCRIPT_SHA='3df746632ff634530281590eec7f7ff0a9aad1df6d1878763fd7cd7a114a8d50'
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
    p=argparse.ArgumentParser();p.add_argument('--repo',type=pathlib.Path,default=pathlib.Path.cwd());p.add_argument('--asset',type=pathlib.Path,required=True);p.add_argument('--apply',action='store_true');a=p.parse_args()
    zpath=a.asset.resolve()
    if sha(zpath.read_bytes())!=ZIP_SHA:raise SystemExit('Expected exact Galdros_V3_integration_ready.zip; no writes')
    with zipfile.ZipFile(zpath) as z:
        script=z.read('source/install_candidate.py')
    if sha(script)!=SCRIPT_SHA:raise SystemExit('Installer hash mismatch; no writes')
    with tempfile.TemporaryDirectory() as temp:
        d=pathlib.Path(temp);(d/'install_candidate.py').write_bytes(script);shutil.copyfile(P/'galdrosV3Rig.ts',d/'galdrosV3Rig.ts')
        subprocess.run([sys.executable,str(d/'install_candidate.py'),'--repo',str(a.repo.resolve()),'--asset',str(zpath)]+(['--apply'] if a.apply else []),check=True)
if __name__=='__main__':main()
