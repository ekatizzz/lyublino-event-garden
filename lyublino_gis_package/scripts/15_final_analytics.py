import os
import csv
from collections import defaultdict
from qgis.core import QgsProject

ROOT = os.path.expanduser("~/Downloads/lyublino_gis_package")
OUT = ROOT + "/output/gis_step13_final_analytics"
os.makedirs(OUT, exist_ok=True)

project = QgsProject.instance()

layer = next(
    l for l in project.mapLayers().values()
    if "constraints_potential_step8" in l.source()
)

fields = [f.name() for f in layer.fields()]
features = list(layer.getFeatures())

def get_value(feature, field):
    value = feature[field] if field in fields else None
    if value is None:
        return None
    try:
        return float(value)
    except (ValueError, TypeError):
        return None

def write_csv(filename, header, rows):
    with open(
        OUT + "/" + filename,
        "w", newline="", encoding="utf-8-sig"
    ) as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(header)
        writer.writerows(rows)

print("Total cells:", len(features))

# 1. Area by event potential class
classes = defaultdict(lambda: {"count": 0, "area": 0})

for f in features:
    cls = str(f["event_class"])
    area = get_value(f, "cell_area_m2") or 0
    classes[cls]["count"] += 1
    classes[cls]["area"] += area

rows = []
for cls, data in sorted(classes.items()):
    rows.append([
        cls,
        data["count"],
        round(data["area"], 2),
        round(data["area"] / 410000 * 100, 2)
    ])

write_csv(
    "event_potential_distribution.csv",
    ["Класс", "Ячеек", "Площадь м²", "Доля территории %"],
    rows
)

# 2. Area by quiet nature class
classes = defaultdict(lambda: {"count": 0, "area": 0})

for f in features:
    cls = str(f["quiet_class"])
    area = get_value(f, "cell_area_m2") or 0
    classes[cls]["count"] += 1
    classes[cls]["area"] += area

rows = []
for cls, data in sorted(classes.items()):
    rows.append([
        cls,
        data["count"],
        round(data["area"], 2),
        round(data["area"] / 410000 * 100, 2)
    ])

write_csv(
    "quiet_potential_distribution.csv",
    ["Класс", "Ячеек", "Площадь м²", "Доля территории %"],
    rows
)

# 3. General statistics
metrics = [
    "ndvi_value",
    "dist_paths_m",
    "dist_poi_m",
    "dist_rail_m",
    "buildings_pct",
    "green_pct",
    "event_score",
    "quiet_score",
    "conservation_score"
]

rows = []
for field in metrics:
    values = [
        get_value(f, field)
        for f in features
    ]
    values = [v for v in values if v is not None]

    if not values:
        continue

    values.sort()
    n = len(values)
    median = (
        values[n // 2] if n % 2
        else (values[n // 2 - 1] + values[n // 2]) / 2
    )

    rows.append([
        field,
        n,
        round(min(values), 3),
        round(max(values), 3),
        round(sum(values) / n, 3),
        round(median, 3)
    ])

write_csv(
    "indicator_statistics.csv",
    ["Показатель", "Количество", "Минимум", "Максимум", "Среднее", "Медиана"],
    rows
)

# 4. Constraint proxy
blocked = sum(
    1 for f in features
    if bool(f["hard_exclusion_proxy"])
)

write_csv(
    "constraint_proxy.csv",
    ["Показатель", "Ячеек", "Площадь м²", "Доля %"],
    [[
        "hard_exclusion_proxy",
        blocked,
        round(blocked * 100, 2),
        round(blocked * 100 / 410000 * 100, 2)
    ]]
)

print("\nFINAL ANALYTICS COMPLETE")
print("Output:", OUT)

for filename in [
    "event_potential_distribution.csv",
    "quiet_potential_distribution.csv",
    "indicator_statistics.csv",
    "constraint_proxy.csv"
]:
    print("Created:", filename)
