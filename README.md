# IIT Guwahati Simulator

A walkable 3D model of the IIT Guwahati campus in the browser (three.js). You can walk, cycle and fly around the campus. It has real terrain, aerial-photo ground, OpenStreetMap roads, Overture building footprints, about 54,000 trees placed from the aerial photo, a day/night cycle that follows the real sun over Guwahati, and monsoon rain. The Central Library has walkable interiors, and Cafe Coffee Day is inside it.

## Run it

```bash
cd web
python3 -m http.server 8000
# open http://localhost:8000
```

`web/` is a static site. The page loads three.js r160 from jsDelivr. Everything else is local.

Controls: WASD to walk, Shift to run, Space to jump, B to cycle, F to fly, M for the map, / to search, T for time of day, R for rain, G for graphics quality, H for help.

## Layout

```
web/
  index.html        the whole game (HTML + CSS + one JS module)
  world.json        roads, buildings, water, areas, POIs, riverbank, land cover, corridors
  dem.json          10 m height grid (Copernicus GLO-30)
  sat.json          tree crowns detected from the aerial photo
  ground.jpg        aerial photo of the whole area (~0.66 m/px)
  ground_hi.jpg     sharper photo of the central campus (~0.32 m/px)
  lawn.png          lawn / canopy density from the photo
  mat.png           ground materials per metre (lawn, paving, forest floor)
  tex/              CC0 scanned textures (albedo + normal)
  models/           CC0 glTF models (bench, bin, outdoor table set, planter), embedded as .json
scripts/            Python pipeline that produced web/ data
```

## Rebuilding the data

The raw downloads are not committed (`osm/`, `sat/`, `sat19/`, `dem/`, `ovt/`). The scripts expect to run from a working folder containing them:

1. `build_world.py osm web/world.json`: OpenStreetMap extract (`api.openstreetmap.org/api/0.6/map.json`, two bboxes around 26.18–26.20 N, 91.68–91.71 E) to world.json.
2. `build_world2.py web`: adds Overture building footprints (`ovt/buildings.parquet`, release 2026-11-18), ESA WorldCover land cover, roof colours and courtyards from the photo.
3. `build_sat.py`: Esri World Imagery z18 mosaic to ground.jpg, sat.json, lawn.png and mat.png.
4. `seg_ac.py`: splits the Academic Complex into separate blocks by segmenting roofs in the photo.
5. `z19.py`: downloads z19 tiles for the central campus (ground_hi.jpg is built from them).
6. `pack_glb.py`: packs Poly Haven glTF models.

Projection: local metres, origin 26.1910 N, 91.6945 E, x east, z south.

## Data sources and licences

- **OpenStreetMap**: © OpenStreetMap contributors, ODbL.
- **Overture Maps buildings** (Google Open Buildings, Microsoft ML Buildings, OSM): ODbL / CDLA. See Overture's attribution.
- **ESA WorldCover 2021**: CC BY 4.0.
- **Copernicus DEM GLO-30**: © DLR/Airbus, free under the Copernicus licence.
- **Esri World Imagery** (ground.jpg, ground_hi.jpg, mat.png, lawn.png, sat.json): © Esri, Maxar, Earthstar Geographics. Subject to Esri's terms. **Keep this repo private, or replace the imagery, before publishing it or using it commercially.**
- **Poly Haven textures and models**: CC0.
- **Library and gate photos** used as modelling references come from iitg.ac.in and Collegedunia. They are not redistributed here.

## Known gaps and next steps

- The main gate model is built but switched off (`GATE_AT = null` in index.html) until its real location is confirmed.
- Building heights are estimates. Google Open Buildings 2.5D (free) would give real heights.
- Buildings are extruded footprints with a window atlas. Windows are not recessed.
- Move to a bundler (Vite) and serve `.glb` / KTX2 assets directly. The single-file layout was a constraint of the original hosting.
