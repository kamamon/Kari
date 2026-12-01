"""紡嵐蛛アラグネルの元のモデル（利用者の Hi3D。A3.glb）を、リポジトリに入れる大きさへ減らす（一度だけ使う道具。ビルドでは走らない）。

  gltfpack 0.25 -i A3.glb -o dec.glb -si 0.1 -noq            （200 万三角形 → 約 20 万三角形。絵の位置は保つ）
  python3 tools/aragnel/hi3d_source/prepare.py dec.glb art-source/monster/aragnel/hi3d/aragnel_hi3d.glb

絵 2 枚（PNG 4096）を、色 4096・金属と粗さ 2048 の JPEG（品質 90）へ直して書き直す。形と UV は、gltfpack の出力のまま。
作りは霧翼竜・焔殻竜（tools/wyvern/README.md の「出どころ」）と同じ。
"""
import io, json, struct, sys
from PIL import Image

src, dst = sys.argv[1], sys.argv[2]
b = open(src, 'rb').read()
n = struct.unpack_from('<I', b, 12)[0]
g = json.loads(b[20:20 + n])
buf = memoryview(b)[28 + n:]
views = g['bufferViews']
img_views = {im['bufferView'] for im in g['images']}
out = bytearray()
new_views = []
for i, v in enumerate(views):
    data = bytes(buf[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']])
    if i in img_views:
        k = next(j for j, im in enumerate(g['images']) if im['bufferView'] == i)
        tex = next(t for t, x in enumerate(g['textures']) if x['source'] == k)
        im = Image.open(io.BytesIO(data)).convert('RGB')
        size = 4096 if tex == g['materials'][0]['pbrMetallicRoughness']['baseColorTexture']['index'] else 2048
        if im.size[0] != size: im = im.resize((size, size), Image.LANCZOS)
        o = io.BytesIO(); im.save(o, 'JPEG', quality=90); data = o.getvalue()
        g['images'][k]['mimeType'] = 'image/jpeg'
    out.extend(b'\0' * ((-len(out)) % 4))
    nv = dict(v); nv['byteOffset'] = len(out); nv['byteLength'] = len(data)
    out.extend(data)
    new_views.append(nv)
g['bufferViews'] = new_views
out.extend(b'\0' * ((-len(out)) % 4))
g['buffers'] = [{'byteLength': len(out)}]
j = json.dumps(g, separators=(',', ':')).encode(); j += b' ' * ((-len(j)) % 4)
with open(dst, 'wb') as h:
    h.write(struct.pack('<4sII', b'glTF', 2, 28 + len(j) + len(out)))
    h.write(struct.pack('<I4s', len(j), b'JSON')); h.write(j)
    h.write(struct.pack('<I4s', len(out), b'BIN\0')); h.write(out)
print(dst, len(j) + len(out) + 28)
