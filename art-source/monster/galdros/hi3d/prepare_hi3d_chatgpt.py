import argparse, hashlib, io, json, struct, pathlib
import numpy as np
from PIL import Image
import vtk
from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray, vtk_to_numpy
SHA='8ac81d28a66281b1102975b77c9bde38244c48b5c314017d44069c2a680a1468'
def read_glb(path):
    b=path.read_bytes(); magic,version,total=struct.unpack_from('<4sII',b)
    assert (magic,version,total)==(b'glTF',2,len(b))
    n,typ=struct.unpack_from('<I4s',b,12); assert typ==b'JSON'
    j=json.loads(b[20:20+n]); m,typ=struct.unpack_from('<I4s',b,20+n); assert typ==b'BIN\0' and 28+n+m==len(b)
    return j,memoryview(b)[28+n:]
def view(j,b,i):
    x=j['bufferViews'][i]; p=x.get('byteOffset',0);return b[p:p+x['byteLength']]
def build(src,out,target,tex_size):
    assert hashlib.sha256(src.read_bytes()).hexdigest()==SHA
    j,b=read_glb(src); p=np.frombuffer(view(j,b,1),'<f4').reshape(-1,3).copy(); uv=np.frombuffer(view(j,b,4),'<f4').reshape(-1,2).copy(); f=np.frombuffer(view(j,b,0),'<u4').reshape(-1,3)
    # +Z head, +Y up, preserve proportions, normalize to 5.8m and +2.4m nose.
    p*=5.8/float(np.ptp(p[:,2])); p[:,0]-=(p[:,0].max()+p[:,0].min())/2; p[:,1]-=p[:,1].min(); p[:,2]+=2.4-p[:,2].max()
    pts=vtk.vtkPoints(); pts.SetData(numpy_to_vtk(p,deep=True)); mesh=vtk.vtkPolyData();mesh.SetPoints(pts)
    cells=vtk.vtkCellArray();cells.SetData(numpy_to_vtkIdTypeArray(np.arange(0,3*(len(f)+1),3,dtype=np.int64),deep=True),numpy_to_vtkIdTypeArray(f.ravel().astype(np.int64),deep=True));mesh.SetPolys(cells)
    tc=numpy_to_vtk(uv,deep=True);tc.SetName('TCoords');mesh.GetPointData().SetTCoords(tc)
    dec=vtk.vtkQuadricDecimation(); dec.SetInputData(mesh);dec.SetTargetReduction(1-target/len(f));dec.AttributeErrorMetricOn();dec.TCoordsAttributeOn();dec.MapPointDataOn();dec.VolumePreservationOn();dec.Update(); m=dec.GetOutput()
    norm=vtk.vtkPolyDataNormals(); norm.SetInputData(m);norm.ComputePointNormalsOn();norm.ComputeCellNormalsOff();norm.SplittingOff();norm.ConsistencyOn();norm.Update();m=norm.GetOutput()
    pos=vtk_to_numpy(m.GetPoints().GetData()).astype('<f4'); uv=vtk_to_numpy(m.GetPointData().GetTCoords()).astype('<f4'); normal=vtk_to_numpy(m.GetPointData().GetNormals()).astype('<f4'); idx=vtk_to_numpy(m.GetPolys().GetConnectivityArray()).astype('<u4')
    assert len(idx)%3==0 and idx.max()<len(pos) and all(np.isfinite(x).all() for x in [pos,uv,normal]); assert len(idx)//3<=target*1.05
    uv=np.clip(uv,0,1); buf=bytearray(); views=[]; access=[]
    def add(data,target=None):
        while len(buf)%4:buf.append(0)
        item={'buffer':0,'byteOffset':len(buf),'byteLength':len(data)}
        if target:item['target']=target
        views.append(item);buf.extend(data);return len(views)-1
    def acc(a,typ,component,target):
        a=np.ascontiguousarray(a); v=add(a.tobytes(),target); entry={'bufferView':v,'componentType':component,'count':len(a),'type':typ}
        if not access:entry.update(min=a.min(0).tolist(),max=a.max(0).tolist())
        access.append(entry);return len(access)-1
    pa=acc(pos,'VEC3',5126,34962); na=acc(normal,'VEC3',5126,34962); ua=acc(uv,'VEC2',5126,34962); ia=acc(idx,'SCALAR',5125,34963)
    images=[]
    for i in (2,3):
        im=Image.open(io.BytesIO(view(j,b,i))).convert('RGB');im.thumbnail((tex_size,tex_size),Image.Resampling.LANCZOS);o=io.BytesIO();im.save(o,'JPEG',quality=90 if i==2 else 86,subsampling=0);images.append({'bufferView':add(o.getvalue()),'mimeType':'image/jpeg'})
    while len(buf)%4:buf.append(0)
    g={'asset':{'version':'2.0','generator':'Kari Hi3D review preparation'},'scene':0,'scenes':[{'nodes':[0]}],'nodes':[{'name':'galdros_hi3d_static','mesh':0}],'meshes':[{'primitives':[{'attributes':{'POSITION':pa,'NORMAL':na,'TEXCOORD_0':ua},'indices':ia,'material':0}]}],'materials':j['materials'],'textures':j['textures'],'images':images,'buffers':[{'byteLength':len(buf)}],'bufferViews':views,'accessors':access}
    js=json.dumps(g,separators=(',',':')).encode();js+=b' '*((-len(js))%4)
    with out.open('wb') as o:o.write(struct.pack('<4sII',b'glTF',2,28+len(js)+len(buf)));o.write(struct.pack('<I4s',len(js),b'JSON'));o.write(js);o.write(struct.pack('<I4s',len(buf),b'BIN\0'));o.write(buf)
    meta={'file':out.name,'sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'bytes':out.stat().st_size,'vertices':len(pos),'triangles':len(idx)//3,'texture_size':tex_size,'bounds':[pos.min(0).tolist(),pos.max(0).tolist()],'static_only':True}
    print(json.dumps(meta),flush=True);return meta
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('source',type=pathlib.Path);ap.add_argument('--out',type=pathlib.Path,default=pathlib.Path('.'));a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    info=[build(a.source,a.out/'galdros_hi3d_review.glb',180000,2048)]
    (a.out/'manifest.json').write_text(json.dumps({'source_sha256':SHA,'candidates':info},indent=2)+'\n')
