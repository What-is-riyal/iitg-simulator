import json, math, sys, numpy as np
from PIL import Image
from scipy import ndimage as ndi
sys.path.insert(0, '.')
from satpx import px, ll
Image.MAX_IMAGE_PIXELS = None
W = json.load(open('site/world.json')); LAT0, LON0, KX, KZ = W['origin']
mos = np.asarray(Image.open('sat/mosaic.jpg').convert('RGB')).astype(np.float32)
MH, MW = mos.shape[:2]
# world-aligned extent covered by the mosaic (inset a little)
lat_t, lon_l = ll(0, 0); lat_b, lon_r = ll(MW - 1, MH - 1)
GX0 = math.ceil((lon_l - LON0) * KX) + 5; GX1 = math.floor((lon_r - LON0) * KX) - 5
GZ0 = math.ceil(-(lat_t - LAT0) * KZ) + 5; GZ1 = math.floor(-(lat_b - LAT0) * KZ) - 5
print('ground extent', GX0, GX1, GZ0, GZ1)
def resample(res):
    nx, nz = int((GX1 - GX0) / res), int((GZ1 - GZ0) / res)
    xs = GX0 + (np.arange(nx) + .5) * res; zs = GZ0 + (np.arange(nz) + .5) * res
    lon = LON0 + xs / KX; lat = LAT0 - zs / KZ
    n = 2 ** 18; z0x, x0t, y0t = [int(v) for v in open('sat/meta.txt').read().split()[:3]]
    pxx = ((lon + 180) / 360 * n - x0t) * 256
    lr = np.radians(lat); pyy = ((1 - np.arcsinh(np.tan(lr)) / math.pi) / 2 * n - y0t) * 256
    PX, PY = np.meshgrid(pxx, pyy)
    out = np.stack([ndi.map_coordinates(mos[..., c], [PY, PX], order=1, mode='nearest') for c in range(3)], -1)
    return out, nx, nz
# 1) ground texture, 4096 on the long side
res = max(GX1 - GX0, GZ1 - GZ0) / 4096
img, nx, nz = resample(res)
Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save('site/ground.jpg', quality=80, optimize=True, progressive=True)
print('ground.jpg', nx, nz, round(res, 3), 'm/px')
# 2) analysis at 1 m
a, ax, az = resample(1.0)
R, G, B = a[..., 0], a[..., 1], a[..., 2]
L = (R + G + B) / 3; exg = (2 * G - R - B)
veg = exg > 12
mean = ndi.uniform_filter(L, 5); sd = np.sqrt(np.maximum(ndi.uniform_filter(L * L, 5) - mean * mean, 0))
sdm = ndi.uniform_filter(sd, 7)
tree = (veg & (sdm > 13.5) & (L < 140)) | ((L < 72) & (exg > 3) & (G >= R))
tree = ndi.binary_opening(tree, iterations=1); tree = ndi.binary_closing(tree, iterations=2)
lawn = veg & ~tree & (sdm < 12.5)
# exclude building footprints, roads, water from trees
from PIL import ImageDraw
mk = Image.new('L', (ax, az), 0); dr = ImageDraw.Draw(mk)
P = lambda p: ((p[0] - GX0), (p[1] - GZ0))
for b in W['buildings']: dr.polygon([P(p) for p in b['p']], fill=255)
for r in W['roads']: dr.line([P(p) for p in r['p']], fill=255, width=max(2, int(r['w'])))
for w in W['water']: dr.polygon([P(p) for p in w['p']], fill=255)
block = np.asarray(mk) > 0
tree &= ~ndi.binary_dilation(block, iterations=2); lawn &= ~block
# crowns: local maxima of the distance transform
dist = ndi.distance_transform_edt(tree)
sm = ndi.gaussian_filter(dist, 1.2)
peaks = (sm == ndi.maximum_filter(sm, size=7)) & (dist >= 1.6)
ys, xs = np.nonzero(peaks)
rads = dist[ys, xs]
order = np.argsort(-rads); keep = []; occ = np.zeros_like(tree, dtype=bool)
for i in order:
    y, x, r = ys[i], xs[i], rads[i]
    if occ[y, x]: continue
    r = min(max(r * 1.6, 3.6), 7.0); keep.append((x, y, r)); rr = max(3, int(r * .8))
    occ[max(0, y - rr):y + rr + 1, max(0, x - rr):x + rr + 1] = True
# fill the rest of the canopy (dense forest) with crowns on a jittered grid
rng = np.random.default_rng(3); SP = 7.5
for gy in np.arange(SP / 2, az, SP):
    for gx in np.arange(SP / 2, ax, SP):
        x = int(gx + rng.uniform(-2.5, 2.5)); y = int(gy + rng.uniform(-2.5, 2.5))
        if 0 <= x < ax and 0 <= y < az and tree[y, x] and not occ[y, x]:
            r = float(min(max(dist[y, x] * 1.4, 4.2), 6.5)); keep.append((x, y, r)); rr = 4
            occ[max(0, y - rr):y + rr + 1, max(0, x - rr):x + rr + 1] = True
trees = []
for x, y, r in keep:
    c = a[int(y), int(x)]
    trees.append([round(GX0 + x + .5, 1), round(GZ0 + y + .5, 1), round(min(float(r), 10), 1), int(c[0]), int(c[1]), int(c[2])])
print('tree pixels %.1f%%' % (tree.mean() * 100), 'lawn %.1f%%' % (lawn.mean() * 100), 'trees', len(trees))
json.dump({'ext': [GX0, GX1, GZ0, GZ1], 'trees': trees}, open('site/sat.json', 'w'), separators=(',', ':'))
# 3) lawn/grass density at 2 m as a PNG (R = grass, G = tree canopy)
lw = ndi.zoom(ndi.uniform_filter(lawn.astype(np.float32), 3), .5, order=1)
tr = ndi.zoom(ndi.uniform_filter(tree.astype(np.float32), 3), .5, order=1)
Image.fromarray(np.stack([np.clip(lw * 255, 0, 255), np.clip(tr * 255, 0, 255), np.zeros_like(lw)], -1).astype(np.uint8)).save('site/lawn.png', optimize=True)
dbg = (a * .5).astype(np.uint8); dbg[tree] = [20, 160, 20]; dbg[lawn] = [200, 230, 120]
Image.fromarray(dbg).resize((ax // 3, az // 3)).save('sat/debug_cls.jpg')
# 4) ground-material map at 1 m (R lawn, G paving, B forest floor; bare earth is the remainder)
sat_ = (np.max(a, -1) - np.min(a, -1))
paved = (~veg) & (sat_ < 22) & (L > 92)
treeS = ndi.binary_opening(veg & (sdm > 13.5) & (L < 140), iterations=1)
rgb = np.stack([veg & ~treeS, paved & ~block, treeS], -1).astype(np.float32)
rgb = np.stack([ndi.gaussian_filter(rgb[..., c], .8) for c in range(3)], -1)
s_ = rgb.sum(-1, keepdims=True); rgb = rgb / np.maximum(s_, 1)
Image.fromarray(np.clip(rgb * 255, 0, 255).astype(np.uint8)).save('site/mat.png', optimize=True)
print('mat.png', rgb.shape, 'paved %.1f%%' % (paved.mean() * 100))
