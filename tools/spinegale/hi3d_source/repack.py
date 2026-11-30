# 減らした形（Blender の出力）に、元の絵 2 枚を 2048 px にして付け、静止モデルの GLB を書く（一度だけ使った道具。ビルドでは走らない）
# 使い方: python3 -I repack.py <減らした GLB> <元の Hi3D の GLB> <出力>
import io, json, struct, sys, hashlib
import numpy as np
from PIL import Image
sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent))
from glb_load import load, CT, NC
dec, orig, out = sys.argv[1], sys.argv[2], sys.argv[3]
b = open(dec, 'rb').read(); jl = struct.unpack_from('<I', b, 12)[0]; j = json.loads(b[20:20 + jl]); off = 20 + jl + 8
def acc(i):
    a = j['accessors'][i]; bv = j['bufferViews'][a['bufferView']]
    o = off + bv.get('byteOffset', 0) + a.get('byteOffset', 0); n = a['count'] * NC[a['type']]
    arr = np.frombuffer(b, dtype=CT[a['componentType']], count=n, offset=o)
    return arr.reshape(a['count'], NC[a['type']]) if NC[a['type']] > 1 else arr
pr = j['meshes'][0]['primitives'][0]
P = acc(pr['attributes']['POSITION']).astype('<f4'); UV = acc(pr['attributes']['TEXCOORD_0']).astype('<f4'); F = acc(pr['indices']).astype('<u4')
print('dec', len(P), 'verts', len(F) // 3, 'tris', 'uv range', UV.min(0), UV.max(0))
_, _, _, imgs = load(orig)
blobs = []
for k, im in enumerate(imgs):
    im = im.copy(); im.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
    o = io.BytesIO(); im.save(o, 'JPEG', quality=90 if k == 0 else 86, subsampling=0); blobs.append(o.getvalue())
    print('image', k, im.size, len(blobs[-1]))
bin_ = bytearray(); views = []; accs = []
def add(data, target=None):
    while len(bin_) % 4: bin_.append(0)
    v = {'buffer': 0, 'byteOffset': len(bin_), 'byteLength': len(data)}
    if target: v['target'] = target
    bin_.extend(data); views.append(v); return len(views) - 1
pa = len(accs); accs.append({'bufferView': add(P.tobytes(), 34962), 'componentType': 5126, 'count': len(P), 'type': 'VEC3', 'min': P.min(0).tolist(), 'max': P.max(0).tolist()})
ua = len(accs); accs.append({'bufferView': add(UV.tobytes(), 34962), 'componentType': 5126, 'count': len(UV), 'type': 'VEC2'})
ia = len(accs); accs.append({'bufferView': add(F.tobytes(), 34963), 'componentType': 5125, 'count': len(F), 'type': 'SCALAR'})
iv = [add(x) for x in blobs]
doc = {'asset': {'version': '2.0', 'generator': 'Kari tools: Hi3D source reduced in Blender (Decimate collapse) + 2048 px textures'},
       'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'name': 'spinegale_hi3d', 'mesh': 0}],
       'meshes': [{'name': 'spinegale_hi3d', 'primitives': [{'attributes': {'POSITION': pa, 'TEXCOORD_0': ua}, 'indices': ia, 'material': 0}]}],
       'materials': [{'name': 'pbr_material', 'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicRoughnessTexture': {'index': 1}, 'metallicFactor': 1.0, 'roughnessFactor': 1.0}}],
       'textures': [{'source': 0}, {'source': 1}], 'images': [{'bufferView': iv[0], 'mimeType': 'image/jpeg'}, {'bufferView': iv[1], 'mimeType': 'image/jpeg'}],
       'accessors': accs, 'bufferViews': views, 'buffers': [{'byteLength': len(bin_)}]}
js = json.dumps(doc, separators=(',', ':')).encode()
js += b' ' * ((4 - len(js) % 4) % 4)
while len(bin_) % 4: bin_.append(0)
glb = struct.pack('<4sII', b'glTF', 2, 12 + 8 + len(js) + 8 + len(bin_)) + struct.pack('<I4s', len(js), b'JSON') + js + struct.pack('<I4s', len(bin_), b'BIN\x00') + bytes(bin_)
open(out, 'wb').write(glb)
print('wrote', out, len(glb), hashlib.sha256(glb).hexdigest())
