# LYUBLINO GIS starter (41 ha)

This package prepares an initial GIS workspace and downloads selected OpenStreetMap features.

## Important boundary note
The 41 ha study boundary in this starter is a **provisional square** centered on a geocoded Lyublino estate location. It is not an official boundary. Replace it with a verified estate polygon before relying on area, buffers, suitability, or planning conclusions.

## Setup (macOS)
1. Install Python 3.11+.
2. In Terminal, navigate into this folder.
3. Create and activate a virtual environment:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```
4. Install dependencies:
   ```bash
   python -m pip install -r requirements.txt
   ```
5. Run:
   ```bash
   python 01_prepare_lyublino.py
   ```
## Outputs
- `output/working_layers/provisional_boundary.gpkg`
- `output/working_layers/*.gpkg` (individual OSM layers, if retrieval succeeds)
- `output/lyublino_osm_layers.gpkg` (combined GeoPackage layers)
- `output/layer_summary.csv`
- `output/project_metadata.json`
- `output/maps/01_base_map_provisional.png`
- raw OSM JSON in `output/source_data/`

## Caveats
- OSM tags and completeness vary. Missing features do not mean absent on site.
- Network access is required.
- Nominatim and Overpass have rate limits; do not run repeatedly in short intervals.
- The script does not download DEM yet. Terrain analysis will be added in a separate module after boundary and data source validation.
