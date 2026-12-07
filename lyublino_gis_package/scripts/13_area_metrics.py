import os
import csv
from qgis.core import (
    QgsProject, QgsVectorLayer, QgsFeatureRequest, QgsGeometry,
    QgsCoordinateReferenceSystem, QgsCoordinateTransform
)

ROOT = os.path.expanduser("~/Downloads/lyublino_gis_package")
OUT = ROOT + "/output/gis_step12_metrics"
os.makedirs(OUT, exist_ok=True)

project = QgsProject.instance()
layers = list(project.mapLayers().values())

def find_layer(filename_part):
    for layer in layers:
        if filename_part in layer.source():
            return layer
    raise Exception("Layer not found: " + filename_part)

boundary = find_layer("boundary_provisional_32637")
vegetation = find_layer("vegetation_polygon")
buildings = find_layer("buildings_polygon")
water = find_layer("water_polygon")
paths = find_layer("paths_line")

crs = QgsCoordinateReferenceSystem("EPSG:32637")
transform = QgsCoordinateTransform(
    boundary.crs(), crs, project
)

boundary_geom = next(boundary.getFeatures()).geometry()
boundary_geom.transform(transform)
total_area = boundary_geom.area()

def calculate_area(layer, condition=None):
    total = 0
    count = 0

    for feature in layer.getFeatures():
        if condition and not condition(feature):
            continue

        geom = feature.geometry()
        if geom.isEmpty():
            continue

        geom = QgsGeometry(geom)
        tr = QgsCoordinateTransform(layer.crs(), crs, project)
        geom.transform(tr)
        clipped = geom.intersection(boundary_geom)

        if not clipped.isEmpty():
            total += clipped.area()
            count += 1

    return total, count

def calculate_length(layer):
    total = 0
    count = 0

    for feature in layer.getFeatures():
        geom = feature.geometry()
        if geom.isEmpty():
            continue

        geom = QgsGeometry(geom)
        tr = QgsCoordinateTransform(layer.crs(), crs, project)
        geom.transform(tr)
        clipped = geom.intersection(boundary_geom)

        if not clipped.isEmpty():
            total += clipped.length()
            count += 1

    return total, count

wood_area, wood_count = calculate_area(
    vegetation,
    lambda f: f["natural"] == "wood"
)

park_area, park_count = calculate_area(
    vegetation,
    lambda f: f["leisure"] == "park"
)

building_area, building_count = calculate_area(buildings)
water_area, water_count = calculate_area(water)
path_length, path_count = calculate_length(paths)

rows = [
    ["Рабочая территория", total_area, 100, "Площадь рабочей границы"],
    ["Полигоны natural=wood", wood_area, wood_area / total_area * 100, "Картографированные лесные массивы"],
    ["Парковые территории OSM", park_area, park_area / total_area * 100, "Границы парков, не площадь крон"],
    ["Застройка", building_area, building_area / total_area * 100, "Площадь контуров зданий"],
    ["Водная поверхность", water_area, water_area / total_area * 100, "Люблинский пруд"],
]

csv_path = OUT + "/area_metrics.csv"

with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
    writer = csv.writer(f, delimiter=";")
    writer.writerow(["Показатель", "Площадь, м²", "Доля, %", "Метод"])
    for row in rows:
        writer.writerow([
            row[0], round(row[1], 2),
            round(row[2], 2), row[3]
        ])

with open(OUT + "/linear_metrics.csv", "w", newline="", encoding="utf-8-sig") as f:
    writer = csv.writer(f, delimiter=";")
    writer.writerow(["Показатель", "Длина, м", "Количество объектов"])
    writer.writerow(["Существующие дорожки", round(path_length, 2), path_count])

print("\n========== AREA METRICS ==========")
for row in rows:
    print(row[0], ":", round(row[1], 2), "m² |", round(row[2], 2), "%")

print("\nPath length:", round(path_length, 2), "m")
print("Path features:", path_count)
print("\nSaved:", csv_path)
print("Output:", OUT)
print("==================================")
