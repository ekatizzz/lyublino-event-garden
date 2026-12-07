#!/usr/bin/env python3
"""Step 3: normalize, validate, clip and separate Lyublino OSM layers.

Input: output/working_layers/*.gpkg from 01_prepare_lyublino.py
Output: output/processed_layers/*.gpkg + CSV summary

IMPORTANT: provisional_boundary.gpkg is a temporary 41 ha square, not an official
heritage/park boundary. Outputs are preliminary until replaced by verified geometry.
"""
from pathlib import Path
import sys
import json
import warnings

try:
    import geopandas as gpd
    import pandas as pd
    import fiona
    from shapely.geometry import Polygon, MultiPolygon, LineString, MultiLineString, Point, MultiPoint, GeometryCollection
    from shapely.ops import unary_union
except ImportError as exc:
    print(f"Missing dependency: {exc}\nInstall project requirements in the active venv with: python -m pip install geopandas fiona shapely pandas")
    sys.exit(1)


ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
INPUT = OUT / "working_layers"
PROCESSED = OUT / "processed_layers"
TARGET_CRS = "EPSG:32637"

THEMES = {
    "buildings": "buildings.gpkg",
    "vegetation": "green_vegetation.gpkg",
    "paths": "paths_roads.gpkg",
    "water": "water.gpkg",
    "poi": "points_of_interest.gpkg",
}


def fix_geom(geom):
    if geom is None or geom.is_empty:
        return None
    if not geom.is_valid:
        try:
            geom = geom.make_valid()
        except Exception:
            try:
                geom = geom.buffer(0)
            except Exception:
                return None
    return geom if geom is not None and not geom.is_empty else None



def components(geom):
    """Return simple geometry parts, recursively unpacking collections."""
    if geom is None or geom.is_empty:
        return []
    if isinstance(geom, GeometryCollection) or hasattr(geom, "geoms") and not isinstance(geom, (Polygon, LineString, Point)):
        out = []
        for part in geom.geoms:
            out.extend(components(part))
        return out
    return [geom]



def geom_family(geom):
    if isinstance(geom, (Polygon, MultiPolygon)):
        return "polygon"
    if isinstance(geom, (LineString, MultiLineString)):
        return "line"
    if isinstance(geom, (Point, MultiPoint)):
        return "point"
    return "other"



def load_boundary():
    p = INPUT / "provisional_boundary.gpkg"
    if not p.exists():
        raise FileNotFoundError(f"Boundary not found: {p}")
    b = gpd.read_file(p)
    if b.empty:
        raise ValueError("Boundary layer is empty")
    if b.crs is None:
        raise ValueError("Boundary CRS is missing; cannot safely reproject")
    b = b.to_crs(TARGET_CRS)
    b.geometry = b.geometry.apply(fix_geom)
    b = b[b.geometry.notna()]
    boundary = unary_union(list(b.geometry))
    if boundary is None or boundary.is_empty:
        raise ValueError("Boundary union is empty")
    return boundary



def read_and_prepare(path, boundary):
    gdf = gpd.read_file(path)
    if gdf.empty:
        return gdf
    if gdf.crs is None:
        raise ValueError(f"CRS missing in {path.name}")
    gdf = gdf.to_crs(TARGET_CRS)
    gdf.geometry = gdf.geometry.apply(fix_geom)
    gdf = gdf[gdf.geometry.notna()].copy()
    if gdf.empty:
        return gdf
    # Clip by the current (provisional) project boundary.
    clipped = gdf[gdf.geometry.intersects(boundary)].copy()
    if clipped.empty:
        return clipped
    clipped.geometry = clipped.geometry.apply(lambda geom: fix_geom(geom.intersection(boundary)))
    clipped = clipped[clipped.geometry.notna()].copy()
    # Drop exact duplicate geometries within each source layer.
    clipped = clipped.drop_duplicates(subset=[clipped.geometry.name]).reset_index(drop=True)
    return clipped


def write_gpkg(gdf, path, layer_name):
    if gdf.empty:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    # GPKG supports mixed geometry when no geometry type is forced.
    gdf.to_file(path, layer=layer_name, driver="GPKG")
    return True



def main():
    PROCESSED.mkdir(parents=True, exist_ok=True)
    boundary = load_boundary()
    boundary_area = float(boundary.area)
    summary_rows = []
    issues = []

    # Save the normalized boundary separately for the QGIS project.
    boundary_gdf = gpd.GeoDataFrame({"boundary_status": ["PROVISIONAL - square; not official estate boundary"],
                                    "area_m2": [boundary_area]},
                                   geometry=[boundary], crs=TARGET_CRS)
    boundary_gdf.to_file(PROCESSED / "boundary_provisional_32637.gpkg", layer="boundary", driver="GPKG")



    for theme, filename in THEMES.items():
        source = INPUT / filename
        if not source.exists():
            issues.append(f"Missing source: {source.name}")
            print(f"\n[SKIP] {filename} not found")
            continue
        print(f"\nProcessing: {filename}")
        try:
            gdf = read_and_prepare(source, boundary)
        except Exception as exc:
            issues.append(f"{filename}: {type(exc).__name__}: {exc}")
            print(f"[ERROR] {exc}")
            continue
        if gdf.empty:
            print("  No features intersect provisional boundary")
            summary_rows.append({"theme": theme, "geometry_family": "all", "features": 0,
                               "area_m2_sum": 0, "length_m_sum": 0, "crs": TARGET_CRS})
            continue

        # Keep a clipped mixed-geometry copy for transparency/reference.
        mixed_path = PROCESSED / f"{theme}_clipped_mixed.gpkg"
        write_gpkg(gdf, mixed_path, theme)

        # Split geometry families to make subsequent analyses more reliable.
        families = {"polygon": [], "line": [], "point": [], "other": []}
        for idx, row in gdf.iterrows():
            for part in components(row.geometry):
                fam = geom_family(part)
                attrs = row.drop(labels=[gdf.geometry.name]).to_dict()
                attrs["source_index"] = int(idx)
                families[fam].append({**attrs, "geometry": part})

        for fam, records in families.items():
            if not records:
                continue
            out_gdf = gpd.GeoDataFrame(records, geometry="geometry", crs=TARGET_CRS)
            out_gdf = out_gdf[out_gdf.geometry.notna() & ~out_gdf.geometry.is_empty].copy()
            out_gdf = out_gdf.drop_duplicates(subset=[out_gdf.geometry.name]).reset_index(drop=True)
            out_path = PROCESSED / f"{theme}_{fam}.gpkg"
            write_gpkg(out_gdf, out_path, f"{theme}_{fam}")
            area_sum = float(out_gdf.geometry.area.sum()) if fam == "polygon" else 0.0
            length_sum = float(out_gdf.geometry.length.sum()) if fam == "line" else 0.0
            summary_rows.append({"theme": theme, "geometry_family": fam, "features": len(out_gdf),
                               "area_m2_sum": round(area_sum, 2), "length_m_sum": round(length_sum, 2),
                               "crs": TARGET_CRS})
            print(f"  {fam}: {len(out_gdf)} features | polygon area sum={area_sum:.2f} m² | line length sum={length_sum:.2f} m")

    pd.DataFrame(summary_rows).to_csv(OUT / "processed_layer_summary.csv", index=False, encoding="utf-8-sig")
    report = {
        "target_crs": TARGET_CRS,
        "boundary_area_m2": round(boundary_area, 2),
        "boundary_status": "PROVISIONAL square; not official estate/heritage boundary",
        "processed_layers_dir": str(PROCESSED),
        "issues": issues,
        "summary_csv": str(OUT / "processed_layer_summary.csv"),
    }
    (OUT / "processing_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\nDONE. Processed layers are in:", PROCESSED)
    print("Summary:", OUT / "processed_layer_summary.csv")
    print("Report:", OUT / "processing_report.json")
    print("\nREMINDER: boundary is provisional. Do not treat area/coverage metrics as final estate statistics.")
    if issues:
        print("\nIssues encountered:")
        for issue in issues:
            print(" -", issue)

if __name__ == "__main__":
    main()
