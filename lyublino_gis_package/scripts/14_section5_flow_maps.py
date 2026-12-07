from qgis.core import (
    QgsProject, QgsVectorLayer, QgsFeature, QgsGeometry, QgsPointXY,
    QgsField, QgsVectorFileWriter, QgsCoordinateTransform,
    QgsGraduatedSymbolRenderer, QgsRendererRange,
    QgsFillSymbol, QgsLineSymbol, QgsMarkerSymbol,
    QgsCategorizedSymbolRenderer, QgsRendererCategory,
    QgsWkbTypes
)
from qgis.PyQt.QtCore import QVariant
from qgis.PyQt.QtGui import QColor
import os, math

project = QgsProject.instance()
root = "/Users/a1/Downloads/lyublino_gis_package"
out = os.path.join(root, "output", "section5_flow_maps")
os.makedirs(out, exist_ok=True)

print("\n========== РАЗДЕЛ 5: АНАЛИЗ ПОТОКОВ ==========")

def find_layer(name):
    matches = project.mapLayersByName(name)
    for layer in matches:
        if layer.isValid():
            return layer
    raise Exception("Не найден слой: " + name)

paths = find_layer("Существующие дорожки")
poi = find_layer("Точки интереса")
boundary_layer = find_layer("Рабочая граница территории")
grid = find_layer("Аналитическая сетка 10 м — Step 8")

boundary = next(boundary_layer.getFeatures()).geometry()
boundary = QgsGeometry(boundary)

print("Дорожек:", paths.featureCount())
print("Точек интереса:", poi.featureCount())
print("Ячеек аналитической сетки:", grid.featureCount())

# ---------- Вспомогательные функции ----------

def memory_layer(name, geom_type, fields):
    layer = QgsVectorLayer(
        geom_type + "?crs=EPSG:32637",
        name,
        "memory"
    )
    provider = layer.dataProvider()
    provider.addAttributes(fields)
    layer.updateFields()
    return layer

def save_gpkg(layer, filename, layer_name):
    path = os.path.join(out, filename)
    if os.path.exists(path):
        os.remove(path)

    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = "GPKG"
    options.layerName = layer_name
    options.fileEncoding = "UTF-8"

    result = QgsVectorFileWriter.writeAsVectorFormatV3(
        layer, path, project.transformContext(), options
    )
    if result[0] != QgsVectorFileWriter.NoError:
        raise Exception("Ошибка записи " + filename + ": " + str(result))

    saved = QgsVectorLayer(
        path + "|layername=" + layer_name,
        layer.name(),
        "ogr"
    )
    if not saved.isValid():
        raise Exception("Не удалось открыть результат: " + path)
    return saved

def add_memory_features(layer, features):
    layer.dataProvider().addFeatures(features)
    layer.updateExtents()

def field_value(feature, name, default=0):
    idx = feature.fields().indexFromName(name)
    if idx < 0:
        return default
    value = feature[name]
    if value is None:
        return default
    try:
        value = float(value)
        if not math.isfinite(value):
            return default
        return value
    except:
        return default

def normalized(value, minimum, maximum):
    if maximum <= minimum:
        return 0.0
    return max(0.0, min(100.0, (value-minimum)/(maximum-minimum)*100.0))

def point_geometries(geom):
    result = []
    if geom is None or geom.isEmpty():
        return result
    if QgsWkbTypes.geometryType(geom.wkbType()) == QgsWkbTypes.PointGeometry:
        if geom.isMultipart():
            result.extend(geom.asMultiPoint())
        else:
            result.append(geom.asPoint())
    else:
        for part in geom.asGeometryCollection():
            result.extend(point_geometries(part))
    return result

# ---------- Подготовка дорожной сети ----------

path_features = list(paths.getFeatures())
poi_features = list(poi.getFeatures())
grid_features = list(grid.getFeatures())

# Геометрии и атрибуты дорожек
line_data = []
for f in path_features:
    g = QgsGeometry(f.geometry())
    if not g.isEmpty():
        line_data.append((f, g))

# Точки-кандидаты: концы линий и реальные пересечения линий
candidate_points = []

for f, g in line_data:
    if g.isMultipart():
        parts = g.asMultiPolyline()
    else:
        parts = [g.asPolyline()]

    for part in parts:
        if len(part) >= 2:
            candidate_points.append(QgsPointXY(part[0]))
            candidate_points.append(QgsPointXY(part[-1]))

print("Проверяем пересечения дорожек...")

for i in range(len(line_data)):
    g1 = line_data[i][1]
    for j in range(i+1, len(line_data)):
        g2 = line_data[j][1]
        try:
            if not g1.boundingBox().intersects(g2.boundingBox()):
                continue
            inter = g1.intersection(g2)
            if inter and not inter.isEmpty():
                candidate_points.extend(point_geometries(inter))
        except Exception:
            pass

# Удаление дублирующихся точек с допуском 2 м
unique_points = []
for p in candidate_points:
    if not boundary.intersects(QgsGeometry.fromPointXY(p)):
        continue
    if all(math.hypot(p.x()-q.x(), p.y()-q.y()) > 2.0 for q in unique_points):
        unique_points.append(p)

# Точки POI для определения близости к аттракторам
poi_geometries = [
    QgsGeometry(f.geometry()) for f in poi_features
    if not f.geometry().isEmpty()
]

# Слои узлов сети
node_fields = [
    QgsField("node_id", QVariant.Int),
    QgsField("node_type", QVariant.String),
    QgsField("degree", QVariant.Int),
    QgsField("near_poi", QVariant.Int),
    QgsField("boundary_access", QVariant.Int)
]

nodes_mem = memory_layer(
    "Узлы сети и потенциальные входы",
    "Point",
    node_fields
)

node_features = []

for number, p in enumerate(unique_points, 1):
    pg = QgsGeometry.fromPointXY(p)

    degree = sum(
        1 for f, line in line_data
        if line.distance(pg) <= 1.5
    )

    near_poi = int(any(
        pg.distance(g) <= 30 for g in poi_geometries
    ))

    boundary_access = int(
        boundary.distance(pg) <= 3.0
    )

    if boundary_access:
        node_type = "Вход / выход"
    elif degree >= 3:
        node_type = "Узел пересечения"
    elif near_poi:
        node_type = "Узел притяжения"
    else:
        node_type = "Конечный узел"

    feature = QgsFeature(nodes_mem.fields())
    feature.setGeometry(pg)
    feature.setAttributes([
        number, node_type, degree, near_poi, boundary_access
    ])
    node_features.append(feature)

add_memory_features(nodes_mem, node_features)
nodes_saved = save_gpkg(
    nodes_mem, "01_network_nodes.gpkg", "network_nodes"
)
project.addMapLayer(nodes_saved)

print("Узлов сети создано:", len(node_features))

# ---------- Маршрутная иерархия ----------

# Значения потенциала из сетки для относительной оценки участков дорожек
event_values = [field_value(f, "event_score_screened") for f in grid_features]
quiet_values = [field_value(f, "quiet_score") for f in grid_features]

event_min, event_max = min(event_values), max(event_values)
quiet_min, quiet_max = min(quiet_values), max(quiet_values)

route_fields = [
    QgsField("route_id", QVariant.Int),
    QgsField("length_m", QVariant.Double),
    QgsField("route_role", QVariant.String),
    QgsField("event_index", QVariant.Double),
    QgsField("quiet_index", QVariant.Double),
    QgsField("priority", QVariant.Double)
]

routes_mem = memory_layer(
    "Основные маршруты и участки сети",
    "LineString",
    route_fields
)

route_features = []

for number, (source_feature, geom) in enumerate(line_data, 1):
    midpoint = geom.interpolate(geom.length()/2.0)
    if midpoint.isEmpty():
        midpoint = geom.centroid()

    nearest_grid = min(
        grid_features,
        key=lambda f: f.geometry().distance(midpoint)
    )

    ev = normalized(
        field_value(nearest_grid, "event_score_screened"),
        event_min, event_max
    )
    qu = normalized(
        field_value(nearest_grid, "quiet_score"),
        quiet_min, quiet_max
    )

    # Приоритет участка по сочетанию доступности и потенциала
    priority = max(ev, qu)

    if ev >= 65 and ev >= qu:
        role = "Потенциальный событийный маршрут"
    elif qu >= 65:
        role = "Маршрут тихого отдыха"
    elif priority >= 35:
        role = "Маршрут общего пользования"
    else:
        role = "Локальная дорожка"

    feature = QgsFeature(routes_mem.fields())
    feature.setGeometry(geom)
    feature.setAttributes([
        number, round(geom.length(), 1), role,
        round(ev, 1), round(qu, 1), round(priority, 1)
    ])
    route_features.append(feature)

add_memory_features(routes_mem, route_features)
routes_saved = save_gpkg(
    routes_mem, "02_route_hierarchy.gpkg", "route_hierarchy"
)
project.addMapLayer(routes_saved)

print("Маршрутных участков создано:", len(route_features))

# ---------- Два сценария относительной активности ----------

heat_fields = [
    QgsField("cell_id", QVariant.Int),
    QgsField("activity_index", QVariant.Double),
    QgsField("activity_class", QVariant.String),
    QgsField("path_access", QVariant.Double),
    QgsField("poi_access", QVariant.Double),
    QgsField("scenario", QVariant.String)
]

def create_heat_layer(layer_name, filename, scenario):
    mem = memory_layer(layer_name, "Polygon", heat_fields)

    source_values = []
    for f in grid_features:
        if scenario == "Обычный режим":
            source_values.append(field_value(f, "quiet_score"))
        else:
            source_values.append(field_value(f, "event_score_screened"))

    vmin, vmax = min(source_values), max(source_values)
    feats = []

    for f in grid_features:
        if scenario == "Обычный режим":
            main = normalized(
                field_value(f, "quiet_score"), vmin, vmax
            )
            # Доступность дорожек и POI усиливает прогноз активности
            raw_path = 100.0 / (1.0 + max(0, field_value(f, "dist_paths_m"))/20.0)
            raw_poi = 100.0 / (1.0 + max(0, field_value(f, "dist_poi_m"))/100.0)
            score = 0.70*main + 0.20*raw_path + 0.10*raw_poi
        else:
            main = normalized(
                field_value(f, "event_score_screened"), vmin, vmax
            )
            raw_path = 100.0 / (1.0 + max(0, field_value(f, "dist_paths_m"))/20.0)
            raw_poi = 100.0 / (1.0 + max(0, field_value(f, "dist_poi_m"))/100.0)
            score = 0.75*main + 0.15*raw_path + 0.10*raw_poi

        score = max(0.0, min(100.0, score))

        if score >= 70:
            cls = "Высокая"
        elif score >= 40:
            cls = "Средняя"
        else:
            cls = "Низкая"

        feat = QgsFeature(mem.fields())
        feat.setGeometry(QgsGeometry(f.geometry()))
        feat.setAttributes([
            int(field_value(f, "cell_id", f.id())),
            round(score, 1), cls,
            round(raw_path, 1), round(raw_poi, 1),
            scenario
        ])
        feats.append(feat)

    add_memory_features(mem, feats)
    saved = save_gpkg(mem, filename, "activity_grid")
    project.addMapLayer(saved)
    return saved

quiet_heat = create_heat_layer(
    "Тепловая карта — обычный режим",
    "03_heatmap_ordinary.gpkg",
    "Обычный режим"
)

event_heat = create_heat_layer(
    "Тепловая карта — событийный режим",
    "04_heatmap_event.gpkg",
    "Событийный режим"
)

# ---------- Стили ----------

# Сеть дорожек
routes_saved.setRenderer(
    QgsCategorizedSymbolRenderer(
        "route_role",
        [
            QgsRendererCategory(
                "Потенциальный событийный маршрут",
                QgsLineSymbol.createSimple({
                    "line_color": "#B44755",
                    "line_width": "0.85"
                }),
                "Потенциальный событийный маршрут"
            ),
            QgsRendererCategory(
                "Маршрут тихого отдыха",
                QgsLineSymbol.createSimple({
                    "line_color": "#3E806D",
                    "line_width": "0.75"
                }),
                "Маршрут тихого отдыха"
            ),
            QgsRendererCategory(
                "Маршрут общего пользования",
                QgsLineSymbol.createSimple({
                    "line_color": "#D49B48",
                    "line_width": "0.65"
                }),
                "Маршрут общего пользования"
            ),
            QgsRendererCategory(
                "Локальная дорожка",
                QgsLineSymbol.createSimple({
                    "line_color": "#8C8C8C",
                    "line_width": "0.35"
                }),
                "Локальная дорожка"
            )
        ]
    )
)

nodes_saved.setRenderer(
    QgsCategorizedSymbolRenderer(
        "node_type",
        [
            QgsRendererCategory(
                "Вход / выход",
                QgsMarkerSymbol.createSimple({
                    "name": "circle", "color": "#2B6F9C",
                    "outline_color": "#FFFFFF", "size": "2.6"
                }),
                "Вход / выход"
            ),
            QgsRendererCategory(
                "Узел пересечения",
                QgsMarkerSymbol.createSimple({
                    "name": "circle", "color": "#B44755",
                    "outline_color": "#FFFFFF", "size": "2.2"
                }),
                "Узел пересечения"
            ),
            QgsRendererCategory(
                "Узел притяжения",
                QgsMarkerSymbol.createSimple({
                    "name": "circle", "color": "#D49B48",
                    "outline_color": "#FFFFFF", "size": "2.0"
                }),
                "Узел притяжения"
            ),
            QgsRendererCategory(
                "Конечный узел",
                QgsMarkerSymbol.createSimple({
                    "name": "circle", "color": "#777777",
                    "outline_color": "#FFFFFF", "size": "1.3"
                }),
                "Конечный узел"
            )
        ]
    )
)

def style_heat(layer):
    ranges = []
    specs = [
        (0, 40, "Низкая", "#E6E9E2"),
        (40, 70, "Средняя", "#E9B96F"),
        (70, 100, "Высокая", "#B44755")
    ]
    for low, high, label, color in specs:
        symbol = QgsFillSymbol.createSimple({
            "color": color,
            "outline_style": "no"
        })
        ranges.append(QgsRendererRange(low, high, symbol, label))
    layer.setRenderer(
        QgsGraduatedSymbolRenderer("activity_index", ranges)
    )
    layer.triggerRepaint()

style_heat(quiet_heat)
style_heat(event_heat)
routes_saved.triggerRepaint()
nodes_saved.triggerRepaint()

# Порядок отображения: новые тематические слои выше исходных
root_node = project.layerTreeRoot()
for layer in [event_heat, quiet_heat, nodes_saved, routes_saved]:
    node = root_node.findLayer(layer.id())
    if node:
        clone = node.clone()
        root_node.removeChildNode(node)
        root_node.insertChildNode(0, clone)

project.setCrs(paths.crs())

# Сохраняем проект
project_path = os.path.join(
    root, "output", "gis_visualization",
    "Lyublino_GIS_Visualization.qgz"
)
project.setFileName(project_path)
project.write()

print("\n========== ГОТОВО ==========")
print("Созданы 4 тематических слоя:")
print("1. Узлы сети и потенциальные входы")
print("2. Основные маршруты и участки сети")
print("3. Тепловая карта — обычный режим")
print("4. Тепловая карта — событийный режим")
print("Папка результатов:", out)
print("Проект сохранён:", project_path)
print("\nВАЖНО: индексы активности являются модельными, не фактическими подсчётами посетителей.")
