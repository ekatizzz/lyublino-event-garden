#!/usr/bin/env python3
"""Starter GIS pipeline for the Lyublino estate study (41 ha).

IMPORTANT: This script creates a PROVISIONAL square study boundary centered on a
geocoded location. It is not the official estate boundary. Replace it with a
verified polygon before drawing planning conclusions.
"""
from pathlib import Path
import json, time, sys
import requests
import geopandas as gpd
import pandas as pd
import matplotlib.pyplot as plt
from shapely.geometry import box
from shapely.ops import transform
from pyproj import Transformer

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
raw = OUT / "source_data"
working = OUT / "working_layers"
analysis = OUT / "analysis"
maps = OUT / "maps"
for d in [OUT, raw, working, analysis, maps]: d.mkdir(parents=True, exist_ok=True)

PROJECT = {
    "project_name": "Lyublino Neurodesign 41 ha",
    "place_query": "Museum Estate Lyublino, Moscow, Russia",
    "area_m2": 410000,
    "project_crs": "EPSG:32637",
    "overpass_endpoint": "https://overpass-api.de/api/interpreter",
    "nominatim_endpoint": "https://nominatim.openstreetmap.org/search",
    "note": "Boundary is provisional until replaced with verified official estate polygon."
}

HEADERS = {"User-Agent": "LyublinoLandscapeStudy/1.0 (educational GIS project)"}


# --- Geocode place center ---
def geocode(query):
    r = requests.get(PROJECT["nominatim_endpoint"], params={"q": query, "format": "jsonv2", "limit": 1}, headers=HEADERS, timeout=40)
    r.raise_for_status()
    result = r.json()
    if not result:
        raise RuntimeError(f"Geocoding returned no results for: {query}")
    return float(result[0]["lon"]), float(result[0]["lat"]), result[0].get("display_name", query)


lon, lat, display_name = geocode(PROJECT["place_query"])
time.sleep(1.2)  # respect Nominatim usage


# Create square area equal to 41 ha in projected CRS. This is a provisional frame.
from shapely.ops import transform as geom_transform
o = Transformer.from_crs("EPSG:4326", PROJECT["project_crs"], always_xy=True)
center_x, center_y = o.transform(lon, lat)
side = PROJECT["area_m2"] ** 0.5
boundary_proj = box(center_x-side/2, center_y-side/2, center_x+side/2, center_y+side/2)
back = Transformer.from_crs(PROJECT["project_crs"], "EPSG:4326", always_xy=True)
boundary_ll = geom_transform(back.transform, boundary_proj)
aoi = gpd.GeoDataFrame([{"boundary_type":"PROVISIONAL_SQUARE","area_m2":PROJECT["area_m2"],"source":"square centered on geocoded place; replace with official boundary"}], geometry=[boundary_ll], crs="EPSG:4326")
aoi_proj = aoi.to_crs(PROJECT["project_crs"])
aoi_proj.to_file(working / "provisional_boundary.gpkg", layer="boundary", driver="GPKG")

# Download OSM features using Overpass. Query by bounding box around provisional frame.
minx, miny, maxx, maxy = aoi.total_bounds
bbox = f"{miny},{minx},{maxy},{maxx}"
queries = {
    "buildings": f'way["building"]({bbox}); relation["building"]({bbox});',
    "paths_roads": f'way["highway"]({bbox});',
    "water": f'way["natural"="water"]({bbox}); way["waterway"]({bbox}); relation["natural"="water"]({bbox});',
    "green_vegetation": f'way["leisure"="park"]({bbox}); way["landuse"="grass"]({bbox}); way["natural"="wood"]({bbox}); way["landuse"="forest"]({bbox}); way["natural"="tree_row"]({bbox});',
    "points_of_interest": f'node["historic"]({bbox}); node["tourism"]({bbox}); node["amenity"]({bbox});',
}

def fetch_overpass(query, layer_name):
    # Save the raw Overpass query for reproducibility. OSMnx retrieves and converts
    # the feature geometries directly from the AOI polygon.
    full = f"[out:json][timeout:90];({query});out body;>;out skel qt;"
    (raw / f"{layer_name}_query.txt").write_text(full, encoding="utf-8")
    import osmnx as ox
    tags = {
        "buildings": {"building": True},
        "paths_roads": {"highway": True},
        "water": {"natural": "water", "waterway": True},
        "green_vegetation": {"leisure": "park", "landuse": ["grass", "forest"], "natural": ["wood", "tree_row"]},
        "points_of_interest": {"historic": True, "tourism": True, "amenity": True}
    }[layer_name]
    polygon = aoi.geometry.iloc[0]
    gdf = ox.features_from_polygon(polygon, tags=tags)
    if gdf is None or gdf.empty:
        return gpd.GeoDataFrame(geometry=[], crs="EPSG:4326")
    gdf = gdf.reset_index(drop=True).to_crs("EPSG:4326")
    gdf = gpd.clip(gdf, aoi)
    if not gdf.empty:
        gdf.to_file(working / f"{layer_name}.gpkg", layer=layer_name, driver="GPKG")
    return gdf

layers = {}
for name, q in queries.items():
    print(f"Downloading OSM: {name}")
    try:
        layers[name] = fetch_overpass(q, name)
    except Exception as e:
        print(f"[WARN] Layer {name} failed: {e}")
        layers[name] = gpd.GeoDataFrame(geometry=[], crs="EPSG:4326")
    time.sleep(2)

# Clip, project, and save a unified GeoPackage
all_layers = []
for name, gdf in layers.items():
    if gdf is None or gdf.empty:
        continue
    try:
        gdf = gdf.to_crs(PROJECT["project_crs"])
        boundary = aoi_proj.geometry.iloc[0]
        clipped = gpd.clip(gdf, boundary)
        if not clipped.empty:
            clipped.to_file(OUT / "lyublino_osm_layers.gpkg", layer=name, driver="GPKG")
            all_layers.append((name, clipped))
    except Exception as e:
        print(f"[WARN] Failed to clip/save {name}: {e}")

# Summary table
summary = []
for name, gdf in all_layers:
    geom_types = gdf.geom_type.value_counts().to_dict()
    summary.append({"layer": name, "feature_count": len(gdf), "geometry_types": str(geom_types)})
pd.DataFrame(summary).to_csv(OUT / "layer_summary.csv", index=False, encoding="utf-8-sig")

# Simple map export: provisional AOI + available features
fig, ax = plt.subplots(figsize=(11, 11))
aoi_proj.boundary.plot(ax=ax, linewidth=2, color="#333333")
for name, gdf in all_layers:
    if name == "water": gdf.plot(ax=ax, color="#80c8e3", linewidth=1.2)
    elif name == "buildings": gdf.plot(ax=ax, color="#c9b89b", edgecolor="#8c7657", linewidth=.3)
    elif name == "paths_roads": gdf.plot(ax=ax, color="#c5a36d", linewidth=.7)
    elif name == "green_vegetation": gdf.plot(ax=ax, color="#7ea64b", alpha=.5)
ax.set_title("Lyublino estate — provisional 41 ha study frame\nNot an official boundary", fontsize=14)
ax.set_axis_off()
fig.tight_layout()
fig.savefig(maps / "01_base_map_provisional.png", dpi=250, bbox_inches="tight")
plt.close(fig)

metadata = {
    **PROJECT,
    "geocoded_place": display_name,
    "center_lon_lat": [lon, lat],
    "provisional_frame_side_m": round(side, 2),
    "provisional_frame_area_m2": PROJECT["area_m2"],
    "bbox_wgs84": [minx, miny, maxx, maxy],
    "data_sources": ["OpenStreetMap via OSMnx/Overpass", "Nominatim geocoding"],
    "warning": "Study frame is a provisional square and is NOT the official estate boundary. Validate and replace before spatial conclusions. OSM completeness varies."
}
(OUT / "project_metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
print("\nDONE. Outputs in:", OUT)
print("IMPORTANT: Replace provisional boundary with verified estate boundary before interpreting analysis.")
