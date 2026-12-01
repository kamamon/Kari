"""海戦の Hi3D のモデルを読む・書く（1 つの形・1 つの材質の GLB だけ）。tools/naval/hi3d_build.py が使う。"""
import json
import struct

import numpy as np

COMP = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}
NCOMP = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}


def read_glb(path):
    b = open(path, 'rb').read()
    n = struct.unpack_from('<I', b, 12)[0]
    g = json.loads(b[20:20 + n])
    buf = memoryview(b)[28 + n:]

    def view(i):
        v = g['bufferViews'][i]
        o = v.get('byteOffset', 0)
        return bytes(buf[o:o + v['byteLength']])

    def acc(i):
        a = g['accessors'][i]
        v = g['bufferViews'][a['bufferView']]
        o = v.get('byteOffset', 0) + a.get('byteOffset', 0)
        dt = np.dtype(COMP[a['componentType']])
        k = NCOMP[a['type']]
        arr = np.frombuffer(buf, dtype=dt, count=a['count'] * k, offset=o)
        return arr.reshape(a['count'], k) if k > 1 else arr.copy()

    p = g['meshes'][0]['primitives'][0]
    pos = acc(p['attributes']['POSITION']).astype(np.float64)
    uv = acc(p['attributes']['TEXCOORD_0']).astype(np.float32)
    idx = acc(p['indices']).astype(np.uint32).reshape(-1, 3)
    mat = g['materials'][0]['pbrMetallicRoughness']
    tex = lambda key: view(g['images'][g['textures'][mat[key]['index']]['source']]['bufferView'])
    return pos, uv, idx, tex('baseColorTexture'), tex('metallicRoughnessTexture')


def smooth_normals(pos, idx):
    n = np.zeros_like(pos)
    a, b, c = pos[idx[:, 0]], pos[idx[:, 1]], pos[idx[:, 2]]
    f = np.cross(b - a, c - a)
    for k in range(3):
        np.add.at(n, idx[:, k], f)
    l = np.linalg.norm(n, axis=1, keepdims=True)
    l[l == 0] = 1
    return (n / l).astype(np.float32)


def write_glb(path, name, pos, nrm, uv, idx, color_jpg, mr_jpg, metallic=1.0, roughness=1.0):
    pos = pos.astype(np.float32)
    parts, views, accs = bytearray(), [], []

    def add(data, target=None):
        parts.extend(b'\0' * ((-len(parts)) % 4))
        v = {'buffer': 0, 'byteOffset': len(parts), 'byteLength': len(data)}
        if target: v['target'] = target
        parts.extend(data)
        views.append(v)
        return len(views) - 1

    def add_acc(arr, typ, ctype, target, minmax=False):
        a = {'bufferView': add(arr.tobytes(), target), 'componentType': ctype, 'count': len(arr), 'type': typ}
        if minmax:
            a['min'] = arr.min(axis=0).tolist(); a['max'] = arr.max(axis=0).tolist()
        accs.append(a)
        return len(accs) - 1

    ip = add_acc(pos, 'VEC3', 5126, 34962, True)
    inn = add_acc(nrm.astype(np.float32), 'VEC3', 5126, 34962)
    iu = add_acc(uv.astype(np.float32), 'VEC2', 5126, 34962)
    ii = add_acc(idx.astype(np.uint32).reshape(-1), 'SCALAR', 5125, 34963)
    vc = add(color_jpg)
    vm = add(mr_jpg)
    g = {
        'asset': {'version': '2.0', 'generator': 'Kari tools/naval/hi3d_build.py'},
        'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'mesh': 0, 'name': name}],
        'meshes': [{'name': name, 'primitives': [{'attributes': {'POSITION': ip, 'NORMAL': inn, 'TEXCOORD_0': iu}, 'indices': ii, 'material': 0}]}],
        'materials': [{'name': name, 'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicRoughnessTexture': {'index': 1}, 'metallicFactor': metallic, 'roughnessFactor': roughness}}],
        'textures': [{'source': 0, 'sampler': 0}, {'source': 1, 'sampler': 0}],
        'samplers': [{'magFilter': 9729, 'minFilter': 9987, 'wrapS': 33071, 'wrapT': 33071}],
        'images': [{'bufferView': vc, 'mimeType': 'image/jpeg'}, {'bufferView': vm, 'mimeType': 'image/jpeg'}],
        'accessors': accs, 'bufferViews': views,
    }
    parts.extend(b'\0' * ((-len(parts)) % 4))
    g['buffers'] = [{'byteLength': len(parts)}]
    j = json.dumps(g, separators=(',', ':')).encode()
    j += b' ' * ((-len(j)) % 4)
    with open(path, 'wb') as h:
        h.write(struct.pack('<4sII', b'glTF', 2, 28 + len(j) + len(parts)))
        h.write(struct.pack('<I4s', len(j), b'JSON')); h.write(j)
        h.write(struct.pack('<I4s', len(parts), b'BIN\0')); h.write(parts)
