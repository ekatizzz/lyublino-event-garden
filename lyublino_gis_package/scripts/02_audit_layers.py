#!/usr/bin/env python3
"""Audit the OSM GeoPackage layers created by 01_prepare_lyublino.py."""
from pathlib import Path
import csv
import json
import sys

try:
    import geopandas as gpd
    import fiona
except ImportError as e:
    print("Missing dependencies. Activate your venv and run: pip install -r requirements.txt")
    raise

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
LAYER_DIR = OUT / "working_layers"
REPORT_CSV = OUT / "layer_audit.csv"
REPORT_JSON = OUT / "layer_audit.json"

files = sorted(LAYER_DIR.glob("*.gpkg"))
if not files:
    print(f"No GeoPackage layers found in {LAYER_DIR}")
    sys.exit(1)

rows = []
for path in files:
    try:
        names = fiona.listlayers(path)
        for name in names:
            gdf = gpd.read_file(path, layer=name)
            valid = gdf.geometry.is_valid if not gdf.empty else []
            row = {
                "file": path.name,
                "layer": name,
                "features": int(len(gdf)),
                "geometry_types": ";".join(sorted(map(str, gdf.geom_type.unique()))) if not gdf.empty else "EMPTY",
                "crs": str(gdf.crs),
                "empty_geometries": int(gdf.geometry.is_empty.sum()) if not gdf.empty else 0,
                "invalid_geometries": int((~valid).sum()) if len(valid) else 0,
                "bounds": ";".join(f"{v:.3f}" for v in gdf.total_bounds) if not gdf.empty else "",
                "area_m2": round(float(gdf.to_crs("EPSG:32637").geometry.area.sum()), 2) if not gdf.empty and gdf.crs else None,
            }
            rows.append(row)
            print(f"\n[{path.name} :: {name}]")
            for k, v in row.items():
                if k not in ("file", "layer"):
                    print(f"{k}: {v}")
    except Exception as e:
        rows.append({"file": path.name, "error": str(e)})
        print(f"ERROR reading {path.name}: {e}")

with REPORT_CSV.open("w", newline="", encoding="utf-8-sig") as f:
    fieldnames = sorted({key for row in rows for key in row})
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)
REPORT_JSON.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"\nAudit complete. Reports saved:\n- {REPORT_CSV}\n- {REPORT_JSON}")
