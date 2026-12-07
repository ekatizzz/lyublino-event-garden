import os
import csv
import numpy as np
from osgeo import gdal

from qgis.core import (
    QgsProject, QgsRasterLayer, QgsLayerTreeGroup,
    QgsSingleBandPseudoColorRenderer, QgsRasterShader,
    QgsColorRampShader
)
from qgis.PyQt.QtGui import QColor

ROOT = os.path.expanduser("~/Downloads/lyublino_gis_package")
DEM = ROOT + "/input/terrain/copernicus_dem_glo30_lyublino.tif"
BOUNDARY = ROOT + "/output/processed_layers/boundary_provisional_32637.gpkg"
OUT = ROOT + "/output/gis_step11_terrain"

os.makedirs(OUT, exist_ok=True)

ELEV = OUT + "/terrain_elevation.tif"
SLOPE = OUT + "/terrain_slope.tif"
ASPECT = OUT + "/terrain_aspect.tif"
CSV = OUT + "/terrain_statistics.csv"

print("\n[1/5] Checking input data...")

if not os.path.exists(DEM):
    raise Exception("DEM file not found")

if not os.path.exists(BOUNDARY):
    raise Exception("Boundary file not found")

src = gdal.Open(DEM)
if src is None:
    raise Exception("Cannot read DEM")

print("Source CRS:", src.GetProjection())
print("Source dimensions:", src.RasterXSize, src.RasterYSize)

print("\n[2/5] Clipping and reprojecting DEM...")

options = gdal.WarpOptions(
    format="GTiff",
    dstSRS="EPSG:32637",
    xRes=30,
    yRes=30,
    resampleAlg="bilinear",
    cutlineDSName=BOUNDARY,
    cutlineLayer="boundary",
    cropToCutline=True,
    dstNodata=-9999,
    creationOptions=["COMPRESS=LZW", "TILED=YES"]
)

result = gdal.Warp(ELEV, DEM, options=options)

if result is None:
    raise Exception("DEM clipping/reprojection failed")

result = None

print("Elevation raster created:", ELEV)

print("\n[3/5] Calculating slope...")

result = gdal.DEMProcessing(
    SLOPE,
    ELEV,
    "slope",
    format="GTiff",
    computeEdges=True,
    alg="Horn",
    creationOptions=["COMPRESS=LZW", "TILED=YES"]
)

if result is None:
    raise Exception("Slope calculation failed")

result = None
print("Slope raster created:", SLOPE)

print("\n[4/5] Calculating aspect...")

result = gdal.DEMProcessing(
    ASPECT,
    ELEV,
    "aspect",
    format="GTiff",
    computeEdges=True,
    zeroForFlat=True,
    alg="Horn",
    creationOptions=["COMPRESS=LZW", "TILED=YES"]
)

if result is None:
    raise Exception("Aspect calculation failed")

result = None
print("Aspect raster created:", ASPECT)

print("\n[5/5] Calculating terrain statistics...")

def raster_stats(path):
    ds = gdal.Open(path)
    band = ds.GetRasterBand(1)
    arr = band.ReadAsArray().astype(float)
    nodata = band.GetNoDataValue()

    valid = np.isfinite(arr)

    if nodata is not None:
        valid &= arr != nodata

    values = arr[valid]

    if len(values) == 0:
        raise Exception("No valid raster pixels: " + path)

    stats = {
        "valid_pixels": int(len(values)),
        "minimum": float(np.min(values)),
        "maximum": float(np.max(values)),
        "mean": float(np.mean(values)),
        "median": float(np.median(values)),
        "std_dev": float(np.std(values))
    }

    ds = None
    return stats

datasets = {
    "Elevation_m": raster_stats(ELEV),
    "Slope_degrees": raster_stats(SLOPE),
    "Aspect_degrees": raster_stats(ASPECT)
}

with open(CSV, "w", newline="", encoding="utf-8-sig") as f:
    writer = csv.writer(f, delimiter=";")
    writer.writerow(["Indicator", "Valid pixels", "Minimum", "Maximum",
                     "Mean", "Median", "Standard deviation"])

    for name, s in datasets.items():
        writer.writerow([
            name,
            s["valid_pixels"],
            round(s["minimum"], 3),
            round(s["maximum"], 3),
            round(s["mean"], 3),
            round(s["median"], 3),
            round(s["std_dev"], 3)
        ])

project = QgsProject.instance()

group = project.layerTreeRoot().findGroup("05 — РЕЛЬЕФ")
if group is None:
    group = project.layerTreeRoot().addGroup("05 — РЕЛЬЕФ")

for name in [
    "Высоты — Copernicus DEM GLO-30",
    "Уклоны — градусы",
    "Экспозиция склонов — градусы"
]:
    for old in project.mapLayersByName(name):
        project.removeMapLayer(old.id())

layers = [
    (ELEV, "Высоты — Copernicus DEM GLO-30"),
    (SLOPE, "Уклоны — градусы"),
    (ASPECT, "Экспозиция склонов — градусы")
]

for path, name in layers:
    layer = QgsRasterLayer(path, name)

    if not layer.isValid():
        print("WARNING: cannot load into QGIS:", name)
        continue

    project.addMapLayer(layer, False)
    node = group.addLayer(layer)
    node.setItemVisibilityChecked(False)
    print("ADDED TO PROJECT:", name)

project.setFileName(
    ROOT + "/output/gis_visualization/Lyublino_GIS_Visualization.qgz"
)

saved = project.write()

print("\n====================================")
print("TERRAIN ANALYSIS COMPLETE")
print("PROJECT SAVED:", saved)
print("OUTPUT:", OUT)
print("STATISTICS:", CSV)
print("====================================")

for name, stats in datasets.items():
    print("\n", name)
    for key, value in stats.items():
        print(" ", key, ":", round(value, 3) if isinstance(value, float) else value)
