#!/usr/bin/env python3
"""Step 6: real Sentinel-2 NDVI for the accepted provisional Lyublino study boundary.
Outputs raster NDVI (10 m), NDVI grid stats and map. Boundary is NOT official heritage boundary.
"""
from pathlib import Path
import sys, warnings
warnings.filterwarnings('ignore')

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'output' / 'gis_step6_ndvi'
OUT.mkdir(parents=True, exist_ok=True)

try:
    import geopandas as gpd
    import numpy as np
    import rasterio
    from rasterio.mask import mask
    from rasterio.warp import reproject, Resampling
    from rasterio.features import geometry_mask, rasterize
    from rasterio.transform import from_origin
    import matplotlib.pyplot as plt
    from pystac_client import Client
    import planetary_computer
except ImportError as e:
    print('Missing dependencies. In activated venv run:')
    print('pip install geopandas rasterio numpy matplotlib pystac-client planetary-computer shapely')
    raise

# Locate existing provisional boundary
candidates = [ROOT/'output'/'working_layers'/'provisional_boundary.gpkg', ROOT/'output'/'working_layers'/'boundary_provisional_32637.gpkg']
boundary_path = next((p for p in candidates if p.exists()), None)
if boundary_path is None:
    print('Cannot find provisional boundary gpkg in output/working_layers. Files present:')
    for p in (ROOT/'output'/'working_layers').glob('*'): print(' -', p.name)
    sys.exit(2)

boundary = gpd.read_file(boundary_path)
if boundary.empty: raise RuntimeError('Boundary layer is empty')
if boundary.crs is None: raise RuntimeError('Boundary has no CRS')
# Target projection from accepted GIS workflow
TARGET_CRS = 'EPSG:32637'
boundary = boundary.to_crs(TARGET_CRS)
geom = boundary.geometry.union_all()
area_ha = geom.area/10000
print(f'Boundary: {geom.area:,.0f} m² ({area_ha:.2f} ha), CRS {TARGET_CRS}')
# STAC search bbox in lon/lat
b4326 = boundary.to_crs('EPSG:4326')
minx,miny,maxx,maxy = b4326.total_bounds
client = Client.open('https://planetarycomputer.microsoft.com/api/stac/v1')
# Favor a recent growing-season image with low cloud cover; extend search if no scene found.
ranges = [('2026-05-01/2026-09-30', 15), ('2025-05-01/2025-09-30', 20), ('2024-05-01/2024-09-30', 20)]
items=[]
for date_range, cloudmax in ranges:
    print(f'Searching Sentinel-2 L2A: {date_range}, cloud <= {cloudmax}%')
    search = client.search(collections=['sentinel-2-l2a'], bbox=[minx,miny,maxx,maxy], datetime=date_range, query={'eo:cloud_cover': {'lt': cloudmax}})
    found=list(search.items())
    if found:
        items=found; print(f'Found {len(items)} scenes'); break
if not items: raise RuntimeError('No Sentinel-2 scenes found in searched growing seasons. Check network or rerun later.')
# choose scene with least cloud cover
items.sort(key=lambda i: i.properties.get('eo:cloud_cover',100))
item=planetary_computer.sign(items[0])
print('Selected scene:', item.id, 'cloud:', item.properties.get('eo:cloud_cover'))
for key in ['B04','B08','SCL']:
    if key not in item.assets: raise RuntimeError(f'Missing Sentinel asset {key} in selected item')

# create 10m target grid for exact study boundary
tx,ty=10,10
minx2,miny2,maxx2,maxy2=geom.bounds
width=int(np.ceil((maxx2-minx2)/tx)); height=int(np.ceil((maxy2-miny2)/ty))
transform=from_origin(minx2,maxy2,tx,ty)
inside=geometry_mask([geom.__geo_interface__], out_shape=(height,width), transform=transform, invert=True)

# Reproject each asset to target grid. Rasterio reads remote COGs via signed HTTPS URLs.
def read_asset(asset_key, categorical=False):
    href=item.assets[asset_key].href
    with rasterio.open(href) as src:
        arr=np.zeros((height,width), dtype=np.float32)
        reproject(source=rasterio.band(src,1), destination=arr, src_transform=src.transform, src_crs=src.crs,
                 dst_transform=transform, dst_crs=TARGET_CRS,
                 resampling=Resampling.nearest if categorical else Resampling.bilinear)
    return arr
print('Downloading/reprojecting B04 red, B08 NIR and SCL cloud mask...')
red=read_asset('B04')
nir=read_asset('B08')
scl=read_asset('SCL', True)
# Sentinel-2 Scene Classification Layer cloud/shadow/snow/no-data classes excluded
bad=np.isin(scl, [0,1,3,8,9,10,11])
valid=inside & (~bad) & (red>0) & (nir>0)
ndvi=np.full((height,width), np.nan, dtype=np.float32)
pden=nir+red
valid &= pden>0
ndvi[valid]=(nir[valid]-red[valid])/pden[valid]
# Clip and write georeferenced GeoTIFF
ndvi_path=OUT/'ndvi_sentinel2_10m.tif'
profile={'driver':'GTiff','height':height,'width':width,'count':1,'dtype':'float32','crs':TARGET_CRS,'transform':transform,'nodata':-9999,'compress':'deflate'}
with rasterio.open(ndvi_path,'w',**profile) as dst:
    dst.write(np.where(np.isfinite(ndvi),ndvi,-9999).astype('float32'),1)

# Statistics
vals=ndvi[np.isfinite(ndvi)]
if vals.size==0: raise RuntimeError('All NDVI cells masked. Try another scene or date.')
summary={'boundary_area_m2':float(geom.area),'boundary_area_ha':float(area_ha),'source':'Sentinel-2 L2A / Microsoft Planetary Computer STAC','scene_id':item.id,'scene_date':item.properties.get('datetime'),'cloud_cover_percent':item.properties.get('eo:cloud_cover'),'pixel_size_m':10,'valid_pixel_count':int(vals.size),'ndvi_mean':float(np.mean(vals)),'ndvi_median':float(np.median(vals)),'ndvi_min':float(np.min(vals)),'ndvi_max':float(np.max(vals)),'percentiles':{'p10':float(np.percentile(vals,10)),'p25':float(np.percentile(vals,25)),'p75':float(np.percentile(vals,75)),'p90':float(np.percentile(vals,90))},'class_percent_valid':{'non_vegetated_or_water_approx':float(np.mean(vals<0.20)*100),'sparse_or_mixed_vegetation':float(np.mean((vals>=0.20)&(vals<0.40))*100),'moderate_vegetation':float(np.mean((vals>=0.40)&(vals<0.60))*100),'dense_vegetation':float(np.mean(vals>=0.60)*100)},'caution':'NDVI is a spectral indicator, not tree health diagnosis. Classes are indicative and affected by season, shadows and mixed pixels.'}
import json
(OUT/'ndvi_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')

# grid NDVI mean using existing grid, if available
grid_candidates=[ROOT/'output'/'gis_step5'/'potential_grid_10m.gpkg']
grid_path=next((p for p in grid_candidates if p.exists()),None)
if grid_path:
    grid=gpd.read_file(grid_path).to_crs(TARGET_CRS)
    # Efficient cell aggregation: rasterize cell IDs once, then aggregate with bincount.
    shapes=((g.__geo_interface__, idx+1) for idx,g in enumerate(grid.geometry))
    cell_ids=rasterize(shapes,out_shape=(height,width),transform=transform,fill=0,dtype='int32')
    ok=np.isfinite(ndvi) & (cell_ids>0)
    ids=cell_ids[ok]
    vv=ndvi[ok]
    n=len(grid)
    counts=np.bincount(ids,minlength=n+1)[1:]
    sums=np.bincount(ids,weights=vv,minlength=n+1)[1:]
    dense=np.bincount(ids,weights=(vv>=0.6).astype(float),minlength=n+1)[1:]
    means=np.divide(sums,counts,out=np.full(n,np.nan),where=counts>0)
    pcts=np.divide(dense,counts,out=np.full(n,np.nan),where=counts>0)*100
    grid['ndvi_mean']=means; grid['ndvi_dense_pct']=pcts; grid['ndvi_valid_pixels']=counts
    grid.to_file(OUT/'ndvi_grid_10m.gpkg',driver='GPKG')
    grid.drop(columns='geometry').to_csv(OUT/'ndvi_grid_10m.csv',index=False)

# Map export
fig,ax=plt.subplots(figsize=(9,9))
masked=np.ma.masked_invalid(ndvi)
im=ax.imshow(masked,extent=(minx2,maxx2,miny2,maxy2),origin='upper',vmin=-0.2,vmax=0.9,cmap='RdYlGn')
boundary.boundary.plot(ax=ax,color='black',linewidth=1)
ax.set_title('NDVI — Sentinel-2 | 10 m | exploratory analysis',fontsize=13)
ax.set_axis_off(); fig.colorbar(im,ax=ax,label='NDVI',shrink=.8); fig.tight_layout()
fig.savefig(OUT/'ndvi_map.png',dpi=220,bbox_inches='tight'); plt.close(fig)
print('\nNDVI COMPLETE')
print('Outputs:', OUT)
print(' - ndvi_sentinel2_10m.tif')
print(' - ndvi_map.png')
print(' - ndvi_summary.json')
if grid_path: print(' - ndvi_grid_10m.gpkg / ndvi_grid_10m.csv')
print('Scene date:',summary['scene_date'],'mean NDVI:',round(summary['ndvi_mean'],3))
