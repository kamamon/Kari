#!/usr/bin/env python3
"""Restore the exact original concept PNGs. Python standard library only."""
import hashlib, json, pathlib, struct
root = pathlib.Path(__file__).resolve().parent
manifest = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
results = []
for entry in manifest['images']:
    base = root / entry['path']
    data = b''
    for i, expected in enumerate(entry['parts'], 1):
        chunk = (base.parent / 'original_parts' / (base.name + '.png.part%02d' % i)).read_bytes()
        digest = hashlib.sha1(b'blob ' + str(len(chunk)).encode() + b'\x00' + chunk).hexdigest()
        if digest != expected:
            raise ValueError(f'{base.name}: part {i} hash mismatch')
        data += chunk
    if len(data) != entry['bytes'] or hashlib.sha256(data).hexdigest() != entry['sha256']:
        raise ValueError(f'{base.name}: original PNG size or hash mismatch')
    if data[:8] != b'\x89PNG\r\n\x1a\n' or list(struct.unpack('>II', data[16:24])) != entry['dim']:
        raise ValueError(f'{base.name}: invalid PNG signature or dimensions')
    dest = base.with_suffix('.png')
    if dest.exists() and dest.read_bytes() != data:
        raise FileExistsError(f'{dest}: refusing to overwrite different file')
    results.append((dest, data))
for dest, data in results:
    dest.write_bytes(data)
    print(f'OK: {dest.relative_to(root)} ({len(data)} bytes)')
