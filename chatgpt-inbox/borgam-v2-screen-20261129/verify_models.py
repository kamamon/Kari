"""Structural and sampled skinning validation for both Borgam assets."""
import hashlib, json, struct, mmap
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation, Slerp
ROOT=Path(__file__).parent;C={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16};DT={5126:'<f4',5123:'<u2',5125:'<u4'}
results=[];signatures=[]
for quality in ('game','master'):
 f=ROOT/'models'/f'borgam_{quality}.glb';fh=f.open('rb');b=mmap.mmap(fh.fileno(),0,access=mmap.ACCESS_READ);magic,version,total=struct.unpack_from('<4sII',b,0);n,kind=struct.unpack_from('<I4s',b,12);assert magic==b'glTF' and version==2 and total==len(b) and kind==b'JSON';g=json.loads(b[20:20+n]);bl,bk=struct.unpack_from('<I4s',b,20+n);assert bk==b'BIN\0' and bl+28+n==len(b);base=28+n
 def A(i):
  a=g['accessors'][i];v=g['bufferViews'][a['bufferView']];assert a['count']*C[a['type']]*np.dtype(DT[a['componentType']]).itemsize<=v['byteLength'];return np.frombuffer(b,DT[a['componentType']],a['count']*C[a['type']],base+v['byteOffset']+a.get('byteOffset',0)).reshape(-1,C[a['type']])
 for v in g['bufferViews']:assert v['byteOffset']%4==0 and v['byteOffset']+v['byteLength']<=bl
 assert len(g['skins'][0]['joints'])==92 and len(g['animations'])==35 and len(g['images'])==34
 tris=0;samples=[];lo=[];hi=[]
 for pr in g['meshes'][0]['primitives']:
  at=pr['attributes'];p=A(at['POSITION']);normal=A(at['NORMAL']);j=A(at['JOINTS_0']);w=A(at['WEIGHTS_0']);uv=A(at['TEXCOORD_0']);ind=A(pr['indices']).ravel();assert np.isfinite(p).all() and np.isfinite(normal).all() and np.isfinite(uv).all() and np.isfinite(w).all();assert ind.max()<len(p) and j.max()<92 and w.min()>=0 and np.max(abs(w.sum(1)-1))<1e-5;assert len(ind)%3==0;tris+=len(ind)//3;lo.append(p.min(0));hi.append(p.max(0));ix=np.linspace(0,len(p)-1,min(len(p),1200),dtype=int);samples.append((p[ix].copy(),j[ix].copy(),w[ix].copy()))
 nodes=g['nodes'];par={j:i for i,n in enumerate(nodes) for j in n.get('children',[])};rest=np.array([x.get('translation',[0,0,0]) for x in nodes],float);ib=A(g['skins'][0]['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1).copy();keys=[];pose_count=0;max_abs=0.
 for an in g['animations']:
  duration=an['extras']['durationTicks']/60;ks=[];channels=[]
  for c in an['channels']:
   sm=an['samplers'][c['sampler']];ts=A(sm['input']).ravel().copy();vs=A(sm['output']).copy();assert np.isfinite(vs).all() and np.isfinite(ts).all() and np.all(np.diff(ts)>0);assert abs(ts[-1]-duration)<1e-5
   if c['target']['path']=='rotation':assert np.max(abs(np.linalg.norm(vs,axis=1)-1))<1e-5
   ks.append((c['target'],hashlib.sha256(ts.tobytes()).hexdigest(),hashlib.sha256(vs.tobytes()).hexdigest()));channels.append((c['target'],ts,vs))
  keys.append((an['name'],an['extras'],ks))
  for t in np.linspace(0,duration,5):
   T=rest.copy();q=np.tile([0.,0.,0.,1.],(len(nodes),1))
   for c,x,v in channels:
    tt=np.clip(t,x[0],x[-1]);i=c['node']
    if c['path']=='rotation':q[i]=Slerp(x,Rotation.from_quat(v))(tt).as_quat()
    else:T[i]=[np.interp(tt,x,v[:,k]) for k in range(3)]
   W=[]
   for i in range(len(nodes)):
    m=np.eye(4);m[:3,:3]=Rotation.from_quat(q[i]).as_matrix();m[:3,3]=T[i];W.append(W[par[i]]@m if i in par else m)
   s=np.array(W[:92])@ib
   for v,jj,ww in samples:
    m=(s[jj]*ww[:,:,None,None]).sum(1);pos=np.einsum('nij,nj->ni',m[:,:3,:3],v)+m[:,:3,3];assert np.isfinite(pos).all() and np.max(abs(pos))<15;max_abs=max(max_abs,float(np.max(abs(pos))))
   pose_count+=1
 signatures.append((nodes,hashlib.sha256(ib.tobytes()).hexdigest(),keys));result={'quality':quality,'triangles':tris,'joints':92,'clips':35,'sampled_poses':pose_count,'max_abs_sampled_position_m':round(max_abs,3),'bind_dimensions_xyz_m':np.round(np.max(hi,0)-np.min(lo,0),3).tolist(),'material_count':len(g['materials']),'texture_count':len(g['images']),'source_sha256':g['extras']['sourceSha256'],'bytes':total,'file_sha256':hashlib.sha256(b).hexdigest()};results.append(result);print(json.dumps(result),flush=True)
 # mmap kept alive by array views until next iteration; no explicit close required in this short validation.
assert signatures[0]==signatures[1], 'LOD skeleton or animation mismatch'
assert results[0]['source_sha256']==results[1]['source_sha256'];report={'passed':True,'checks':'Valid GLB structure, finite attributes, legal indices, normalized skin weights, all 35 clips, 175 sampled poses per LOD, identical bone hierarchy/inverse bind matrices/animation keys between LODs. Numeric check only; no claim of collision or final motion aesthetics.','models':results};(ROOT/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print('PASS: both models; identical rig and animation key bytes')
