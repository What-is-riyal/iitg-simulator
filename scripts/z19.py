import math, urllib.request, os, time, json, concurrent.futures as cf
W = json.load(open('site/world.json')); LAT0, LON0, KX, KZ = W['origin']
DX0, DX1, DZ0, DZ1 = -660, 660, -560, 760      # detail area (central campus, Library, hostels, Academic Complex)
z = 19
def tile(lat, lon): n = 2 ** z; return (lon + 180) / 360 * n, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
xa, ya = tile(LAT0 - DZ0 / KZ, LON0 + DX0 / KX); xb, yb = tile(LAT0 - DZ1 / KZ, LON0 + DX1 / KX)
xs = range(int(xa), int(xb) + 1); ys = range(int(ya), int(yb) + 1)
os.makedirs('sat19', exist_ok=True)
print(len(xs) * len(ys), 'tiles', flush=True)
def get(xy):
    x, y = xy; f = f'sat19/{x}_{y}.jpg'
    if os.path.exists(f) and os.path.getsize(f) > 500: return 0
    u = f'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'
    for t in range(4):
        try: d = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'campus-sim-builder/0.1'}), timeout=40).read(); open(f, 'wb').write(d); return len(d)
        except Exception: time.sleep(2 + 3 * t)
    return -1
with cf.ThreadPoolExecutor(6) as ex: r = list(ex.map(get, [(x, y) for x in xs for y in ys]))
print('fail', sum(1 for v in r if v < 0), flush=True)
json.dump({'z': z, 'x0': xs.start, 'y0': ys.start, 'nx': len(xs), 'ny': len(ys), 'ext': [DX0, DX1, DZ0, DZ1]}, open('sat19/meta.json', 'w'))
