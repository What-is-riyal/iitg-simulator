import json, math, sys, numpy as np, pyarrow.parquet as pq, shapely
sys.path.insert(0, '.')
from satpx import px as satpx
from PIL import Image, ImageDraw
Image.MAX_IMAGE_PIXELS = None
MOS = Image.open('sat/mosaic.jpg').convert('RGB'); MOSA = np.asarray(MOS)
def roof_rgb(poly_ll):
    pts = [satpx(lat, lon) for lon, lat in poly_ll]
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    x0, y0, x1, y1 = int(min(xs)), int(min(ys)), int(max(xs)) + 1, int(max(ys)) + 1
    if x0 < 0 or y0 < 0 or x1 >= MOSA.shape[1] or y1 >= MOSA.shape[0] or x1 - x0 < 2 or y1 - y0 < 2: return None
    mk = Image.new('L', (x1 - x0, y1 - y0), 0); ImageDraw.Draw(mk).polygon([(x - x0, y - y0) for x, y in pts], fill=255)
    m = np.asarray(mk) > 0; px_ = MOSA[y0:y1, x0:x1][m]
    return [int(v) for v in np.median(px_, 0)] if len(px_) > 3 else None
from shapely.geometry import Polygon
SITE = sys.argv[1]
W = json.load(open(f'{SITE}/world.json'))
LAT0, LON0, KX, KZ = W['origin']; XMIN, XMAX, ZMIN, ZMAX = W['bounds']
P = lambda lon, lat: (round((lon - LON0) * KX, 2), round(-(lat - LAT0) * KZ, 2))
campus = Polygon(W['campus'])
osm_by_name = {b['n']: b for b in W['buildings'] if b['n']}
def h32(s):
    h = 2166136261
    for ch in s.encode(): h = ((h ^ ch) * 16777619) & 0xffffffff
    return h
out = []
import rasterio.features as rf
from affine import Affine
def courtyards(pp):
    x0, z0, x1, z1 = pp.bounds; nx, nz = int(x1 - x0) + 1, int(z1 - z0) + 1
    xs = x0 + np.arange(nx) + .5; zs = z0 + np.arange(nz) + .5
    X, Z = np.meshgrid(xs, zs)
    lon = LON0 + X / KX; lat = LAT0 - Z / KZ
    pts = [satpx(la, lo) for la, lo in zip(lat.ravel(), lon.ravel())]
    PX = np.clip(np.array([p[0] for p in pts]).astype(int), 0, MOSA.shape[1] - 1); PY = np.clip(np.array([p[1] for p in pts]).astype(int), 0, MOSA.shape[0] - 1)
    c = MOSA[PY, PX].astype(np.float32).reshape(nz, nx, 3)
    exg = 2 * c[..., 1] - c[..., 0] - c[..., 2]
    inside = rf.rasterize([(pp, 1)], out_shape=(nz, nx), transform=Affine(1, 0, x0, 0, 1, z0)).astype(bool)
    from scipy import ndimage as ndi
    m = ndi.binary_opening((exg > 10) & inside, iterations=2)
    m &= ndi.binary_erosion(inside, iterations=3)
    res = []
    for geom, v in rf.shapes(m.astype(np.uint8), mask=m, transform=Affine(1, 0, x0, 0, 1, z0)):
        h = shapely.geometry.shape(geom).simplify(1.0)
        if h.area > 60 and h.geom_type == 'Polygon':
            res.append([[round(q[0], 2), round(q[1], 2)] for q in h.exterior.coords][:-1])
    return res
for b in pq.read_table('ovt/buildings.parquet').to_pylist():
    g = shapely.from_wkb(b['geometry'])
    polys = list(g.geoms) if g.geom_type == 'MultiPolygon' else [g]
    for poly in polys:
        ring = [P(x, y) for x, y in poly.exterior.coords]
        pp = Polygon(ring).simplify(.35)
        if pp.is_empty or pp.area < 12: continue
        c = pp.centroid
        if not (XMIN + 30 < c.x < XMAX - 30 and ZMIN + 30 < c.y < ZMAX - 30): continue
        ring = [list(p) for p in pp.exterior.coords][:-1]
        if len(ring) < 3: continue
        holes = [[list(q) for q in h.coords][:-1] for h in pp.interiors if Polygon(h).area > 20]
        if pp.area > 1200: holes += courtyards(pp)
        rgb = roof_rgb(list(poly.exterior.coords))
        name = (b['names'] or {}).get('primary') if b['names'] else None
        cls = b['class']; A = pp.area; inc = campus.contains(c); hs = h32(b['id'])
        src = b['sources'][0]['dataset'] if b['sources'] else ''
        osm = osm_by_name.get(name) if name else None
        # floors
        if osm: f = osm['l']
        elif b['num_floors']: f = b['num_floors']
        elif inc: f = 1 if A < 45 else 2 if A < 150 else 3 + (hs % 2) if A < 700 else 4
        else: f = 1 if A < 35 else 1 + (hs % 2) if A < 130 else 2 + (hs % 2) if A < 450 else 3 + (hs % 2)
        # style: 0 hostel, 1 academic, 2 quarters, 3 village house, 4 shed
        if inc:
            if cls == 'dormitory' or (name and 'Hostel' in name): s = 0
            elif cls in ('university', 'office', 'library', 'hospital', 'hotel', 'college') or A > 1400: s = 1
            elif A < 45: s = 4
            else: s = 2
        else: s = 3 if A < 220 else 2
        roof = 'gable' if (s in (3, 4) and A < 260) else 'flat'
        rec = {'p': ring, 'f': round(f, 1), 's': s, 'r': roof, 'h': hs % 997}
        if holes: rec['q'] = holes
        if rgb: rec['c'] = rgb
        if name: rec['n'] = name
        if cls: rec['k'] = cls
        if osm and osm.get('a'): rec['a'] = osm['a']
        if roof == 'gable':
            mrr = list(pp.minimum_rotated_rectangle.exterior.coords)[:4]
            e1 = (mrr[1][0] - mrr[0][0], mrr[1][1] - mrr[0][1]); e2 = (mrr[2][0] - mrr[1][0], mrr[2][1] - mrr[1][1])
            l1, l2 = math.hypot(*e1), math.hypot(*e2)
            ang = math.atan2(e1[1], e1[0]) if l1 >= l2 else math.atan2(e2[1], e2[0])
            rc = pp.minimum_rotated_rectangle.centroid
            rec['o'] = [round(rc.x, 2), round(rc.y, 2), round(ang, 4), round(max(l1, l2), 2), round(min(l1, l2), 2)]
        out.append(rec)
# library / unnamed OSM extras kept by matching: OSM library had no name
W['buildings'] = out
# land cover onto the 10 m terrain grid
a = np.load('ovt/worldcover.npy'); tr = json.load(open('ovt/worldcover_tr.json'))
TR = 10; NX = (XMAX - XMIN) // TR + 1; NZ = (ZMAX - ZMIN) // TR + 1
code = {10: 't', 20: 's', 30: 'g', 40: 'c', 50: 'b', 60: 'r', 70: 'r', 80: 'w', 90: 'm', 95: 'm', 100: 'g'}
rows = []
for j in range(NZ):
    z = ZMIN + j * TR; lat = LAT0 - z / KZ; r = int((lat - tr[5]) / tr[4])
    row = []
    for i in range(NX):
        x = XMIN + i * TR; lon = LON0 + x / KX; c = int((lon - tr[2]) / tr[0])
        v = a[r, c] if 0 <= r < a.shape[0] and 0 <= c < a.shape[1] else 30
        row.append(code.get(int(v), 'g'))
    rows.append(''.join(row))
W['cover'] = {'n': [NX, NZ], 'res': TR, 'rows': rows}
json.dump(W, open(f'{SITE}/world.json', 'w'), separators=(',', ':'))
import collections
print(len(out), collections.Counter(b['s'] for b in out), collections.Counter(b['r'] for b in out))
print('named', sorted({b.get('n') for b in out if b.get('n')}))
