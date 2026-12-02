"""★6 の大型の元のモデルを、利用者の Hi3D の GLB から作る（一度だけの道具。Kari（Claude）。v0.124.0）。

  python3 tools/beast6/prepare.py <利用者の GLB> <種> <出力の GLB>

利用者の GLB（「Hi3D_…_allparts_….glb」。約 200 万三角形・絵 4096 の PNG 2 枚・骨なし）は、同じ体が 4 つ並んだ三面図の立体
（上の段 = 正面と背面の向き、下の段 = 左と右の向き。y = 0 付近に隙間）。ここでは、下の段の左（頭が -X を向いた横向きの体）を切り出す。
横向きの体が、尾と脚の奥行きまで、いちばん崩れずに作られていた（正面・背面の向きの体は、尾が欠けたり、巻いたりしていた）。

 1. 頂点を位置で溶接し、つながった塊に分ける。下の段のいちばん大きな塊を取る（organos は、下の段の 2 体の尾が触れて 1 つの塊なので、
    x の分布のいちばん薄い所で左右に切る = SPLIT）
 2. 頭を +X へ向け（Y の回りに 180°）、地面を y = 0、体の横の中心（脚の間）を z = 0 へ動かす（SHIFT。尾は横へ曲がっているので、箱の中心ではない）
 3. gltfpack 0.25（npm の gltfpack。`npx gltfpack -i 切り出し.glb -o 減らした.glb -si 比 -noq`）で約 20 万三角形へ減らす
 4. 絵を 4096（色）と 2048（金属と粗さ）の JPEG（品質 90）へ直す

出力は art-source/monster/<種>/hi3d/<種>_hi3d.glb（tools/beast6/species/<種>.py の source）。元の GLB の SHA-256 は、その表の sourceSha。
"""
import json, os, struct, subprocess, sys, io, tempfile
import numpy as np
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

SPLIT = {'lamelzard': False, 'organos': True}
SHIFT = {'lamelzard': 0.075, 'organos': 0.10}
SIMPLIFY = {'lamelzard': 0.47, 'organos': 0.5}


def read(path):
    b = open(path, 'rb').read()
    n = struct.unpack_from('<I', b, 12)[0]
    g = json.loads(b[20:20 + n])
    buf = memoryview(b)[28 + n:]

    def acc(k):
        a = g['accessors'][k]
        v = g['bufferViews'][a['bufferView']]
        c = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}[a['type']]
        return np.frombuffer(buf, dtype={5126: '<f4', 5125: '<u4', 5123: '<u2'}[a['componentType']], offset=v.get('byteOffset', 0) + a.get('byteOffset', 0), count=a['count'] * c).reshape(-1, c)
    pr = g['meshes'][0]['primitives'][0]
    images = []
    for im in g['images']:
        v = g['bufferViews'][im['bufferView']]
        o = v.get('byteOffset', 0)
        images.append(bytes(buf[o:o + v['byteLength']]))
    mat = g['materials'][pr.get('material', 0)]['pbrMetallicRoughness']
    tex = [g['textures'][mat['baseColorTexture']['index']]['source'], g['textures'][mat['metallicRoughnessTexture']['index']]['source']]
    return (acc(pr['attributes']['POSITION']).astype(np.float64), acc(pr['attributes']['TEXCOORD_0']).astype(np.float64),
            acc(pr['indices']).reshape(-1, 3).astype(np.int64), [images[tex[0]], images[tex[1]]])


def write(path, P, U, I, imgs, mime):
    buf = bytearray(); views = []; accs = []

    def view(x, target=None):
        buf.extend(b'\0' * ((-len(buf)) % 4))
        x = x if isinstance(x, bytes) else np.ascontiguousarray(x).tobytes()
        v = {'buffer': 0, 'byteOffset': len(buf), 'byteLength': len(x)}
        buf.extend(x)
        if target: v['target'] = target
        views.append(v)
        return len(views) - 1

    def acc(x, typ, ct=5126, target=None, bounds=False):
        a = {'bufferView': view(x, target), 'componentType': ct, 'count': len(x), 'type': typ}
        if bounds: a.update(min=x.min(0).tolist(), max=x.max(0).tolist())
        accs.append(a)
        return len(accs) - 1
    pa = acc(P.astype('<f4'), 'VEC3', target=34962, bounds=True)
    ua = acc(U.astype('<f4'), 'VEC2', target=34962)
    ia = acc(I.astype('<u4').ravel(), 'SCALAR', 5125, target=34963)
    images = [{'bufferView': view(b), 'mimeType': mime} for b in imgs]
    doc = {'asset': {'version': '2.0', 'generator': 'Kari tools/beast6/prepare.py'}, 'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'mesh': 0}],
           'meshes': [{'primitives': [{'attributes': {'POSITION': pa, 'TEXCOORD_0': ua}, 'indices': ia, 'material': 0}]}],
           'materials': [{'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicRoughnessTexture': {'index': 1}}}],
           'textures': [{'source': 0}, {'source': 1}], 'images': images, 'bufferViews': views, 'accessors': accs, 'buffers': [{'byteLength': len(buf)}]}
    j = json.dumps(doc).encode()
    j += b' ' * ((-len(j)) % 4)
    buf.extend(b'\0' * ((-len(buf)) % 4))
    with open(path, 'wb') as h:
        h.write(struct.pack('<4sII', b'glTF', 2, 28 + len(j) + len(buf)))
        h.write(struct.pack('<I4s', len(j), b'JSON')); h.write(j)
        h.write(struct.pack('<I4s', len(buf), b'BIN\0')); h.write(buf)


def main():
    src, key, out = sys.argv[1], sys.argv[2], sys.argv[3]
    pos, uv, f, imgs = read(src)
    # 1. 溶接して塊に分け、下の段のいちばん大きな塊
    _, inv = np.unique(np.round(pos * 1e5).astype(np.int64), axis=0, return_inverse=True)
    inv = inv.ravel()
    F = inv[f]
    m = inv.max() + 1
    r = np.concatenate([F[:, 0], F[:, 1], F[:, 2]]); c = np.concatenate([F[:, 1], F[:, 2], F[:, 0]])
    _, lab = connected_components(coo_matrix((np.ones(len(r)), (r, c)), shape=(m, m)), directed=False)
    fl = lab[F[:, 0]]
    cen = pos[f].mean(1)
    sel = fl == np.bincount(fl[cen[:, 1] < -0.05]).argmax()
    if SPLIT[key]:
        h, e = np.histogram(cen[sel, 0], bins=400)
        i = np.argmin(h[150:250]) + 150
        sel &= cen[:, 0] < e[i]
    used, rem = np.unique(f[sel], return_inverse=True)
    P = pos[used].copy()
    # 2. 頭を +X へ・地面 y = 0・横の中心
    P -= [(P[:, 0].min() + P[:, 0].max()) / 2, P[:, 1].min(), (P[:, 2].min() + P[:, 2].max()) / 2]
    P[:, 0] *= -1; P[:, 2] *= -1
    P[:, 2] += SHIFT[key]
    with tempfile.TemporaryDirectory() as td:
        a, b = os.path.join(td, 'one.glb'), os.path.join(td, 'small.glb')
        write(a, P, uv[used], rem.reshape(-1, 3), imgs, 'image/png')
        # 3. 減らす（gltfpack は、位置・UV・絵をそのまま運ぶ）
        subprocess.run(['npx', '--yes', 'gltfpack@0.25.0', '-i', a, '-o', b, '-si', str(SIMPLIFY[key]), '-noq'], check=True)
        p2, u2, f2, im2 = read(b)
    # 4. 絵を JPEG へ
    jp = []
    for k, data in enumerate(im2):
        im = Image.open(io.BytesIO(data)).convert('RGB')
        size = 4096 if k == 0 else 2048
        if im.size[0] != size: im = im.resize((size, size), Image.LANCZOS)
        bb = io.BytesIO(); im.save(bb, 'JPEG', quality=90); jp.append(bb.getvalue())
    write(out, p2, u2, f2, jp, 'image/jpeg')
    print(key, 'triangles', len(f2), 'size', np.round(np.ptp(p2, 0), 3).tolist())


if __name__ == '__main__':
    main()
