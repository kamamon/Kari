# GLB の形・UV・面・絵を読む（hi3d_source の道具が使う）
import json, struct, io
import numpy as np
from PIL import Image
CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}
def load(p):
    b = open(p, 'rb').read()
    jl = struct.unpack_from('<I', b, 12)[0]
    j = json.loads(b[20:20 + jl])
    bin_off = 20 + jl + 8
    def acc(i):
        a = j['accessors'][i]; bv = j['bufferViews'][a['bufferView']]
        o = bin_off + bv.get('byteOffset', 0) + a.get('byteOffset', 0)
        n = a['count'] * NC[a['type']]
        arr = np.frombuffer(b, dtype=CT[a['componentType']], count=n, offset=o)
        return arr.reshape(a['count'], NC[a['type']]) if NC[a['type']] > 1 else arr
    pr = j['meshes'][0]['primitives'][0]
    P = acc(pr['attributes']['POSITION']).astype(np.float64)
    UV = acc(pr['attributes']['TEXCOORD_0']).astype(np.float64)
    F = acc(pr['indices']).astype(np.int64).reshape(-1, 3)
    imgs = []
    for im in j['images']:
        bv = j['bufferViews'][im['bufferView']]
        o = bin_off + bv.get('byteOffset', 0)
        imgs.append(Image.open(io.BytesIO(b[o:o + bv['byteLength']])).convert('RGB'))
    return P, UV, F, imgs
