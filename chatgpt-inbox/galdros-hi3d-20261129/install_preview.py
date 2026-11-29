"""Opt-in patch; default is a dry run. Run from Kari root after weight transfer."""
import argparse, hashlib, json, pathlib, shutil
def main():
    p=argparse.ArgumentParser();p.add_argument('candidate',type=pathlib.Path);p.add_argument('--apply',action='store_true');a=p.parse_args()
    source=pathlib.Path('src/render/galdrosRig.ts');target=source.with_name('galdrosHi3dPreview.ts')
    dest=pathlib.Path('public/assets/models');files=['galdros_hi3d_review.glb','galdros_hi3d_skin.bin','galdros_hi3d_skin.json']
    meta=json.loads((a.candidate/files[2]).read_text())
    for fn,key in zip(files[:2],['modelSHA256','skinSHA256']):
        if hashlib.sha256((a.candidate/fn).read_bytes()).hexdigest()!=meta[key]:raise ValueError(fn+' hash mismatch')
    if target.exists() or any((dest/f).exists() for f in files):raise FileExistsError('candidate already installed; reconcile manually')
    s=source.read_text()
    edits=[
      ("import { GALDROS_ATLAS } from './galdrosAtlas';","import { GALDROS_ATLAS } from './galdrosAtlas';\nimport { GaldrosHi3dPreview } from './galdrosHi3dPreview';"),
      ('  private bones: Bone[] = [];','  private bones: Bone[] = [];\n  private hi3dPreview?: GaldrosHi3dPreview;'),
      ("    skin(glow, this.glowMat, 'glow');","    skin(glow, this.glowMat, 'glow');\n    this.hi3dPreview = new GaldrosHi3dPreview(this.root, skeleton, this.flashUniform);"),
      ('    this.coreMesh.visible = backBroken;','    this.coreMesh.visible = backBroken;\n    this.hi3dPreview?.setState(headBroken, backBroken, severed);'),
    ]
    for old,new in edits:
        if s.count(old)!=1:raise ValueError('source changed, review integration anchor: '+old)
        s=s.replace(old,new,1)
    print('Verified source anchors and candidate SHA. Will copy 3 assets + preview adapter and patch GaldrosRig. Default display unchanged.')
    if not a.apply:return
    dest.mkdir(parents=True,exist_ok=True)
    for f in files:shutil.copyfile(a.candidate/f,dest/f)
    shutil.copyfile(pathlib.Path(__file__).with_name(target.name),target)
    source.write_text(s)
if __name__=='__main__':main()
