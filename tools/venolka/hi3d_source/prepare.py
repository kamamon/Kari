#!/usr/bin/env python3
"""一度だけ使う道具: 利用者が Hi3D で作ったヴェノルカ（Hi3D-4.glb。200 万三角形・絵 8192 px × 2）を、
24 万三角形・絵 2048 px へ減らして、art-source/monster/venolka/hi3d/venolka_hi3d_review.glb を作る。

  使い方: python3 tools/venolka/hi3d_source/prepare.py <Hi3D-4.glb>
  要るもの: numpy・Pillow・pymeshlab（2025.7。Linux では libOpenGL も）。ゲームを作る時（npm run venolka:build）には要らない。

絵の継ぎ目で分かれた頂点をまとめ、絵の位置を保つ二次誤差の減らし方（meshing_decimation_quadric_edge_collapse_with_texture）で減らす。
出力の SHA-256 は tools/venolka/hi3d_build.py の SRC_SHA と合わせる（作り直したら、そこと検査を直す）。
"""
import io, json, pathlib, struct, sys, tempfile
import numpy as np
from PIL import Image
import pymeshlab

ROOT = pathlib.Path(__file__).resolve().parents[3]
OUT = ROOT / 'art-source/monster/venolka/hi3d/venolka_hi3d_review.glb'
TARGET = 240_000


def read(path):
    b = pathlib.Path(path).read_bytes(); n = struct.unpack_from('<I', b, 12)[0]; j = json.loads(b[20:20 + n]); o = 28 + n
    def acc(i):
        a = j['accessors'][i]; v = j['bufferViews'][a['bufferView']]; k = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}[a['type']]
        dt = {5126: '<f4', 5125: '<u4', 5123: '<u2'}[a['componentType']]
        return np.frombuffer(b, dt, a['count'] * k, o + v.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, k)
    def img(i):
        v = j['bufferViews'][j['images'][i]['bufferView']]; s = o + v.get('byteOffset', 0); return Image.open(io.BytesIO(b[s:s + v['byteLength']]))
    pr = j['meshes'][0]['primitives'][0]
    return acc(pr['attributes']['POSITION']).astype(float), acc(pr['attributes']['TEXCOORD_0']).astype(float), acc(pr['indices']).reshape(-1, 3).astype(np.int64), img


def main(src):
    P, UV, F, img = read(src)
    key = np.round(P / 1e-6).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel(); V = P[first]; FW = inv[F]
    with tempfile.TemporaryDirectory() as d:
        d = pathlib.Path(d)
        img(0).resize((512, 512)).save(d / 'tex.png')
        (d / 'm.mtl').write_text('newmtl m\nmap_Kd tex.png\n')
        with open(d / 'm.obj', 'w') as f:
            f.write('mtllib m.mtl\n'); np.savetxt(f, V, fmt='v %.7f %.7f %.7f'); np.savetxt(f, UV, fmt='vt %.7f %.7f'); f.write('usemtl m\n')
            np.savetxt(f, np.stack([FW[:, 0] + 1, F[:, 0] + 1, FW[:, 1] + 1, F[:, 1] + 1, FW[:, 2] + 1, F[:, 2] + 1], 1), fmt='f %d/%d %d/%d %d/%d')
        ms = pymeshlab.MeshSet(); ms.load_new_mesh(str(d / 'm.obj'))
    ms.meshing_decimation_quadric_edge_collapse_with_texture(targetfacenum=TARGET, qualitythr=0.5, extratcoordw=1.0, preserveboundary=True,
                                                            boundaryweight=1.5, optimalplacement=True, preservenormal=True, planarquadric=False)
    m = ms.current_mesh(); Vd, Fd, Wd = m.vertex_matrix(), m.face_matrix(), m.wedge_tex_coord_matrix().reshape(-1, 3, 2)
    # 頂点ごとの絵の位置へ（継ぎ目は頂点を分ける）
    k = np.concatenate([Fd.reshape(-1, 1).astype(np.float64), np.round(Wd.reshape(-1, 2) * 1e6)], 1)
    u, inv2 = np.unique(k, axis=0, return_inverse=True); inv2 = inv2.ravel()
    Pn = Vd[u[:, 0].astype(int)]; UVn = np.zeros((len(u), 2)); UVn[inv2] = Wd.reshape(-1, 2); Fn = inv2.reshape(-1, 3)
    jpg = []
    for i in (0, 1):
        bio = io.BytesIO(); img(i).convert('RGB').resize((2048, 2048), Image.BICUBIC).save(bio, 'JPEG', quality=90); jpg.append(bio.getvalue())
    write(Pn, Fn, UVn, jpg)
    print(OUT, len(Fn), '三角形')


def write(P, F, UV, jpg):
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]); N = np.zeros_like(P)
    for k in range(3): np.add.at(N, F[:, k], n)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    blob, views, accs = bytearray(), [], []
    def raw(x, target=None):
        o = len(blob); blob.extend(x); blob.extend(b'\0' * ((-len(blob)) % 4)); v = {'buffer': 0, 'byteOffset': o, 'byteLength': len(x)}
        if target: v['target'] = target
        views.append(v); return len(views) - 1
    def add(a, target, comp, typ, mm=False):
        a = np.ascontiguousarray(a); acc = {'bufferView': raw(a.tobytes(), target), 'componentType': comp, 'count': len(a) if a.ndim > 1 else a.size, 'type': typ}
        if mm: acc['min'] = a.min(0).tolist(); acc['max'] = a.max(0).tolist()
        accs.append(acc); return len(accs) - 1
    ip = add(P.astype(np.float32), 34962, 5126, 'VEC3', True); inn = add(N.astype(np.float32), 34962, 5126, 'VEC3'); iu = add(UV.astype(np.float32), 34962, 5126, 'VEC2')
    ii = add(F.astype(np.uint32).ravel(), 34963, 5125, 'SCALAR')
    imgs = [{'bufferView': raw(b), 'mimeType': 'image/jpeg'} for b in jpg]
    mat = {'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicFactor': 1.0, 'roughnessFactor': 1.0, 'metallicRoughnessTexture': {'index': 1}}, 'name': 'hide'}
    doc = {'asset': {'version': '2.0'}, 'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'mesh': 0}], 'meshes': [{'primitives': [{'attributes': {'POSITION': ip, 'NORMAL': inn, 'TEXCOORD_0': iu}, 'indices': ii, 'material': 0}]}],
           'materials': [mat], 'textures': [{'source': 0}, {'source': 1}], 'images': imgs, 'accessors': accs, 'bufferViews': views, 'buffers': [{'byteLength': len(blob)}]}
    js = json.dumps(doc).encode(); js += b' ' * ((-len(js)) % 4)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(struct.pack('<4sII', b'glTF', 2, 28 + len(js) + len(blob)) + struct.pack('<I4s', len(js), b'JSON') + js + struct.pack('<I4s', len(blob), b'BIN\0') + bytes(blob))


if __name__ == '__main__':
    main(sys.argv[1])
