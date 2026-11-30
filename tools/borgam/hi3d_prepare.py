"""利用者が Hi3D で作ったボルガム（Hi3D-5.glb。200 万三角形・絵 8K）を、ゲームで扱える静止モデルへ減らす（v0.104.0。docs/spec.md の 42 章）。

  python3 tools/borgam/hi3d_prepare.py <Hi3D-5.glb> [--out art-source/monster/borgam/hi3d]

出力は art-source/monster/borgam/hi3d/borgam_hi3d_review.glb（リポジトリに入れてある。骨なし）と manifest.json。
元の Hi3D の出力は大きい（50MB）ので、リポジトリには入れない（ハッシュだけを控える）。
ガルドロスの時の ChatGPT の道具（art-source/monster/galdros/hi3d/prepare_hi3d_chatgpt.py）と同じ作り: VTK の二次誤差の減らし方で、
UV を保ちながら 18 万三角形へ。絵は 2048 px（色・粗さと金属）。
置き方: +Z 頭・+Y 上・左右の中心を 0・足の裏を 0・全長（鼻先から尾の先）を図鑑の 8.3m。骨へ合わせるのは hi3d_build.py。
要るもの: numpy・Pillow・vtk（9.x。作り直す時だけ。ゲームを作る時には要らない）。
"""
import argparse, hashlib, io, json, struct, pathlib
import numpy as np
from PIL import Image
import vtk
from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray, vtk_to_numpy

SHA = '7c0c4492a0dba5ce43b7207abf6d3debb3e123193de2c53802334050a28fa2d2'
LENGTH = 8.3
TARGET = 180000
TEX = 2048


def read_glb(path):
    b = path.read_bytes()
    magic, version, total = struct.unpack_from('<4sII', b)
    assert (magic, version, total) == (b'glTF', 2, len(b))
    n, typ = struct.unpack_from('<I4s', b, 12)
    assert typ == b'JSON'
    return json.loads(b[20:20 + n]), memoryview(b)[28 + n:]


def accessor(j, b, k):
    a = j['accessors'][k]
    v = j['bufferViews'][a['bufferView']]
    n = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}[a['type']]
    dt = {5126: '<f4', 5125: '<u4', 5123: '<u2'}[a['componentType']]
    return np.frombuffer(b, dtype=dt, offset=v.get('byteOffset', 0) + a.get('byteOffset', 0), count=a['count'] * n).reshape(-1, n)


def image_bytes(j, b, i):
    v = j['bufferViews'][j['images'][i]['bufferView']]
    o = v.get('byteOffset', 0)
    return bytes(b[o:o + v['byteLength']])


def build(src, out):
    assert hashlib.sha256(src.read_bytes()).hexdigest() == SHA, 'Hi3D-5.glb のハッシュが違う'
    j, b = read_glb(src)
    pr = j['meshes'][0]['primitives'][0]
    p = accessor(j, b, pr['attributes']['POSITION']).astype(np.float64).copy()
    uv = accessor(j, b, pr['attributes']['TEXCOORD_0']).copy()
    f = accessor(j, b, pr['indices']).reshape(-1, 3)
    p *= LENGTH / float(np.ptp(p[:, 2]))
    p[:, 0] -= (p[:, 0].max() + p[:, 0].min()) / 2
    p[:, 1] -= p[:, 1].min()
    p[:, 2] -= (p[:, 2].max() + p[:, 2].min()) / 2
    pts = vtk.vtkPoints(); pts.SetData(numpy_to_vtk(p, deep=True))
    mesh = vtk.vtkPolyData(); mesh.SetPoints(pts)
    cells = vtk.vtkCellArray()
    cells.SetData(numpy_to_vtkIdTypeArray(np.arange(0, 3 * (len(f) + 1), 3, dtype=np.int64), deep=True), numpy_to_vtkIdTypeArray(f.ravel().astype(np.int64), deep=True))
    mesh.SetPolys(cells)
    tc = numpy_to_vtk(uv, deep=True); tc.SetName('TCoords'); mesh.GetPointData().SetTCoords(tc)
    dec = vtk.vtkQuadricDecimation()
    dec.SetInputData(mesh); dec.SetTargetReduction(1 - TARGET / len(f))
    dec.AttributeErrorMetricOn(); dec.TCoordsAttributeOn(); dec.MapPointDataOn(); dec.VolumePreservationOn(); dec.Update()
    norm = vtk.vtkPolyDataNormals(); norm.SetInputData(dec.GetOutput())
    norm.ComputePointNormalsOn(); norm.ComputeCellNormalsOff(); norm.SplittingOff(); norm.ConsistencyOn(); norm.Update()
    m = norm.GetOutput()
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

    def acc(a, typ, comp, target):
        a = np.ascontiguousarray(a)
        e = {'bufferView': add(a.tobytes(), target), 'componentType': comp, 'count': len(a), 'type': typ}
        if not access: e.update(min=a.min(0).tolist(), max=a.max(0).tolist())
        access.append(e); return len(access) - 1

    pa = acc(pos, 'VEC3', 5126, 34962); na = acc(normal, 'VEC3', 5126, 34962); ua = acc(uv, 'VEC2', 5126, 34962); ia = acc(idx, 'SCALAR', 5125, 34963)
    images = []
    for i, q in ((0, 90), (1, 86)):
        im = Image.open(io.BytesIO(image_bytes(j, b, i))).convert('RGB')
        im.thumbnail((TEX, TEX), Image.Resampling.LANCZOS)
        o = io.BytesIO(); im.save(o, 'JPEG', quality=q, subsampling=0)
        images.append({'bufferView': add(o.getvalue()), 'mimeType': 'image/jpeg'})
    while len(buf) % 4: buf.append(0)
    g = {'asset': {'version': '2.0', 'generator': 'Kari Hi3D preparation (tools/borgam/hi3d_prepare.py)'}, 'scene': 0, 'scenes': [{'nodes': [0]}],
         'nodes': [{'name': 'borgam_hi3d_static', 'mesh': 0}], 'meshes': [{'primitives': [{'attributes': {'POSITION': pa, 'NORMAL': na, 'TEXCOORD_0': ua}, 'indices': ia, 'material': 0}]}],
         'materials': j['materials'], 'textures': j['textures'], 'images': images, 'buffers': [{'byteLength': len(buf)}], 'bufferViews': views, 'accessors': access}
    if 'samplers' in j: g['samplers'] = j['samplers']
    js = json.dumps(g, separators=(',', ':')).encode(); js += b' ' * ((-len(js)) % 4)
    with out.open('wb') as o:
        o.write(struct.pack('<4sII', b'glTF', 2, 28 + len(js) + len(buf))); o.write(struct.pack('<I4s', len(js), b'JSON')); o.write(js)
        o.write(struct.pack('<I4s', len(buf), b'BIN\0')); o.write(buf)
    meta = {'file': out.name, 'sha256': hashlib.sha256(out.read_bytes()).hexdigest(), 'bytes': out.stat().st_size, 'vertices': len(pos), 'triangles': len(idx) // 3,
            'texture_size': TEX, 'bounds': [pos.min(0).tolist(), pos.max(0).tolist()], 'static_only': True}
    print(json.dumps(meta), flush=True)
    return meta


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('source', type=pathlib.Path)
    ap.add_argument('--out', type=pathlib.Path, default=pathlib.Path(__file__).resolve().parents[2] / 'art-source/monster/borgam/hi3d')
    a = ap.parse_args(); a.out.mkdir(parents=True, exist_ok=True)
    info = build(a.source, a.out / 'borgam_hi3d_review.glb')
    (a.out / 'manifest.json').write_text(json.dumps({'source': 'Hi3D-5.glb', 'source_sha256': SHA, 'source_triangles': 2000000, 'source_texture': 8192, 'candidates': [info]}, indent=2) + '\n')
