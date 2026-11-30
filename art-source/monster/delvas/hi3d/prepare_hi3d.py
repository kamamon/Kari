"""デルヴァスの Hi3D の出力（原本 Hi3D-6.glb。200 万三角形・絵 8K）を、資料の静止モデル delvas_hi3d_review.glb へ減らす（v0.99.0。Claude）。

ガルドロスの prepare_hi3d_chatgpt.py（ChatGPT）と同じ考え方: VTK の二次誤差の間引き（UV も誤差に入れる・体積を保つ）、法線は作り直し、
絵は縮めて JPEG。違う所: 大きさ・位置は変えない（Hi3D の座標のまま。骨へ合わせるのは tools/delvas/hi3d_build.py）、色の絵は 4096。
原本はリポジトリに入れない（51MB）。ここで走らせて、出力だけを入れた。VTK が要る（pip の vtk 9.7.2 で作った）。

  python3 prepare_hi3d.py <Hi3D-6.glb> [--out .]
"""
import argparse, hashlib, io, json, struct, pathlib
import numpy as np
from PIL import Image
import vtk
vtk.vtkObject.GlobalWarningDisplayOff()
from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray, vtk_to_numpy

SHA = '6fdbd83de820fceef4a588406909bfa9098e92bd819bf2c4bdbf06304848c365'
TARGET = 200000
TEX = {0: (4096, 90), 1: (2048, 86)}  # 絵の番号 → (大きさ, JPEG の質)。0 = 色、1 = 粗さと金属


def read_glb(path):
    b = path.read_bytes()
    magic, version, total = struct.unpack_from('<4sII', b)
    assert (magic, version, total) == (b'glTF', 2, len(b))
    n, typ = struct.unpack_from('<I4s', b, 12)
    assert typ == b'JSON'
    j = json.loads(b[20:20 + n])
    m, typ = struct.unpack_from('<I4s', b, 20 + n)
    assert typ == b'BIN\0'
    return j, memoryview(b)[28 + n:28 + n + m]


def view(j, b, i):
    x = j['bufferViews'][i]
    p = x.get('byteOffset', 0)
    return b[p:p + x['byteLength']]


def accessor(j, b, k, dt, c):
    a = j['accessors'][k]
    return np.frombuffer(view(j, b, a['bufferView']), dt)[:a['count'] * c].reshape(-1, c).copy()


def build(src, out):
    assert hashlib.sha256(src.read_bytes()).hexdigest() == SHA, 'Hi3D-6.glb のハッシュが違う'
    j, b = read_glb(src)
    prim = j['meshes'][0]['primitives'][0]
    p = accessor(j, b, prim['attributes']['POSITION'], '<f4', 3)
    uv = accessor(j, b, prim['attributes']['TEXCOORD_0'], '<f4', 2)
    f = accessor(j, b, prim['indices'], '<u4', 3)
    pts = vtk.vtkPoints(); pts.SetData(numpy_to_vtk(p, deep=True))
    mesh = vtk.vtkPolyData(); mesh.SetPoints(pts)
    cells = vtk.vtkCellArray()
    cells.SetData(numpy_to_vtkIdTypeArray(np.arange(0, 3 * (len(f) + 1), 3, dtype=np.int64), deep=True), numpy_to_vtkIdTypeArray(f.ravel().astype(np.int64), deep=True))
    mesh.SetPolys(cells)
    tc = numpy_to_vtk(uv, deep=True); tc.SetName('TCoords'); mesh.GetPointData().SetTCoords(tc)
    dec = vtk.vtkQuadricDecimation(); dec.SetInputData(mesh); dec.SetTargetReduction(1 - TARGET / len(f))
    dec.AttributeErrorMetricOn(); dec.TCoordsAttributeOn(); dec.MapPointDataOn(); dec.VolumePreservationOn(); dec.Update()
    m = dec.GetOutput()
    nrm = vtk.vtkPolyDataNormals(); nrm.SetInputData(m); nrm.ComputePointNormalsOn(); nrm.ComputeCellNormalsOff(); nrm.SplittingOff(); nrm.ConsistencyOn(); nrm.Update()
    m = nrm.GetOutput()
    pos = vtk_to_numpy(m.GetPoints().GetData()).astype('<f4')
    uv = np.clip(vtk_to_numpy(m.GetPointData().GetTCoords()), 0, 1).astype('<f4')
    normal = vtk_to_numpy(m.GetPointData().GetNormals()).astype('<f4')
    idx = vtk_to_numpy(m.GetPolys().GetConnectivityArray()).astype('<u4')
    assert len(idx) % 3 == 0 and idx.max() < len(pos) and all(np.isfinite(x).all() for x in (pos, uv, normal)) and len(idx) // 3 <= TARGET * 1.05
    buf = bytearray(); views = []; access = []

    def add(data, target=None):
        while len(buf) % 4: buf.append(0)
        item = {'buffer': 0, 'byteOffset': len(buf), 'byteLength': len(data)}
        if target: item['target'] = target
        views.append(item); buf.extend(data); return len(views) - 1

    def acc(a, typ, comp, target, mm=False):
        a = np.ascontiguousarray(a)
        e = {'bufferView': add(a.tobytes(), target), 'componentType': comp, 'count': len(a), 'type': typ}
        if mm: e.update(min=a.min(0).tolist(), max=a.max(0).tolist())
        access.append(e); return len(access) - 1

    pa = acc(pos, 'VEC3', 5126, 34962, True); na = acc(normal, 'VEC3', 5126, 34962); ua = acc(uv, 'VEC2', 5126, 34962); ia = acc(idx, 'SCALAR', 5125, 34963)
    images = []
    for i, img in enumerate(j['images']):
        size, q = TEX[i]
        im = Image.open(io.BytesIO(view(j, b, img['bufferView']))).convert('RGB')
        im = im.resize((size, size), Image.Resampling.LANCZOS)
        o = io.BytesIO(); im.save(o, 'JPEG', quality=q, subsampling=0)
        images.append({'bufferView': add(o.getvalue()), 'mimeType': 'image/jpeg'})
    while len(buf) % 4: buf.append(0)
    g = {'asset': {'version': '2.0', 'generator': 'Kari Hi3D review preparation (delvas)'}, 'scene': 0, 'scenes': [{'nodes': [0]}],
         'nodes': [{'name': 'delvas_hi3d_static', 'mesh': 0}],
         'meshes': [{'primitives': [{'attributes': {'POSITION': pa, 'NORMAL': na, 'TEXCOORD_0': ua}, 'indices': ia, 'material': 0}]}],
         'materials': j['materials'], 'textures': j['textures'], 'images': images, 'buffers': [{'byteLength': len(buf)}], 'bufferViews': views, 'accessors': access}
    js = json.dumps(g, separators=(',', ':')).encode(); js += b' ' * ((-len(js)) % 4)
    with out.open('wb') as o:
        o.write(struct.pack('<4sII', b'glTF', 2, 28 + len(js) + len(buf)))
        o.write(struct.pack('<I4s', len(js), b'JSON')); o.write(js)
        o.write(struct.pack('<I4s', len(buf), b'BIN\0')); o.write(buf)
    meta = {'file': out.name, 'sha256': hashlib.sha256(out.read_bytes()).hexdigest(), 'bytes': out.stat().st_size, 'vertices': len(pos), 'triangles': len(idx) // 3,
            'texture_size': [TEX[0][0], TEX[1][0]], 'bounds': [pos.min(0).tolist(), pos.max(0).tolist()], 'source_sha256': SHA, 'static_only': True}
    print(json.dumps(meta), flush=True)
    return meta


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('source', type=pathlib.Path); ap.add_argument('--out', type=pathlib.Path, default=pathlib.Path(__file__).parent)
    a = ap.parse_args(); a.out.mkdir(parents=True, exist_ok=True)
    meta = build(a.source, a.out / 'delvas_hi3d_review.glb')
    (a.out / 'manifest.json').write_text(json.dumps(meta, indent=2) + '\n')
