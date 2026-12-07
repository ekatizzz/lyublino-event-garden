from qgis.core import *
from qgis.PyQt.QtGui import QColor, QFont
from qgis.PyQt.QtCore import Qt
import os

ROOT = os.path.expanduser("~/Downloads/lyublino_gis_package")
OUT = os.path.join(ROOT, "output/gis_visualization")
os.makedirs(OUT, exist_ok=True)

app = QgsApplication.instance()
project = QgsProject.instance()
project.clear()

crs = QgsCoordinateReferenceSystem("EPSG:32637")
project.setCrs(crs)
project.setTitle("Люблинский событийный сад — GIS Visualization")

root = project.layerTreeRoot()

def group(name):
    return root.addGroup(name)

def add_vector(parent, name, path, layername, color,
               outline="#555555", width="0.20", opacity=1.0):
    uri = f"{path}|layername={layername}"
    layer = QgsVectorLayer(uri, name, "ogr")
    if not layer.isValid():
        print("ERROR: cannot load", name, path)
        return None

    if layer.geometryType() == QgsWkbTypes.PolygonGeometry:
        symbol = QgsFillSymbol.createSimple({
            "color": color,
            "outline_color": outline,
            "outline_width": width,
            "outline_width_unit": "MM"
        })
    elif layer.geometryType() == QgsWkbTypes.LineGeometry:
        symbol = QgsLineSymbol.createSimple({
            "line_color": color,
            "line_width": width,
            "line_width_unit": "MM"
        })
    else:
        symbol = QgsMarkerSymbol.createSimple({
            "name": "circle",
            "color": color,
            "outline_color": outline,
            "size": "1.8",
            "size_unit": "MM"
        })

    layer.renderer().setSymbol(symbol)
    layer.setOpacity(opacity)
    project.addMapLayer(layer, False)
    node = parent.addLayer(layer)
    print("LOADED:", name, layer.featureCount())
    return layer

# 1. BASE MAP
base = group("01 — ОПОРНЫЙ ПЛАН")

boundary = add_vector(
    base, "Рабочая граница территории",
    f"{ROOT}/output/processed_layers/boundary_provisional_32637.gpkg",
    "boundary", "255,255,255,0", "#5C2A45", "0.65"
)

buildings = add_vector(
    base, "Здания и сооружения",
    f"{ROOT}/output/processed_layers/buildings_polygon.gpkg",
    "buildings_polygon", "#D9D4CE", "#625B56", "0.20"
)

paths = add_vector(
    base, "Существующие дорожки",
    f"{ROOT}/output/processed_layers/paths_line.gpkg",
    "paths_line", "#C8B99F", width="0.38"
)

water = add_vector(
    base, "Люблинский пруд",
    f"{ROOT}/output/processed_layers/water_polygon.gpkg",
    "water_polygon", "#89C4E3", "#5B9DBB", "0.25"
)

vegetation = add_vector(
    base, "Растительность OSM",
    f"{ROOT}/output/processed_layers/vegetation_polygon.gpkg",
    "vegetation_polygon", "#8FAE8A", "#648263", "0.20", 0.65
)

poi = add_vector(
    base, "Точки интереса",
    f"{ROOT}/output/processed_layers/poi_point.gpkg",
    "poi_point", "#8E4585", "#FFFFFF"
)

# 2. FUNCTIONAL ZONING
analytics = group("02 — АНАЛИТИЧЕСКИЕ РЕЗУЛЬТАТЫ")

zones_path = (
    f"{ROOT}/output/gis_step9_functional_zoning/"
    "functional_zoning_step9.gpkg"
)

zones = QgsVectorLayer(
    f"{zones_path}|layername=functional_zones",
    "Предварительное функциональное зонирование",
    "ogr"
)

if zones.isValid():
    colors = {
        "Quiet recreation": "#A9C6A0",
        "General park landscape": "#D0DCC2",
        "Potential event space (verify on site)": "#E8C58B",
        "Landscape conservation priority": "#78947A",
        "Path / circulation influence": "#D5C2A5",
        "Built / hard constraint": "#A7A2A0"
    }

    categories = []
    field = "functional_zone"

    for value, color in colors.items():
        symbol = QgsFillSymbol.createSimple({
            "color": color,
            "outline_color": "#FFFFFF",
            "outline_width": "0.15"
        })
        categories.append(QgsRendererCategory(value, symbol, value))

    zones.setRenderer(QgsCategorizedSymbolRenderer(field, categories))
    project.addMapLayer(zones, False)
    analytics.addLayer(zones)
    print("LOADED: functional zones", zones.featureCount())
else:
    print("ERROR: functional_zones layer unavailable")

grid_path = (
    f"{ROOT}/output/gis_step8_constraints_potential/"
    "constraints_potential_step8.gpkg"
)

grid = QgsVectorLayer(
    f"{grid_path}|layername=constraints_potential",
    "Аналитическая сетка 10 м — Step 8",
    "ogr"
)

if grid.isValid():
    symbol = QgsFillSymbol.createSimple({
        "style": "no",
        "outline_color": "#777777",
        "outline_width": "0.08"
    })
    grid.renderer().setSymbol(symbol)
    project.addMapLayer(grid, False)
    analytics.addLayer(grid)
    print("LOADED: analytical grid", grid.featureCount())

# 3. NDVI
ndvi_group = group("03 — NDVI / РАСТИТЕЛЬНОСТЬ")

raster_path = (
    f"{ROOT}/output/gis_step6_ndvi/ndvi_sentinel2_10m.tif"
)

raster = QgsRasterLayer(raster_path, "NDVI Sentinel-2 — 17.07.2026")

if raster.isValid():
    shader = QgsRasterShader()
    ramp = QgsColorRampShader()
    ramp.setColorRampType(QgsColorRampShader.Interpolated)
    ramp.setColorRampItemList([
        QgsColorRampShader.ColorRampItem(-0.1, QColor("#8B6B9A"), "Вода / отрицательные"),
        QgsColorRampShader.ColorRampItem(0.0, QColor("#D8D2C7"), "Очень низкий"),
        QgsColorRampShader.ColorRampItem(0.2, QColor("#E8D99B"), "Низкий"),
        QgsColorRampShader.ColorRampItem(0.4, QColor("#A9C6A0"), "Умеренный"),
        QgsColorRampShader.ColorRampItem(0.6, QColor("#477A50"), "Высокий"),
        QgsColorRampShader.ColorRampItem(0.8, QColor("#174D36"), "Очень высокий")
    ])
    shader.setRasterShaderFunction(ramp)

    renderer = QgsSingleBandPseudoColorRenderer(
        raster.dataProvider(), 1, shader
    )
    raster.setRenderer(renderer)
    project.addMapLayer(raster, False)
    ndvi_group.addLayer(raster)
    print("LOADED: NDVI raster")

# 4. BASEMAP
basemap_group = group("04 — ПОДЛОЖКА")

uri = (
    "type=xyz&"
    "url=https://server.arcgisonline.com/ArcGIS/rest/services/"
    "World_Imagery/MapServer/tile/{z}/{y}/{x}&"
    "zmax=19&zmin=0"
)

satellite = QgsRasterLayer(uri, "ESRI World Imagery", "wms")

if satellite.isValid():
    project.addMapLayer(satellite, False)
    basemap_group.addLayer(satellite)
    print("LOADED: satellite basemap")
else:
    print("WARNING: satellite basemap unavailable")

# Layer visibility
for child in root.children():
    child.setItemVisibilityChecked(
        child.name() == "01 — ОПОРНЫЙ ПЛАН"
        or child.name() == "04 — ПОДЛОЖКА"
    )

# Make sure base layers are above basemap
root.setHasCustomLayerOrder(True)
root.setCustomLayerOrder([
    layer for layer in project.mapLayers().values()
])

# Project extent
if boundary and boundary.isValid():
    extent = boundary.extent()
    extent.scale(1.12)
    project.viewSettings().setDefaultViewExtent(
        QgsReferencedRectangle(extent, crs)
    )

project.setFileName(
    os.path.join(OUT, "Lyublino_GIS_Visualization.qgz")
)

ok = project.write()
print("\nPROJECT SAVED:", ok)
print("PROJECT:", project.fileName())
print("OUTPUT:", OUT)
