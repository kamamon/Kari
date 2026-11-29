"""Prepare approximate weights for the exact static review GLB. Not production-approved."""
import argparse, hashlib, json, pathlib, struct, shutil
import numpy as np
from scipy.spatial import cKDTree
SHA='fc7500f35ff9e8e576457496c69e6c8e2878312aaad032e7bfba97172fe3507d'
def main():
    ap=argparse.ArgumentParser();ap.add_argument('model',type=pathlib.Path);ap.add_argument('reference',type=pathlib.Path);ap.add_argument('out',type=pathlib.Path);a=ap.parse_args()
    raw=a.model.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=SHA:raise ValueError('review GLB hash mismatch')
    magic,version,total=struct.unpack_from('<4sII',raw)
    if (magic,version,total)!=(b'glTF',2,len(raw)):raise ValueError('invalid GLB')
    n,typ=struct.unpack_from('<I4s',raw,12); g=json.loads(raw[20:20+n]); blob=memoryview(raw)[28+n:]
    ac=g['accessors'][g['meshes'][0]['primitives'][0]['attributes']['POSITION']];v=g['bufferViews'][ac['bufferView']]
    pos=np.frombuffer(blob,dtype='<f4',count=ac['count']*3,offset=v.get('byteOffset',0)+ac.get('byteOffset',0)).reshape(-1,3)
    ref=json.loads(a.reference.read_text());names=ref['boneNames']
    if len(names)!=79 or len(set(names))!=79:raise ValueError('79 unique existing bones required')
    def stack(k,n,dtype):
        return np.concatenate([np.asarray(m[k],dtype=dtype).reshape(-1,n) for m in ref['meshes']],axis=0)
    rp=stack('position',3,np.float32);rj=stack('joints',4,np.int32);rw=stack('weights',4,np.float32);part=stack('part',1,np.float32).ravel()
    if not(len(rp)==len(rj)==len(rw)==len(part)) or not all(np.isfinite(x).all() for x in (rp,rw,part)) or rj.min()<0 or rj.max()>=len(names):raise ValueError('invalid reference')
    if rw.min()<0 or not np.allclose(rw.sum(axis=1),1,atol=.001) or part.min()<0 or part.max()>7 or not np.allclose(part,np.rint(part)):raise ValueError('invalid reference weights/parts')
    tree=cKDTree(rp); n=len(pos); joints=np.zeros((n,4),dtype='<u2'); weights=np.zeros((n,4),dtype='<f4'); parts=np.zeros(n,dtype=np.uint8); nearest=np.zeros(n,dtype=np.float32)
    for start in range(0,n,8192):
        end=min(n,start+8192);dist,ix=tree.query(pos[start:end],k=8);nearest[start:end]=dist[:,0];sel=part[ix[:,0]]
        # Avoid interpolation across a different combat part; retain closest part.
        influence=(part[ix]==sel[:,None])/(dist**2+0.0004)
        influence/=influence.sum(axis=1,keepdims=True)
        mix=np.zeros((end-start,len(names)),dtype=np.float32)
        rows=np.arange(end-start)
        for k in range(8):
            for slot in range(4):
                np.add.at(mix,(rows,rj[ix[:,k],slot]),influence[:,k]*rw[ix[:,k],slot])
        order=np.argsort(-mix,axis=1,kind='stable')[:,:4];w=np.take_along_axis(mix,order,axis=1);w/=w.sum(axis=1,keepdims=True)
        joints[start:end]=order;weights[start:end]=w;parts[start:end]=sel
    assert np.isfinite(weights).all() and np.allclose(weights.sum(axis=1),1,atol=1e-5)
    a.out.mkdir(parents=True,exist_ok=True);shutil.copyfile(a.model,a.out/'galdros_hi3d_review.glb')
    payload=joints.tobytes()+weights.tobytes()+parts.tobytes();(a.out/'galdros_hi3d_skin.bin').write_bytes(payload)
    meta={'modelSHA256':SHA,'skinSHA256':hashlib.sha256(payload).hexdigest(),'vertexCount':n,'boneNames':names,'nearestDistanceMeters':{'median':float(np.median(nearest)),'p95':float(np.quantile(nearest,.95)),'max':float(nearest.max())},'status':'preview-only'}
    (a.out/'galdros_hi3d_skin.json').write_text(json.dumps(meta,indent=2)+'\n');print(json.dumps(meta,indent=2))
if __name__=='__main__': main()
