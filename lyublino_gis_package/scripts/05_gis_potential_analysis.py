#!/usrusr/bin/env python3
# Step 5: GIS potential analysis for Lyublino project area (10 m grid)
# Uses existing processed GeoPackage layers and provisional accepted study boundary.
# Results are analytical hypotheses, NOT legal heritage buffers or final design decisions.

from pathlib import Path
import sys, json, math
import geopandas as gpd
import pandas as pd
import matplotlib.pyplot as plt
from shapely.geometry import box


ROOT = Path(__file__).resolve().parent
# If copied into the existing package folder, ROOT is that folder.
OUT = ROOT / "output" / "gis_step5"
PROCESSED = ROOT / "output" / "processed_layers"
BOUNDARY_CANDIDATES = [ROOT / "output" / "working_layers" / "provisional_boundary.gpkg"]
GRID_SIZE = 10
CRS_METRIC = "EPSG:32637"


def load_boundary():
    for p in BOUNDARY_CANDIDATES:
        if p.exists():
            g = gpd.read_file(p)
            if g.empty: continue
            if g.crs is None: raise ValueError(f"Boundary CRS missing: {p}")
            g = g.to_crs(CRS_METRIC)
            g = g[g.geometry.notna() & ~g.geometry.is_empty]
            return gpd.GeoDataFrame(geometry=[g.geometry.union_all()], crs=CRS_METRIC)
    raise FileNotFoundError("Provisional boundary not found: output/working_layers/provisional_boundary.gpkg")



def read_all_layers():
    layers = {}
    if not PROCESSED.exists():
        raise FileNotFoundError(f"Processed layers directory missing: {PROCESSED}")
    for f in PROCESSED.glob("*.gpkg"):
        try:
            g = gpd.read_file(f)
            if g.empty or g.crs is None: continue
            g = g.to_crs(CRS_METRIC)
            g = g[g.geometry.notna() & ~g.geometry.is_empty]
            layers[f.stem.lower()] = g
        except Exception as e:
            print(f"[SKIP] {f.name}: {e}")
    if not layers: raise RuntimeError("No valid processed GeoPackage layers found")
    return layers



def find_layer(layers, keys, geom_types=None):
    for name, g in layers.items():
        if any(k in name for k in keys):
            if geom_types is None or any(t in set(g.geom_type) for t in geom_types):
                return g
    return None



def union_geoms(g):
    if g is None or g.empty: return None
    try: return g.geometry.union_all()
    except Exception: return g.unary_union



def create_grid(boundary):
    geom = boundary.geometry.iloc[0]
    minx, miny, maxx, maxy = geom.bounds
    cells=[]; ids=[]
    y=miny; idx=0
    while y < maxy:
        x=minx
        while x < maxx:
            cell=box(x,y,x+GRID_SIZE,y+GRID_SIZE)
            if cell.intersects(geom):
                clipped=cell.intersection(geom)
                if not clipped.is_empty and clipped.area > 0:
                    cells.append(clipped); ids.append(idx); idx+=1
            x += GRID_SIZE
        y += GRID_SIZE
    return gpd.GeoDataFrame({"cell_id":ids},geometry=cells,crs=CRS_METRIC)



def intersection_area(cell, union):
    if union is None or union.is_empty: return 0.0
    try: return cell.intersection(union).area
    except Exception: return 0.0



def distance_to(cell, geom):
    if geom is None or geom.is_empty: return float("nan")
    return cell.centroid.distance(geom)



def main():
    OUT.mkdir(parents=True,exist_ok=True)
    print("[1/6] Load accepted study boundary...")
    boundary=load_boundary()
    study_geom=boundary.geometry.iloc[0]
    print(f"Boundary area: {study_geom.area:,.0f} m² ({study_geom.area/10000:.2f} ha)")
    print("[2/6] Load existing processed layers...")
    layers=read_all_layers()
    print("Layers:",", ".join(layers.keys()))
    buildings=find_layer(layers,["building"])
    green=find_layer(layers,["green","vegetation"] , ["Polygon","MultiPolygon"])
    paths=find_layer(layers,["path","road","street"] , ["LineString","MultiLineString"])
    water=find_layer(layers,["water"] , ["Polygon","MultiPolygon"])
    poi=find_layer(layers,["poi","point_of_interest"])
    rail=find_layer(layers,["rail","train"])
    unions={"buildings":union_geoms(buildings),"green":union_geoms(green),"paths":union_geoms(paths),"water":union_geoms(water),"poi":union_geoms(poi),"rail":union_geoms(rail)}
    print("[3/6] Build clipped 10 m grid...")
    grid=create_grid(boundary)
    cell_area=grid.geometry.area
    grid["cell_area_m2"]=cell_area
    print(f"Cells: {len(grid)}")
    print("[4/6] Calculate cell indicators...")
    for key in ["buildings","green","water"]:
        geom=unions[key]
        grid[f"{key}_area_m2"]=[intersection_area(c,geom) for c in grid.geometry]
        grid[f"{key}_pct"]=(grid[f"{key}_area_m2"]/grid["cell_area_m2"]*100).clip(0,100)
    for key in ["paths","poi","rail"]:
        geom=unions[key]
        grid[f"dist_{key}_m"]=[distance_to(c,geom) for c in grid.geometry]
    # Transparent, explicitly heuristic scores. Open space is inferred only by absence of mapped coverage.
    green_pct=grid["green_pct"]
    building_pct=grid["buildings_pct"]
    water_pct=grid["water_pct"]
    pathdist=grid["dist_paths_m"].fillna(9999)
    # High score means candidate for temporary, low-impact activity, not permission to build/use.
    grid["event_candidate_score"]=(100 - green_pct*0.55 - building_pct*1.1 - water_pct*1.3 - (pathdist.clip(0,100)/100*25)).clip(0,100)
    grid["quiet_nature_score"]=(green_pct*0.7 + (grid["dist_paths_m"].fillna(0).clip(0,100)/100*20) + (100-water_pct.clip(0,100))*0.1).clip(0,100)
    grid["event_candidate_class"]=pd.cut(grid["event_candidate_score"],bins=[-0.01,35,60,100],labels=["Low","Medium","Higher"],include_lowest=True)
    grid["quiet_nature_class"]=pd.cut(grid["quiet_nature_score"],bins=[-0.01,35,60,100],labels=["Low","Medium","Higher"],include_lowest=True)
    print("[5/6] Export layers, CSV, summary...")
    grid.to_file(OUT/"potential_grid_10m.gpkg",driver="GPKG")
    boundary.to_file(OUT/"study_boundary.gpkg",driver="GPKG")
    grid.drop(columns="geometry").to_csv(OUT/"potential_grid_metrics.csv",index=False)
    summary={"boundary_area_m2":float(study_geom.area),"boundary_area_ha":float(study_geom.area/10000),"grid_size_m":GRID_SIZE,"grid_cells":len(grid),"layers_loaded":list(layers.keys()),"mapped_area_m2":{k:float(v.area) if v is not None else None for k,v in unions.items()},"note":"Scores are exploratory proxies from incomplete OSM layers; not legal buffers, not field-verified, and not final suitability."}
    (OUT/"analysis_summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
    print("[6/6] Create thematic map exports...")
    maps=[("green_pct","Карта зелёного покрытия","greens"),("buildings_pct","Покрытие зданиями","buildings"),("event_candidate_score","Предварительный потенциал временных событий","event_potential"),("quiet_nature_score","Предварительный потенциал тихого отдыха","quiet_potential")]
    for col,title,filename in maps:
        fig,ax=plt.subplots(figsize=(10,10))
        grid.plot(column=col,ax=ax,legend=True,edgecolor="none",cmap="viridis",vmin=0,vmax=100)
        boundary.boundary.plot(ax=ax,color="black",linewidth=1.1)
        ax.set_title(title+"\n10 m grid | exploratory analysis",fontsize=13)
        ax.set_axis_off(); fig.tight_layout()
        fig.savefig(OUT/f"{filename}.png",dpi=220,bbox_inches="tight")
        plt.close(fig)
    print("\nDONE. Outputs at:",OUT)
    print("- potential_grid_10m.gpkg")
    print("- potential_grid_metrics.csv")
    print("- analysis_summary.json")
    print("- 4 thematic PNG maps")

if __name__=="__main__":
    main()
