import json, struct, sys, os, io
from PIL import Image
def pack(src, dst, tex=512):
    d = os.path.dirname(src); g = json.load(open(src))
    blob = bytearray(open(os.path.join(d, g['buffers'][0]['uri']), 'rb').read())
    def add(b):
        while len(blob) % 4: blob.append(0)
        off = len(blob); blob.extend(b); g['bufferViews'].append({'buffer': 0, 'byteOffset': off, 'byteLength': len(b)}); return len(g['bufferViews']) - 1
    for im in g.get('images', []):
        if 'uri' not in im: continue
        p = Image.open(os.path.join(d, im['uri'])); p.thumbnail((tex, tex))
        bio = io.BytesIO(); p.convert('RGB').save(bio, 'JPEG', quality=85)
        im['bufferView'] = add(bio.getvalue()); im['mimeType'] = 'image/jpeg'; del im['uri']
    while len(blob) % 4: blob.append(0)
    g['buffers'] = [{'byteLength': len(blob)}]
    js = json.dumps(g, separators=(',', ':')).encode()
    while len(js) % 4: js += b' '
    out = struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob)) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(blob), 0x004E4942) + bytes(blob)
    open(dst, 'wb').write(out)
for a in sys.argv[1:]:
    pack(f'models_src/{a}/{a}.gltf', f'site/models/{a}.glb'); print('ok', a, os.path.getsize(f'site/models/{a}.glb') // 1024, 'KB')
