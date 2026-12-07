#!/usr/bin/env python3
"""Step 7: integrate Sentinel-2 NDVI cells with the Step 5 potential grid.
No design suitability score is invented: this produces joined indicators for interpretation.
Run from the lyublino_gis_package project directory.
"""
from pathlib import Path
import json, warnings
import geopandas as gpd
import pandas as pd
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
S5 = ROOT / 'output' / 'gis_step5'
S6 = ROOT / 'output' / 'gis_step6_ndvi'
OUT = ROOT / 'output' / 'gis_step7_integrated'
OUT.mkdir(parents=True, exist_ok=True)
POTENTIAL = S5 / 'potential_grid_10m.gpkg'
NDVI = S6 / 'ndvi_grid_10m.gpkg'

if not POTENTIAL.exists() or not NDVI.exists():
    raise FileNotFoundError(f'Missing input(s):\n{POTENTIAL}\n{NDVI}')


def load_polygon_layer(path):
    layers = gpd.list_layers(path)
    # Choose the polygon layer with most features; avoid non-polygon helper layers.
    candidates = []
    for name in layers.name.tolist():
        gdf = gpd.read_file(path, layer=name)
        if not gdf.empty and gdf.geometry.notna().any():
            poly = gdf[gdf.geometry.geom_type.isin(['Polygon','MultiPolygon'])].copy()
            if not poly.empty:
                candidates.append((len(poly), name, poly))
    if not candidates:
        raise ValueError(f'No polygon layer found in {path}')
    candidates.sort(key=lambda x: x[0], reverse=True)
    return candidates[0][2], candidates[0][1]

print('[1/6] Reading grids...')
pot, pot_layer = load_polygon_layer(POTENTIAL)
nd, nd_layer = load_polygon_layer(NDVI)
print(f'Potential layer: {pot_layer} ({len(pot)} polygons)')
print(f'NDVI layer: {nd_layer} ({len(nd)} polygons)')
if pot.crs is None or nd.crs is None:
    raise ValueError('One input layer has no CRS defined; assign CRS before proceeding.')
nd = nd.to_crs(pot.crs)

# Identify NDVI field based on common names, else numeric field with best plausible range.
ndvi_candidates = [c for c in nd.columns if c.lower() in {'ndvi','mean_ndvi','ndvi_mean','mean','avg_ndvi','value'}]
if not ndvi_candidates:
    numeric = [c for c in nd.columns if pd.api.types.is_numeric_dtype(nd[c])]
    plausible = []
    for c in numeric:
        vals = nd[c].dropna()
        if len(vals) and vals.min() >= -1.05 and vals.max() <= 1.05:
            plausible.append(c)
    if not plausible:
        raise ValueError('Could not identify NDVI column. Numeric columns: ' + ', '.join(numeric))
    ndvi_field = plausible[0]
else:
    ndvi_field = ndvi_candidates[0]
print('NDVI field:', ndvi_field)

print('[2/6] Spatially intersecting grids and area-weighting NDVI...')
# Preserve potential grid row identity and all existing metrics.
pot = pot.reset_index(drop=True)
pot['cell_id_step7'] = range(1, len(pot)+1)
nd = nd[['geometry', ndvi_field]].copy().rename(columns={ndvi_field:'ndvi_value'})
nd['ndvi_value'] = pd.to_numeric(nd['ndvi_value'], errors='coerce')
nd = nd[nd['ndvi_value'].between(-1,1)]
# overlay intersection supports non-identical grids; compute weighted mean by intersected area.
inter = gpd.overlay(pot[['cell_id_step7','geometry']], nd, how='intersection', keep_geom_type=False)
inter = inter[inter.geometry.notna() & ~inter.geometry.is_empty]
inter['inter_area_m2'] = inter.geometry.area
valid = inter[inter['inter_area_m2'] > 0].copy()
weighted = valid.groupby('cell_id_step7').apply(
    lambda x: (x['ndvi_value'] * x['inter_area_m2']).sum() / x['inter_area_m2'].sum(),
    include_groups=False
).rename('ndvi_cell_mean').reset_index()
coverage = valid.groupby('cell_id_step7')['inter_area_m2'].sum().rename('ndvi_valid_area_m2').reset_index()
joined = pot.merge(weighted, on='cell_id_step7', how='left').merge(coverage, on='cell_id_step7', how='left')
joined['ndvi_valid_area_m2'] = joined['ndvi_valid_area_m2'].fillna(0)
joined['ndvi_valid_fraction'] = (joined['ndvi_valid_area_m2'] / joined.geometry.area).clip(0,1)

# Exploratory classes (explicitly indicative, not a vegetation-health diagnosis).
joined['ndvi_class'] = pd.cut(joined['ndvi_cell_mean'],
    bins=[-1, 0.15, 0.30, 0.50, 1.0],
    labels=['low / non-vegetated mixed','sparse vegetation','moderate vegetation','higher vegetation'],
    include_lowest=True)

print('[3/6] Exporting integrated layer and table...')
gpkg = OUT / 'potential_grid_ndvi_integrated.gpkg'
if gpkg.exists(): gpkg.unlink()
joined.to_file(gpkg, layer='grid_ndvi_integrated', driver='GPKG')
joined.drop(columns='geometry').to_csv(OUT/'potential_grid_ndvi_integrated.csv', index=False)

print('[4/6] Summary...')
summary = {
  'potential_grid_layer': pot_layer,
  'ndvi_grid_layer': nd_layer,
  'ndvi_field_used': ndvi_field,
  'grid_cells': int(len(joined)),
  'cells_with_ndvi': int(joined['ndvi_cell_mean'].notna().sum()),
  'mean_ndvi_grid': float(joined['ndvi_cell_mean'].mean()),
  'median_ndvi_grid': float(joined['ndvi_cell_mean'].median()),
  'class_percent_cells': joined['ndvi_class'].value_counts(normalize=True, dropna=True).mul(100).round(2).to_dict(),
  'caution': 'Indicative NDVI classes only. No final suitability score or zone recommendation is generated.'
}
(OUT/'step7_summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')

print('[5/6] Map exports...')
for field, title, fname, cmap in [
    ('ndvi_cell_mean','NDVI mean per 10 m cell','ndvi_by_grid.png','RdYlGn'),
    ('ndvi_valid_fraction','Valid NDVI coverage per cell','ndvi_valid_coverage.png','viridis')]:
    fig, ax = plt.subplots(figsize=(9,9))
    joined.plot(column=field, ax=ax, cmap=cmap, legend=True, missing_kwds={'color':'lightgrey','label':'No NDVI'},
               linewidth=0, vmin=(-1 if field=='ndvi_cell_mean' else 0), vmax=(1 if field=='ndvi_cell_mean' else 1))
    ax.set_title(title+' | exploratory analysis', fontsize=13)
    ax.set_axis_off()
    fig.tight_layout()
    fig.savefig(OUT/fname, dpi=220, bbox_inches='tight')
    plt.close(fig)
print('[6/6] COMPLETE')
print('Outputs:', OUT)
for f in ['potential_grid_ndvi_integrated.gpkg','potential_grid_ndvi_integrated.csv','step7_summary.json','ndvi_by_grid.png','ndvi_valid_coverage.png']:
    print('-', f)
