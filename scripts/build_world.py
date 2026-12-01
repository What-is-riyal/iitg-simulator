import json, math, sys
SRC = sys.argv[1]; OUT = sys.argv[2]
els = {}
for f in ('map1.json', 'map2.json'):
    for e in json.load(open(f'{SRC}/{f}'))['elements']:
        els[(e['type'], e['id'])] = e
nodes = {i: e for (t, i), e in els.items() if t == 'node'}
ways = {i: e for (t, i), e in els.items() if t == 'way'}
rels = [e for (t, i), e in els.items() if t == 'relation']

LAT0, LON0 = 26.1910, 91.6945
KX = math.cos(math.radians(LAT0)) * 111320.0
KZ = 110700.0
def P(n):  # -> [x, z] metres, x east, z south
    return [round((n['lon'] - LON0) * KX, 1), round(-(n['lat'] - LAT0) * KZ, 1)]
XMIN, XMAX, ZMIN, ZMAX = -1400, 1400, -1500, 1500

def coords(w):
    return [P(nodes[n]) for n in w['nodes'] if n in nodes]
def inside(pts, pad=0):
    return any(XMIN - pad < x < XMAX + pad and ZMIN - pad < z < ZMAX + pad for x, z in pts)
def area(r):
    return 0.5 * sum(r[i][0] * r[i - 1][1] - r[i - 1][0] * r[i][1] for i in range(len(r)))
def centroid(r):
    return [round(sum(p[0] for p in r) / len(r), 1), round(sum(p[1] for p in r) / len(r), 1)]
def ring_ok(r):
    if len(r) > 3 and r[0] == r[-1]: r = r[:-1]
    return r if len(r) >= 3 else None

def assemble(rel, role='outer'):
    segs = [coords(ways[m['ref']]) for m in rel['members'] if m['type'] == 'way' and m['role'] == role and m['ref'] in ways]
    segs = [s for s in segs if len(s) >= 2]
    rings = []
    while segs:
        cur = segs.pop(0)
        changed = True
        while cur[0] != cur[-1] and changed:
            changed = False
            for i, s in enumerate(segs):
                if s[0] == cur[-1]: cur += s[1:]
                elif s[-1] == cur[-1]: cur += s[::-1][1:]
                elif s[-1] == cur[0]: cur = s + cur[1:]
                elif s[0] == cur[0]: cur = s[::-1] + cur[1:]
                else: continue
                segs.pop(i); changed = True; break
        if cur[0] == cur[-1]: rings.append(cur)
    return rings

def levels(t, kind):
    if 'building:levels' in t:
        try: return float(t['building:levels'])
        except: pass
    if 'height' in t:
        try: return float(t['height']) / 3.4
        except: pass
    return {'dormitory': 5, 'university': 4, 'office': 4, 'hotel': 3, 'hospital': 3, 'retail': 2, 'residential': 4}.get(kind, 2)

W = {'buildings': [], 'roads': [], 'water': [], 'areas': [], 'pois': [], 'rail': [], 'streams': []}
ROADW = {'primary': 9, 'secondary': 8, 'tertiary': 7, 'unclassified': 6.5, 'residential': 6, 'service': 4.5,
         'living_street': 5, 'track': 3.5, 'path': 2, 'footway': 2.2, 'pedestrian': 4, 'cycleway': 2.5, 'steps': 2}
AREA_KIND = lambda t: ('pitch' if t.get('leisure') in ('pitch', 'track') or 'Cricket' in t.get('name', '') else
                       'sport' if t.get('leisure') in ('sports_centre', 'stadium') else
                       'pool' if t.get('leisure') == 'swimming_pool' else
                       'park' if t.get('leisure') in ('park', 'garden') else
                       'wood' if t.get('natural') == 'wood' or t.get('landuse') == 'forest' else
                       'wetland' if t.get('natural') == 'wetland' else
                       'residential' if t.get('landuse') == 'residential' else
                       'industrial' if t.get('landuse') in ('industrial', 'railway') else None)

for w in ways.values():
    t = w.get('tags', {})
    if not t: continue
    c = coords(w)
    if len(c) < 2 or not inside(c): continue
    name = t.get('name:en') or t.get('name')
    closed = w['nodes'][0] == w['nodes'][-1]
    if 'building' in t and closed:
        r = ring_ok(c)
        if r and abs(area(r)) > 12:
            W['buildings'].append({'n': name, 'k': t['building'], 'l': levels(t, t['building']), 'p': r,
                                   'a': t.get('amenity') or t.get('leisure')})
    elif 'highway' in t and t['highway'] in ROADW:
        W['roads'].append({'w': ROADW[t['highway']], 't': t['highway'], 'n': name, 'p': c, **({'b': 1} if t.get('bridge') else {})})
    elif t.get('railway') in ('rail',):
        W['rail'].append(c)
    elif t.get('natural') == 'water' and closed:
        r = ring_ok(c)
        if r: W['water'].append({'n': name, 'p': r})
    elif t.get('waterway') in ('stream', 'drain', 'canal'):
        W['streams'].append(c)
    elif closed and AREA_KIND(t):
        r = ring_ok(c)
        if r:
            W['areas'].append({'k': AREA_KIND(t), 'n': name, 'p': r})
            if name and t.get('landuse') == 'residential':  # hostels drawn only as landuse
                W['pois'].append({'n': name, 'k': 'hostel', 'p': centroid(r)})
    if w['id'] == 52435139:
        W['campus'] = ring_ok(c)
    if name and closed and ('building' in t or AREA_KIND(t) in ('pitch', 'sport', 'park')) and inside(c):
        pass

# multipolygons (e.g. the Serpentine)
for r in rels:
    t = r.get('tags', {})
    if t.get('type') != 'multipolygon': continue
    rings = [ring_ok(x) for x in assemble(r)]
    rings = [x for x in rings if x and inside(x)]
    if not rings: continue
    name = t.get('name:en') or t.get('name')
    if t.get('natural') == 'water' and t.get('water') != 'river':
        for x in rings: W['water'].append({'n': name, 'p': x})
    elif 'building' in t:
        for x in rings: W['buildings'].append({'n': name, 'k': t['building'], 'l': levels(t, t['building']), 'p': x, 'a': None})

# Brahmaputra: north bank of the riverbank polygons, clipped to the world's x range
bank = []
for rid in (9616555, 9616556):
    rel = [e for e in rels if e['id'] == rid]
    if not rel: continue
    for m in rel[0]['members']:
        if m['type'] == 'way' and m['ref'] in ways:
            for p in coords(ways[m['ref']]):
                if XMIN - 400 < p[0] < XMAX + 400: bank.append(p)
# keep, per 20 m x-bucket, the northernmost point (smallest z) that lies south of the campus
buckets = {}
for x, z in bank:
    if z < 900 or z > 1500: continue
    b = int((x + 3000) // 20)
    if b not in buckets or z < buckets[b][1]: buckets[b] = [x, z]
W['riverbank'] = [buckets[k] for k in sorted(buckets)]

# named point features
for n in nodes.values():
    t = n.get('tags', {})
    name = t.get('name:en') or t.get('name')
    if not name: continue
    p = P(n)
    if not inside([p]): continue
    kind = t.get('amenity') or t.get('tourism') or t.get('leisure') or t.get('shop') or 'place'
    W['pois'].append({'n': name, 'k': kind, 'p': p})

W['origin'] = [LAT0, LON0, KX, KZ]
W['bounds'] = [XMIN, XMAX, ZMIN, ZMAX]
json.dump(W, open(OUT, 'w'), separators=(',', ':'))
print({k: len(v) for k, v in W.items() if isinstance(v, list)})
print('named buildings', sorted(b['n'] for b in W['buildings'] if b['n']))
print('water', [w['n'] for w in W['water']], 'campus', len(W.get('campus', [])), 'bank', W['riverbank'][:3], W['riverbank'][-3:])
