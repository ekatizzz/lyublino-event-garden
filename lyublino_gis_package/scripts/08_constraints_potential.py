#!/usr/bin/env python3
"""Step 8: preliminary GIS constraints/potential composite for Lyublino.
Uses existing processed layers + Step 7 integrated grid. Scores are transparent
proxies, not legal heritage constraints or field-verified suitability."""
from pathlib import Path
import json, warnings
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'output' / 'gis_step8_constraints_potential'
OUT.mkdir(parents=True, exist_ok=True)
PROC = ROOT / 'output' / 'processed_layers'
STEP7 = ROOT / 'output' / 'gis_step7_integrated'
GRID_FILE = STEP7 / 'potential_grid_ndvi_integrated.gpkg'


def read_first(paths, label, required=False):
    for p in paths:
        if p.exists():
            try:
                g = gpd.read_file(p)
                if not g.empty:
                    print(f'Loaded {label}: {p.name} ({len(g)} features)')
                    return g
            except Exception as e:
                print(f'Could not read {p.name}: {e}')
    if required: raise FileNotFoundError(f'Missing required {label}: ' + ', '.join(map(str, paths)))
    print(f'Optional layer not found: {label}')
    return None


def field_like(columns, keywords):
    for c in columns:
        low = c.lower()
        if any(k in low for k in keywords): return c
    return None


def to_metric(g):
    if g.crs is None: raise ValueError('Layer has no CRS')
    if g.crs.is_geographic: return g.to_crs('EPSG:32637')
    return g.to_crs('EPSG:32637')


def coverage(grid, layer, name):
    vals = np.zeros(len(grid), dtype=float)
    if layer is None or layer.empty: return vals
    l = to_metric(layer)
    # intersect only features near the study grid; overlay can be expensive but datasets are small
    try:
        inter = gpd.overlay(grid[['cell_id','geometry']], l[['geometry']], how='intersection')
        if not inter.empty:
            inter['_area'] = inter.geometry.area
            summed = inter.groupby('cell_id')['_area'].sum()
            vals = grid['cell_id'].map(summed).fillna(0).to_numpy(float)
    except Exception as e:
        warnings.warn(f'Coverage calculation failed for {name}: {e}')
    return np.clip(vals / grid.geometry.area.to_numpy(), 0, 1)


def distance_score(grid, layer, maxdist=100, invert=False):
    if layer is None or layer.empty: return np.full(len(grid), 0.5)
    l = to_metric(layer)
    try:
        geom = l.geometry.union_all()
        d = grid.geometry.centroid.distance(geom).to_numpy()
        score = np.clip(1 - d / maxdist, 0, 1)
        return 1-score if invert else score
    except Exception:
        return np.full(len(grid), 0.5)


def norm01(s):
    x = pd.to_numeric(s, errors='coerce').to_numpy(float)
    finite = np.isfinite(x)
    if not finite.any(): return np.zeros(len(x))
    lo, hi = np.nanpercentile(x[finite], [2, 98])
    if hi <= lo: return np.zeros(len(x))
    return np.clip((x-lo)/(hi-lo), 0, 1)

print('[1/7] Loading integrated 10m grid...')
grid = read_first([GRID_FILE], 'Step 7 grid', required=True)
grid = to_metric(grid)
if 'cell_id' not in grid.columns: grid['cell_id'] = np.arange(len(grid))
print(f'Grid: {len(grid)} cells; columns: {list(grid.columns)}')

print('[2/7] Loading supporting layers...')
buildings = read_first([PROC/'buildings_polygon.gpkg', PROC/'buildings_clipped_mixed.gpkg', ROOT/'output/working_layers/buildings.gpkg'], 'buildings')
water = read_first([PROC/'water_polygon.gpkg', PROC/'water_clipped_mixed.gpkg', ROOT/'output/working_layers/water.gpkg'], 'water')
veg = read_first([PROC/'vegetation_polygon.gpkg', PROC/'vegetation_clipped_mixed.gpkg', ROOT/'output/working_layers/green_vegetation.gpkg'], 'vegetation')
paths = read_first([PROC/'paths_line.gpkg', PROC/'paths_clipped_mixed.gpkg', ROOT/'output/working_layers/paths_roads.gpkg'], 'paths')

print('[3/7] Calculating per-cell coverage and proximity proxies...')
grid['building_pct'] = coverage(grid, buildings, 'buildings') * 100
grid['water_pct'] = coverage(grid, water, 'water')
grid['osm_vegetation_pct_proxy'] = coverage(grid, veg, 'vegetation')
grid['path_access_score'] = distance_score(grid, paths, maxdist=100)
ndvi_col = field_like(grid.columns, ['ndvi_mean','mean_ndvi','ndvi'])
if ndvi_col:
    grid['ndvi_value'] = pd.to_numeric(grid[ndvi_col], errors='coerce')
    grid['ndvi_norm'] = norm01(grid['ndvi_value'])
    print('NDVI source field:', ndvi_col)
else:
    grid['ndvi_value'] = np.nan
    grid['ndvi_norm'] = 0.5
    warnings.warn('No NDVI field found in integrated grid; composite will use neutral NDVI factor.')

# Exclusion/proxy flags: buildings/water surface are not candidate event cells.
grid['hard_exclusion_proxy'] = (grid['building_pct'] >= 20) | (grid['water_pct'] >= 0.5)
# Transparent weighted scores (0-100). High NDVI favors conservation, lower NDVI favors event
# only as a screening proxy; path proximity is accessibility proxy. Water adjacency is not measured here.
grid['event_score'] = (0.40*(1-grid['ndvi_norm']) + 0.30*(1-grid['osm_vegetation_pct_proxy']) + 0.20*grid['path_access_score'] + 0.10*(1-grid['building_pct']/100))*100
grid['quiet_score'] = (0.40*grid['ndvi_norm'] + 0.25*grid['osm_vegetation_pct_proxy'] + 0.20*(1-grid['path_access_score']) + 0.15*(1-grid['building_pct']/100))*100
grid['conservation_score'] = (0.55*grid['ndvi_norm'] + 0.35*grid['osm_vegetation_pct_proxy'] + 0.10*(1-grid['building_pct']/100))*100
for c in ['event_score','quiet_score','conservation_score']:
    grid[c] = grid[c].clip(0,100)
# apply transparent screening exclusion to event candidates only; not a legal/design ban
grid['event_score_screened'] = grid['event_score'].where(~grid['hard_exclusion_proxy'], 0)

print('[4/7] Assigning preliminary classes...')
def classify(s):
    return pd.cut(s, bins=[-0.01,35,60,100.01], labels=['Low','Medium','High']).astype(str)
grid['event_class'] = classify(grid['event_score_screened'])
grid['quiet_class'] = classify(grid['quiet_score'])
grid['conservation_class'] = classify(grid['conservation_score'])

print('[5/7] Exporting GeoPackage, CSV, summary...')
gpkg = OUT/'constraints_potential_step8.gpkg'
if gpkg.exists(): gpkg.unlink()
grid.to_file(gpkg, layer='constraints_potential', driver='GPKG')
table = grid.drop(columns='geometry').copy()
table.to_csv(OUT/'constraints_potential_step8.csv', index=False)
summary = {
 'study_area_m2': float(grid.geometry.area.sum()),
 'cells': int(len(grid)),
 'ndvi_field': ndvi_col,
 'mean_ndvi': float(grid['ndvi_value'].mean()) if grid['ndvi_value'].notna().any() else None,
 'mean_building_pct': float(grid['building_pct'].mean()),
 'mean_osm_vegetation_coverage_proxy': float(grid['osm_vegetation_pct_proxy'].mean()),
 'event_class_counts': grid['event_class'].value_counts().to_dict(),
 'quiet_class_counts': grid['quiet_class'].value_counts().to_dict(),
 'conservation_class_counts': grid['conservation_class'].value_counts().to_dict(),
 'screened_event_cells': int(grid['hard_exclusion_proxy'].sum()),
 'method_note': 'Weighted screening scores are exploratory proxies, not validated suitability. OSM vegetation may be incomplete/overlapping; NDVI is a mixed-pixel spectral index; heritage restrictions and field inspection are not included.'
}
(OUT/'step8_summary.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding='utf-8')

print('[6/7] Creating thematic maps...')
plots = [
 ('event_score_screened','Preliminary event potential (screened proxy)','event_potential_step8.png'),
 ('quiet_score','Quiet recreation potential (proxy)','quiet_potential_step8.png'),
 ('conservation_score','Landscape conservation priority proxy','conservation_priority_step8.png'),
 ('ndvi_value','NDVI integrated grid','ndvi_step8.png'),
 ('building_pct','Building coverage per cell (%)','building_coverage_step8.png')]
for field,title,filename in plots:
    if field not in grid: continue
    fig,ax=plt.subplots(figsize=(9,8))
    grid.plot(column=field, ax=ax, cmap='viridis', legend=True, linewidth=0, missing_kwds={'color':'lightgrey','label':'No data'})
    ax.set_title(title, fontsize=12); ax.set_axis_off(); fig.tight_layout()
    fig.savefig(OUT/filename, dpi=220, bbox_inches='tight'); plt.close(fig)
print('[7/7] COMPLETE')
print('Output folder:', OUT)
print('Files: constraints_potential_step8.gpkg, constraints_potential_step8.csv, step8_summary.json, thematic PNG maps')
