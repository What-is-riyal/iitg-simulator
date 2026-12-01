import json, math, sys, numpy as np, shapely
from shapely.geometry import Polygon, shape
from PIL import Image
from scipy import ndimage as ndi
import rasterio.features as rf
from affine import Affine
sys.path.insert(0, '.')
from satpx import px
Image.MAX_IMAGE_PIXELS = None
W = json.load(open('site/world.json')); LAT0, LON0, KX, KZ = W['origin']
MOS = np.asarray(Image.open('sat/mosaic.jpg').convert('RGB')).astype(np.float32)
ac = [b for b in W['buildings'] if b.get('n') == 'Academic Complex'][0]
acp = Polygon(ac['p']).buffer(6)
x0, z0, x1, z1 = acp.bounds; R = .5
nx, nz = int((x1 - x0) / R), int((z1 - z0) / R)
xs = x0 + (np.arange(nx) + .5) * R; zs = z0 + (np.arange(nz) + .5) * R
X, Z = np.meshgrid(xs, zs)
pts = [px(LAT0 - z / KZ, LON0 + x / KX) for x, z in zip(X.ravel(), Z.ravel())]
PX = np.array([p[0] for p in pts]); PY = np.array([p[1] for p in pts])
c = np.stack([ndi.map_coordinates(MOS[..., k], [PY, PX], order=1) for k in range(3)], -1).reshape(nz, nx, 3)
Rr, G, B = c[..., 0], c[..., 1], c[..., 2]; L = c.mean(-1); exg = 2 * G - Rr - B
tile = (Rr - G > 17) & (Rr - B > 14) & (L > 75)       # terracotta roofs
panel = (L < 110) & (B - G > 3) & (Rr - G > 1)         # purple-blue solar panels
veg = exg > 8
roof = (tile | panel) & ~veg
inside = rf.rasterize([(acp, 1)], out_shape=(nz, nx), transform=Affine(R, 0, x0, 0, R, z0)).astype(bool)
roof &= inside
roof = ndi.binary_closing(roof, iterations=2); roof = ndi.binary_opening(roof, iterations=2)
lab, n = ndi.label(roof)
sizes = ndi.sum(roof, lab, range(1, n + 1))
keep = np.isin(lab, [i + 1 for i, s in enumerate(sizes) if s * R * R > 120])
out = []
for geom, v in rf.shapes(keep.astype(np.uint8), mask=keep, transform=Affine(R, 0, x0, 0, R, z0)):
    p = shape(geom).simplify(1.3).buffer(0)
    for q in (p.geoms if p.geom_type == 'MultiPolygon' else [p]):
        if q.area < 120: continue
        holes = [[[round(a, 2), round(b, 2)] for a, b in h.coords][:-1] for h in q.interiors if Polygon(h).area > 40]
        out.append({'p': [[round(a, 2), round(b, 2)] for a, b in q.exterior.coords][:-1], 'q': holes, 'area': q.area})
print('segments', len(out), 'total roof area', int(sum(o['area'] for o in out)))
json.dump(out, open('sat/ac_segments.json', 'w'))
# preview
from PIL import ImageDraw
img = Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(img)
for o in out:
    d.polygon([((a - x0) / R, (b - z0) / R) for a, b in o['p']], outline=(255, 255, 0))
    for h in o['q']: d.polygon([((a - x0) / R, (b - z0) / R) for a, b in h], outline=(0, 255, 255))
img.save('sat/ac_seg.jpg', quality=90)

# replace the single OSM outline with the segmented blocks, and add the boulevard corridors
import zlib
W['buildings'] = [b for b in W['buildings'] if b.get('n') != 'Academic Complex']
for i, o in enumerate(out):
    q = Polygon(o['p'], o['q'])
    mk = rf.rasterize([(q, 1)], out_shape=(nz, nx), transform=Affine(R, 0, x0, 0, R, z0)).astype(bool)
    col = [int(v) for v in np.median(c[mk], 0)] if mk.sum() > 10 else [170, 120, 100]
    core = len(o['q']) > 0 and q.area > 1500
    W['buildings'].append({'p': o['p'], 'q': o['q'], 'f': 5 if core else 4, 's': 1, 'r': 'flat', 'h': zlib.crc32(str(i).encode()) % 997, 'c': col, 'k': 'university'})
cx, cz = acp.centroid.x, acp.centroid.y
W['pois'] = [p for p in W['pois'] if p['n'] != 'Academic Complex'] + [{'n': 'Academic Complex', 'k': 'university', 'p': [round(cx, 1), round(cz, 1)]}]
W['corridors'] = [{'x': round(x0 + 155 * R, 1), 'z0': round(z0 + 8, 1), 'z1': round(z1 - 8, 1), 'w': 3.6}, {'x': round(x0 + 268 * R, 1), 'z0': round(z0 + 8, 1), 'z1': round(z1 - 8, 1), 'w': 3.6}]
json.dump(W, open('site/world.json', 'w'), separators=(',', ':'))
print('wrote', len(out), 'blocks; corridors at x', [c_['x'] for c_ in W['corridors']])
