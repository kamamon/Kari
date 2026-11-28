import struct,json,sys,hashlib
from pathlib import Path
import numpy as np
p=Path(sys.argv[1]);report=[]
for f in p.glob('*.glb'):
 b=f.read_bytes();magic,version,total=struct.unpack_from('<4sII',b);assert magic==b'glTF' and version==2 and total==len(b);n,kind=struct.unpack_from('<I4s',b,12);g=json.loads(b[20:20+n]);raw=memoryview(b)[28+n:]
 def read(i):
  a=g['accessors'][i];v=g['bufferViews'][a['bufferView']];n={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[a['type']];dt={5126:'<f4',5123:'<u2',5125:'<u4'}[a['componentType']];return np.frombuffer(raw,dtype=dt,offset=v.get('byteOffset',0)+a.get('byteOffset',0),count=a['count']*n).reshape(-1,n)
 tri=0
 for pr in g['meshes'][0]['primitives']:
  a=pr['attributes'];v=read(a['POSITION']);j=read(a['JOINTS_0']);w=read(a['WEIGHTS_0']);idx=read(pr['indices']);assert np.isfinite(v).all() and np.isfinite(w).all() and np.max(abs(w.sum(1)-1))<1e-5 and idx.max()<len(v) and j.max()<len(g['skins'][0]['joints']);tri+=len(idx)//3
 assert len(g['skins'][0]['joints'])==92 and len(g['animations'])==35
 assert len([m for m in g['materials'] if m.get('alphaMode')=='MASK'])==2
 assert 'KHR_materials_transmission' in g['extensionsUsed'];report.append({'file':f.name,'triangles':tri,'joints':92,'animations':35,'materials':len(g['materials']),'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)})
assert len(report)>=1;(p/'validation.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
