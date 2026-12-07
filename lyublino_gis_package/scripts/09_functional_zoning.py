#!/usr/bin/env python3
"""Step 9: preliminary functional zoning from Step 8 GIS outputs."""
from pathlib import Path
import json, warnings
import geopandas as gpd
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
# Allow running from package root or from output folders.
if (ROOT / 'output' / 'gis_step8_constraints_potential').exists():
    OUT8 = ROOT / 'output' / 'gis_step8_constraints_potential'
    OUT7 = ROOT / 'output' / 'gis_step7_integrated'
else:
    OUT8 = ROOT.parent / 'output' / 'gis_step8_constraints_potential'
    OUT7 = ROOT.parent / 'output' / 'gis_step7_integrated'
OUT = ROOT / 'output' / 'gis_step9_functional_zoning'
OUT.mkdir(parents=True, exist_ok=True)

candidates = [OUT8/'constraints_potential_step8.gpkg', OUT7/'potential_grid_ndvi_integrated.gpkg']
source = next((p for p in candidates if p.exists()), None)
if source is None:
    raise FileNotFoundError('Step 8 GeoPackage not found. Expected output/gis_step8_constraints_potential/constraints_potential_step8.gpkg')
gdf = gpd.read_file(source)
if gdf.empty: raise ValueError('Input grid is empty')

# Normalize field names and read numeric indicators.
def numeric(name, default=0):
    return pd.to_numeric(gdf[name], errors='coerce').fillna(default) if name in gdf.columns else pd.Series(default, index=gdf.index, dtype=float)
ndvi = numeric('ndvi_cell_mean', np.nan)
event = numeric('event_candidate_score', np.nan)
quiet = numeric('quiet_nature_score', np.nan)
build_pct = numeric('buildings_pct')
green_pct = numeric('green_pct')
water_pct = numeric('water_pct')
dpath = numeric('dist_paths_m', np.nan)

# Use score fields if present; otherwise derive conservative proxies from available attributes.
if event.isna().all():
    event = (1 - build_pct.clip(0,100)/100) * (1-water_pct.clip(0,100)/100)
    if dpath.notna().any(): event *= (1/(1+dpath.clip(lower=0)/30))
if quiet.isna().all():
    quiet = green_pct.clip(0,100)/100
    if ndvi.notna().any(): quiet = quiet * ndvi.clip(0,1)

# Convert score scale to percentile ranks, resilient to scores on 0-1 or 0-100 scales.
event_r = event.rank(pct=True, na_option='bottom')
quiet_r = quiet.rank(pct=True, na_option='bottom')
ndvi_r = ndvi.rank(pct=True, na_option='bottom')

zone = np.full(len(gdf), 'General park landscape', dtype=object)
# Priority order prevents overlapping conditions from creating ambiguous classes.
zone[build_pct >= 70] = 'Built / hard constraint'
zone[water_pct >= 50] = 'Water surface / water constraint'
zone[(zone == 'General park landscape') & (quiet_r >= .80) & (ndvi_r >= .65)] = 'Landscape conservation priority'
zone[(zone == 'General park landscape') & (quiet_r >= .65)] = 'Quiet recreation'
zone[(zone == 'General park landscape') & (event_r >= .80) & (build_pct < 20) & (water_pct < 20)] = 'Potential event space (verify on site)'
zone[(zone == 'General park landscape') & (dpath.notna()) & (dpath <= 15)] = 'Path / circulation influence'
# Avoid labeling as event if score/class is unavailable or the cell has invalid NDVI coverage only; event score remains proxy.
gdf['functional_zone'] = zone
gdf['event_score_rank_pct'] = event_r
gdf['quiet_score_rank_pct'] = quiet_r
gdf['zoning_basis'] = 'Automated preliminary classification from Step 8 indicators; verify heritage, site conditions and event capacity.'

# Export grid and dissolved zones.
gpkg = OUT/'functional_zoning_step9.gpkg'
if gpkg.exists(): gpkg.unlink()
gdf.to_file(gpkg, layer='zoning_grid', driver='GPKG')
# Dissolve neighboring cells by class to produce zone polygons; retain area stats.
diss = gdf.dissolve(by='functional_zone', as_index=False)
diss['area_m2'] = diss.geometry.area
diss['area_ha'] = diss['area_m2']/10000
diss['area_pct'] = diss['area_m2']/diss['area_m2'].sum()*100
diss.to_file(gpkg, layer='functional_zones', driver='GPKG')

# CSV table with area-by-zone.
area = gdf.geometry.area
stats = gdf.assign(functional_zone=zone, area_m2=area).groupby('functional_zone', dropna=False).agg(cells=('functional_zone','size'), area_m2=('area_m2','sum')).reset_index()
stats['area_ha'] = stats.area_m2/10000
stats['area_pct'] = stats.area_m2/stats.area_m2.sum()*100
stats.sort_values('area_m2', ascending=False).to_csv(OUT/'zoning_area_summary.csv', index=False)
gdf.drop(columns='geometry').to_csv(OUT/'zoning_cell_attributes.csv', index=False)
summary = {'input':str(source), 'grid_cells':int(len(gdf)), 'total_area_m2':float(area.sum()), 'total_area_ha':float(area.sum()/10000), 'zones':stats.sort_values('area_m2',ascending=False).to_dict(orient='records'), 'notes':['Preliminary automated zoning, not a heritage-approved plan.', 'Railway buffer is not calculated in this step because a verified rail geometry is not included in Step 8 inputs.', 'Event-space candidates require on-site checks for heritage restrictions, tree canopy, accessibility, surfaces, noise and emergency access.']}
(OUT/'step9_summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')

# Thematic map, readable categorical colors chosen by matplotlib defaults.
fig, ax = plt.subplots(figsize=(10,10))
gdf.plot(column='functional_zone', categorical=True, legend=True, ax=ax, linewidth=0, legend_kwds={'loc':'upper left','bbox_to_anchor':(1.02,1)})
ax.set_title('Lyublino — Preliminary Functional Zoning (Step 9)')
ax.set_axis_off(); fig.tight_layout()
fig.savefig(OUT/'functional_zoning_step9.png', dpi=220, bbox_inches='tight'); plt.close(fig)
print('STEP 9 COMPLETE')
print('Input:', source)
print('Grid cells:', len(gdf))
print('Outputs:', OUT)
print('- functional_zoning_step9.gpkg (layers: zoning_grid, functional_zones)')
print('- zoning_area_summary.csv')
print('- zoning_cell_attributes.csv')
print('- step9_summary.json')
print('- functional_zoning_step9.png')
