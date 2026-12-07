# -*- coding: utf-8 -*-
"""
Professional map atlas for the Lyublino estate GIS study.
Run from the QGIS Python Console after opening Lyublino_GIS_Visualization.qgz.
Outputs: output/professional_atlas/*.pdf and *.png, plus an updated QGIS project.
The current working boundary is used unchanged.
"""

import os
import math
from qgis.core import (
    QgsProject, QgsPrintLayout, QgsLayoutItemMap, QgsLayoutItemLabel,
    QgsLayoutItemShape, QgsLayoutItemScaleBar, QgsLayoutPoint,
    QgsLayoutSize, QgsFillSymbol, QgsLineSymbol, QgsMarkerSymbol,
    QgsSingleSymbolRenderer, QgsCategorizedSymbolRenderer, QgsRendererCategory,
    QgsGraduatedSymbolRenderer, QgsRendererRange, QgsRasterLayer,
    QgsLayoutExporter, QgsUnitTypes, QgsLayoutItemLegend,
    QgsLayoutItemPage, QgsLayoutMeasurement
)
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor, QFont
from qgis.PyQt.QtCore import QVariant

project = QgsProject.instance()
root = os.path.expanduser("~/Downloads/lyublino_gis_package")
out_dir = os.path.join(root, "output", "professional_atlas")
os.makedirs(out_dir, exist_ok=True)

# ---------- Helpers ----------
def find_layer(*needles):
    for layer in project.mapLayers().values():
        name = layer.name().lower()
        if all(n.lower() in name for n in needles) and layer.isValid():
            return layer
    return None

def required(label, *needles):
    layer = find_layer(*needles)
    if layer is None:
        raise RuntimeError("Не найден слой: " + label + " (поиск: " + ", ".join(needles) + ")")
    return layer

boundary = required("Рабочая граница территории", "рабочая граница")
buildings = required("Здания и сооружения", "здания")
paths = required("Существующие дорожки", "дорожки")
water = required("Люблинский пруд", "люблинский пруд")
vegetation = required("Растительность OSM", "растительность")
poi = required("Точки интереса", "точки интереса")
zones = required("Предварительное функциональное зонирование", "функциональное зонирование")
grid = required("Аналитическая сетка Step 8", "аналитическая сетка", "step 8")
ndvi = required("NDVI raster", "ndvi")
elevation = required("DEM elevation", "высоты")
slope = required("Slope raster", "уклоны")
aspect = required("Aspect raster", "экспозиция")

if boundary.featureCount() == 0:
    raise RuntimeError("Рабочая граница не содержит объектов.")

extent = boundary.extent()
if extent.isEmpty():
    raise RuntimeError("Не удалось определить extent рабочей границы.")

# A muted, print-friendly palette
INK = "#263238"
MUTED = "#65737E"
PAPER = "#FAFAF7"
LINE = "#D9DEE1"
GREEN_DARK = "#315C4B"
GREEN = "#6F9B78"
GREEN_LIGHT = "#C8D9C3"
GOLD = "#D6AE62"
PLUM = "#80536F"
BLUE = "#6D9FB5"
WATER = "#9FC7D8"
RED = "#B86C62"
GREY = "#AAB2B8"
WHITE = "#FFFFFF"

# Clone layers to give each map its own renderer without damaging the source layers.
style_group_name = "АТЛАС — тематические стили"
root_node = project.layerTreeRoot()
style_group = root_node.findGroup(style_group_name)
if style_group is None:
    style_group = root_node.addGroup(style_group_name)
style_group.setItemVisibilityChecked(False)

def clone_layer(source, name):
    clone = source.clone()
    clone.setName(name)
    project.addMapLayer(clone, False)
    style_group.addLayer(clone)
    clone.setOpacity(1.0)
    return clone

def fill_symbol(color, outline="#FFFFFF", width="0.12", opacity="1"):
    return QgsFillSymbol.createSimple({
        "color": color,
        "outline_color": outline,
        "outline_width": width,
        "outline_width_unit": "MM",
        "style": "solid",
        "joinstyle": "round",
        "opacity": opacity
    })

def line_symbol(color, width="0.45", style="solid"):
    return QgsLineSymbol.createSimple({
        "line_color": color,
        "line_width": width,
        "line_width_unit": "MM",
        "line_style": style,
        "capstyle": "round",
        "joinstyle": "round"
    })

def point_symbol(color, size="1.5"):
    return QgsMarkerSymbol.createSimple({
        "name": "circle",
        "color": color,
        "outline_color": WHITE,
        "outline_width": "0.22",
        "size": size,
        "size_unit": "MM"
    })

def style_single(source, name, symbol):
    lyr = clone_layer(source, name)
    lyr.setRenderer(QgsSingleSymbolRenderer(symbol))
    return lyr

def style_categorized(source, name, field, color_map, geometry="polygon"):
    lyr = clone_layer(source, name)
    categories = []
    for value, color in color_map.items():
        if geometry == "line":
            sym = line_symbol(color, "0.7")
        elif geometry == "point":
            sym = point_symbol(color, "1.8")
        else:
            sym = fill_symbol(color, WHITE, "0.12")
        categories.append(QgsRendererCategory(value, sym, str(value)))
    lyr.setRenderer(QgsCategorizedSymbolRenderer(field, categories))
    return lyr

def style_graduated(source, name, field, ranges, geometry="polygon"):
    lyr = clone_layer(source, name)
    renderer_ranges = []
    for lower, upper, label, color in ranges:
        if geometry == "line":
            sym = line_symbol(color, "0.7")
        else:
            sym = fill_symbol(color, WHITE, "0.08")
        renderer_ranges.append(QgsRendererRange(lower, upper, sym, label))
    lyr.setRenderer(QgsGraduatedSymbolRenderer(field, renderer_ranges))
    return lyr

def raster_pseudocolor(source, name, stops):
    lyr = clone_layer(source, name)
    shader = QgsColorRampShader()
    shader.setColorRampType(QgsColorRampShader.Interpolated)
    items = []
    for value, color, label in stops:
        items.append(QgsColorRampShader.ColorRampItem(value, QColor(color), label))
    shader.setColorRampItemList(items)
    raster_shader = QgsRasterShader()
    raster_shader.setRasterShaderFunction(shader)
    renderer = QgsSingleBandPseudoColorRenderer(lyr.dataProvider(), 1, raster_shader)
    lyr.setRenderer(renderer)
    return lyr

# Imports for raster styling are kept here to provide a clear error if QGIS API differs.
from qgis.core import QgsColorRampShader, QgsRasterShader, QgsSingleBandPseudoColorRenderer

# Shared base styles
bnd = style_single(boundary, "Атлас / граница исследования",
                   QgsFillSymbol.createSimple({
                       "style": "no",
                       "outline_color": INK,
                       "outline_width": "0.65",
                       "outline_width_unit": "MM",
                       "joinstyle": "round"
                   }))
bld = style_single(buildings, "Атлас / существующая застройка",
                   fill_symbol("#D8D5D0", "#777E82", "0.18"))
pth = style_single(paths, "Атлас / существующие дорожки",
                   line_symbol("#F2D28A", "0.55"))
wtr = style_single(water, "Атлас / водоём",
                   fill_symbol(WATER, "#5C91A7", "0.25"))
veg = style_single(vegetation, "Атлас / объекты зелёных территорий",
                   fill_symbol("#8EAD83", "#55745A", "0.18", "0.72"))
poi_lyr = style_single(poi, "Атлас / точки интереса",
                       point_symbol(PLUM, "1.75"))

# Thematic layers
ndvi_lyr = raster_pseudocolor(
    ndvi, "Атлас / NDVI",
    [(-0.05, "#D9C7B8", "Низкие значения"),
     (0.15, "#E8DDAA", "Низкие"),
     (0.35, "#B9CC91", "Средние"),
     (0.55, "#6F9B67", "Высокие"),
     (0.75, "#315C4B", "Очень высокие")]
)
elev_lyr = raster_pseudocolor(
    elevation, "Атлас / высоты",
    [(120, "#E9E1D2", "Низкие отметки"),
     (130, "#C9C5A8", "130 м"),
     (140, "#A6B99A", "140 м"),
     (150, "#668A73", "Высокие отметки")]
)
slope_lyr = raster_pseudocolor(
    slope, "Атлас / уклоны",
    [(0, "#E8E4D7", "0°"),
     (2, "#C9D8BE", "0–2°"),
     (5, "#E6D69D", "2–5°"),
     (8, "#D8A36F", "5–8°"),
     (15, "#B86C62", "Более 8°")]
)
slope_lyr.setOpacity(0.68)
aspect_lyr = raster_pseudocolor(
    aspect, "Атлас / экспозиция",
    [(0, "#E0C8A8", "Север"),
     (90, "#AFC7D2", "Восток"),
     (180, "#D7B5A5", "Юг"),
     (270, "#AFC39D", "Запад"),
     (360, "#E0C8A8", "Север")]
)

zone_colors = {
    "Built / hard constraint": "#777E82",
    "Quiet recreation": "#83A98A",
    "General park landscape": "#B9C9A6",
    "Potential event space (verify on site)": "#D6AE62",
    "Landscape conservation priority": "#557B68",
    "Path / circulation influence": "#86B5C8"
}
zone_lyr = style_categorized(zones, "Атлас / функциональные зоны",
                             "functional_zone", zone_colors)
zone_lyr.setOpacity(0.84)

event_lyr = style_categorized(
    grid, "Атлас / событийный потенциал", "event_class",
    {"High": "#D6AE62", "Medium": "#E8DDBB", "Low": "#C7CDD0"},
    "polygon"
)
quiet_lyr = style_categorized(
    grid, "Атлас / потенциал тихого отдыха", "quiet_class",
    {"High": "#5F8A70", "Medium": "#B6C9A9", "Low": "#D9D5C9"},
    "polygon"
)
constraint_lyr = style_categorized(
    grid, "Атлас / предварительный индикатор ограничений",
    "hard_exclusion_proxy",
    {True: "#B86C62", False: "#DDE5DA"},
    "polygon"
)
constraint_lyr.setOpacity(0.66)
access_lyr = style_graduated(
    grid, "Атлас / расстояние до дорожек", "dist_paths_m",
    [(0, 10, "0–10 м", "#3F765F"),
     (10, 20, "10–20 м", "#8FB18A"),
     (20, 35, "20–35 м", "#D7C98F"),
     (35, 1000, "Более 35 м", "#C88970")]
)

# ---------- Layout design ----------
def add_label(layout, text, x, y, w, h, size=9, color=INK,
              bold=False, align=Qt.AlignLeft, family="Arial"):
    item = QgsLayoutItemLabel(layout)
    item.setText(text)
    font = QFont(family, size)
    font.setBold(bold)
    item.setFont(font)
    item.setFontColor(QColor(color))
    item.setHAlign(align)
    item.setVAlign(Qt.AlignVCenter)
    item.setMargin(0)
    layout.addLayoutItem(item)
    item.attemptMove(QgsLayoutPoint(x, y))
    item.attemptResize(QgsLayoutSize(w, h))
    return item

def add_rect(layout, x, y, w, h, color, outline=None, radius=False):
    item = QgsLayoutItemShape(layout)
    item.setShapeType(QgsLayoutItemShape.Rectangle)
    item.setSymbol(fill_symbol(color, outline or color, "0.12"))
    layout.addLayoutItem(item)
    item.attemptMove(QgsLayoutPoint(x, y))
    item.attemptResize(QgsLayoutSize(w, h))
    return item

def add_swatch_row(layout, x, y, color, text, width=100):
    add_rect(layout, x, y + 1.4, 5, 4, color, color)
    add_label(layout, text, x + 8, y, width - 8, 7, 8, INK)

def fit_extent(target, aspect):
    # Keep the whole working boundary visible and add a restrained margin.
    cx = target.center().x()
    cy = target.center().y()
    w = target.width() * 1.18
    h = target.height() * 1.18
    if w / h < aspect:
        w = h * aspect
    else:
        h = w / aspect
    from qgis.core import QgsRectangle
    return QgsRectangle(cx - w/2, cy - h/2, cx + w/2, cy + h/2)

def add_scale(layout, map_item, x, y):
    bar = QgsLayoutItemScaleBar(layout)
    bar.setStyle("Single Box")
    bar.setLinkedMap(map_item)
    bar.setUnits(QgsUnitTypes.DistanceMeters)
    bar.setUnitsPerSegment(50)
    bar.setNumberOfSegments(2)
    bar.setNumberOfSegmentsLeft(0)
    bar.setUnitLabel("м")
    bar.setFont(QFont("Arial", 7))
    bar.setHeight(1.6)
    bar.setLineWidth(0.18)
    bar.setFillColor(QColor(INK))
    bar.setFillColor2(QColor(WHITE))
    bar.setLineColor(QColor(INK))
    layout.addLayoutItem(bar)
    bar.attemptMove(QgsLayoutPoint(x, y))
    return bar

def make_layout(layout_name, title, subtitle, layers, legend_rows,
                side_title, side_lines, note, source_line,
                stats=None):
    layout = QgsPrintLayout(project)
    layout.initializeDefaults()
    layout.setName(layout_name)
    page = layout.pageCollection().pages()[0]
    page.setPageSize("A3", QgsLayoutItemPage.Landscape)

    # Paper background and editorial header
    add_rect(layout, 0, 0, 420, 297, PAPER, PAPER)
    add_rect(layout, 0, 0, 420, 2.2, GREEN_DARK, GREEN_DARK)
    add_label(layout, "УСАДЬБА ЛЮБЛИНО  /  GIS-ИССЛЕДОВАНИЕ", 14, 8, 250, 7, 8, MUTED, True)
    add_label(layout, title, 14, 17, 390, 13, 19, INK, True)
    add_label(layout, subtitle, 14, 31, 390, 7, 8, MUTED)
    add_rect(layout, 14, 42, 392, 0.35, LINE, LINE)

    # Main map frame
    map_item = QgsLayoutItemMap(layout)
    map_item.setId(layout_name + "_map")
    layout.addLayoutItem(map_item)
    map_item.attemptMove(QgsLayoutPoint(14, 49))
    map_item.attemptResize(QgsLayoutSize(270, 218))
    map_item.setLayers(layers)
    map_item.setKeepLayerSet(True)
    map_item.setBackgroundColor(QColor("#F0F1EC"))
    map_item.setBackgroundEnabled(True)
    map_item.setFrameEnabled(True)
    map_item.setFrameStrokeColor(QColor("#AEB7B9"))
    map_item.setFrameStrokeWidth(QgsLayoutMeasurement(0.28))
    map_item.zoomToExtent(fit_extent(extent, 270/218))

    # North marker and scale
    add_label(layout, "N", 270, 54, 8, 6, 8, INK, True, Qt.AlignCenter)
    add_label(layout, "↑", 270, 59, 8, 10, 14, INK, True, Qt.AlignCenter)
    add_scale(layout, map_item, 22, 256)

    # Right information panel
    add_rect(layout, 294, 49, 112, 218, WHITE, LINE)
    add_label(layout, side_title, 302, 57, 96, 10, 11, GREEN_DARK, True)
    y = 71
    for line in side_lines:
        if line == "":
            y += 2
            continue
        if line.startswith("##"):
            add_label(layout, line[2:].strip().upper(), 302, y, 96, 6, 6, MUTED, True)
            y += 6.5
        else:
            add_label(layout, line, 302, y, 96, 6, 7, INK)
            y += 6.5

    if legend_rows:
        y += 2
        add_rect(layout, 302, y, 96, 0.3, LINE, LINE)
        y += 4
        add_label(layout, "УСЛОВНЫЕ ОБОЗНАЧЕНИЯ", 302, y, 96, 6, 6, MUTED, True)
        y += 7
        for color, label in legend_rows:
            add_swatch_row(layout, 302, y, color, label, 96)
            y += 6

    # Footer
    add_rect(layout, 14, 275, 392, 0.3, LINE, LINE)
    add_label(layout, note, 14, 279, 250, 7, 7, MUTED)
    add_label(layout, source_line, 14, 287, 360, 6, 6, MUTED)
    add_label(layout, "ЛЮБЛИНО  •  2026", 350, 279, 56, 7, 7, GREEN_DARK, True, Qt.AlignRight)

    project.layoutManager().addLayout(layout)
    return layout

# Layer order in the layout is explicit. QGIS renders the first layer at the top.
base_overview = [poi_lyr, pth, bld, wtr, veg, bnd]
layout_specs = []

layout_specs.append(make_layout(
    "01_Обзор_территории",
    "Пространственная структура территории",
    "Рабочая граница исследования, существующая застройка, дорожная сеть, водоём и учтённые зелёные объекты",
    base_overview,
    [(PLUM, "Точки интереса"), ("#D8D5D0", "Существующие здания"),
     ("#F2D28A", "Дорожки"), (WATER, "Люблинский пруд"),
     ("#8EAD83", "Зелёные объекты OSM"), (INK, "Рабочая граница")],
    "СОСТАВ ТЕРРИТОРИИ",
    ["## Основные элементы",
     "Историческая застройка и",
     "объекты парковой инфраструктуры",
     "",
     "Существующие пешеходные связи",
     "и точки притяжения",
     "",
     "Люблинский пруд как важный",
     "ландшафтный элемент",
     "",
     "## Примечание",
     "Граница сохранена без изменений",
     "и используется как рабочий",
     "контур GIS-исследования."],
    "Схема фиксирует существующую пространственную структуру без проектных преобразований.",
    "Источники: OSM / обработка проекта; система координат векторных данных EPSG:32637."
))

layout_specs.append(make_layout(
    "02_Рельеф_и_уклоны",
    "Рельеф и морфология поверхности",
    "Цифровая модель поверхности Copernicus DEM GLO-30; производные уклонов и экспозиции",
    [slope_lyr, elev_lyr, bnd],
    [("#E8E4D7", "0–2° — слабые уклоны"),
     ("#C9D8BE", "2–5° — умеренные"),
     ("#E6D69D", "5–8° — выраженные"),
     (RED, "Более 8° — крутые участки")],
    "ХАРАКТЕРИСТИКА РЕЛЬЕФА",
    ["## Высотные отметки",
     "125,0–149,7 м",
     "Средняя высота: 135,5 м",
     "",
     "## Уклоны",
     "Средний уклон: 5,15°",
     "Максимальный: 14,54°",
     "",
     "## Проектное значение",
     "Учитывать уклоны при выборе",
     "трасс доступных маршрутов,",
     "площадок отдыха и событийных",
     "пространств.",
     "",
     "## Ограничение данных",
     "DEM GLO-30 — модель с шагом",
     "около 30 м; не предназначена",
     "для микрорельефа."],
    "Рельефные показатели используются для предварительной оценки пространственной пригодности.",
    "Источник: Copernicus DEM GLO-30; расчёт уклонов в QGIS; EPSG:32637."
))

layout_specs.append(make_layout(
    "03_Растительность_NDVI",
    "Растительность и спектральная активность",
    "NDVI Sentinel-2 и учтённые OSM зелёные объекты; показатели отражают разные аспекты растительного покрова",
    [poi_lyr, pth, bld, wtr, ndvi_lyr, bnd],
    [("#D9C7B8", "Низкие / отрицательные значения"),
     ("#E8DDAA", "Низкие значения"),
     ("#B9CC91", "Средние значения"),
     ("#6F9B67", "Высокие значения"),
     (GREEN_DARK, "Очень высокие значения")],
    "ПОКАЗАТЕЛИ",
    ["## NDVI",
     "Среднее: 0,374",
     "Медиана: 0,452",
     "Диапазон: −0,012…0,664",
     "",
     "## Учтённые зелёные объекты",
     "OSM-полигоны natural=wood",
     "и leisure=park",
     "",
     "## Интерпретация",
     "NDVI показывает спектральную",
     "активность растительности,",
     "но не заменяет дендрологическую",
     "инвентаризацию и оценку",
     "экологической ценности."],
    "Парк и лесные полигоны OSM не равны фактической площади древесного полога.",
    "Источники: Sentinel-2 NDVI (дата снимка требует проверки метаданных); OSM; обработка проекта."
))

layout_specs.append(make_layout(
    "04_Доступность",
    "Доступность и пешеходная структура",
    "Расстояние от ячеек аналитической сетки до существующих дорожек; точки интереса и объекты инфраструктуры",
    [poi_lyr, pth, bld, wtr, access_lyr, bnd],
    [("#3F765F", "0–10 м до дорожки"),
     ("#8FB18A", "10–20 м"),
     ("#D7C98F", "20–35 м"),
     ("#C88970", "Более 35 м")],
    "ПЕШЕХОДНАЯ ДОСТУПНОСТЬ",
    ["## Расстояние до дорожек",
     "Среднее: 22,06 м",
     "Медиана: 15,93 м",
     "Максимум: 99,56 м",
     "",
     "## До точек интереса",
     "Среднее: 110,07 м",
     "Медиана: 83,21 м",
     "",
     "## Проектное значение",
     "Выявлять участки с дефицитом",
     "близких пешеходных связей и",
     "проверять возможность включения",
     "в маршруты без избыточного",
     "вмешательства в ландшафт."],
    "Показатель отражает евклидово расстояние до ближайшей дорожки, а не сетевое время ходьбы.",
    "Источник: OSM / аналитическая сетка 10 м / расчёты Step 8; EPSG:32637."
))

layout_specs.append(make_layout(
    "05_Ограничения_и_чувствительность",
    "Ограничения и ландшафтная чувствительность",
    "Предварительный индикатор hard_exclusion_proxy; сопоставление с существующей застройкой, водой и природными зонами",
    [poi_lyr, pth, bld, wtr, veg, constraint_lyr, bnd],
    [(RED, "Предварительный индикатор ограничения"),
     ("#DDE5DA", "Без срабатывания индикатора"),
     ("#D8D5D0", "Существующая застройка"),
     (WATER, "Водоём"),
     ("#8EAD83", "Зелёные объекты OSM")],
    "ЧУВСТВИТЕЛЬНЫЕ УЧАСТКИ",
    ["## Индикатор",
     "27,83% ячеек имеют",
     "hard_exclusion_proxy=True",
     "",
     "## Важно",
     "Это расчётный proxy-показатель,",
     "а не юридически установленная",
     "охранная или запретная зона.",
     "",
     "## Требует проверки",
     "Границы объектов культурного",
     "наследия, режимы охраны,",
     "инженерные сети, состояние",
     "насаждений и фактические",
     "условия эксплуатации."],
    "Карта показывает аналитическую чувствительность, а не заменяет официальные материалы охраны наследия.",
    "Источник: Step 8 аналитическая сетка; OSM; рабочие данные проекта."
))

layout_specs.append(make_layout(
    "06_Итоговый_проектный_потенциал",
    "Итоговая карта проектного потенциала",
    "Функциональные зоны, сформированные по совокупности показателей доступности, застройки, NDVI и ландшафтной чувствительности",
    [poi_lyr, pth, bld, wtr, zone_lyr, bnd],
    [(zone_colors["Landscape conservation priority"], "Приоритет сохранения ландшафта"),
     (zone_colors["Quiet recreation"], "Тихая рекреация"),
     (zone_colors["General park landscape"], "Парковый ландшафт"),
     (zone_colors["Potential event space (verify on site)"], "Потенциальная событийная зона"),
     (zone_colors["Path / circulation influence"], "Влияние путей движения"),
     (zone_colors["Built / hard constraint"], "Застройка / жёсткое ограничение")],
    "ПРОЕКТНЫЕ ПРИОРИТЕТЫ",
    ["## Событийный потенциал",
     "Высокий: 12,29%",
     "Средний: 26,73%",
     "Низкий: 60,90%",
     "",
     "## Тихий отдых / природа",
     "Высокий: 58,07%",
     "Средний: 18,63%",
     "Низкий: 23,20%",
     "",
     "## Принцип развития",
     "Концентрировать событийные",
     "функции в подходящих зонах;",
     "сохранять природные участки;",
     "развивать маршруты бережно.",
     "",
     "## Статус",
     "Автоматизированное зонирование;",
     "требуется полевая и",
     "историко-культурная проверка."],
    "Функциональное зонирование является проектной гипотезой и подлежит проверке на местности.",
    "Основа: Step 8 аналитическая сетка + Step 9 функциональное зонирование; EPSG:32637."
))

# Export all layouts as print-quality PDF and preview PNG.
pdf_settings = QgsLayoutExporter.PdfExportSettings()
pdf_settings.dpi = 300
pdf_settings.forceVectorOutput = True
pdf_settings.rasterizeWholeImage = False

image_settings = QgsLayoutExporter.ImageExportSettings()
image_settings.dpi = 180

for layout in layout_specs:
    safe = layout.name()
    pdf_path = os.path.join(out_dir, safe + ".pdf")
    png_path = os.path.join(out_dir, safe + ".png")

    exporter = QgsLayoutExporter(layout)
    pdf_result = exporter.exportToPdf(pdf_path, pdf_settings)
    png_result = exporter.exportToImage(png_path, image_settings)

    print(layout.name(), "| PDF:", pdf_result, "| PNG:", png_result)

# Create a combined multi-page atlas PDF by exporting layouts one by one is not
# portable across all QGIS versions; individual print-ready PDFs are authoritative.
project_path = os.path.join(root, "output", "gis_visualization", "Lyublino_GIS_Visualization.qgz")
project.setFileName(project_path)
saved = project.write()

print("\nATLAS COMPLETE")
print("Output folder:", out_dir)
print("Project saved:", saved, project_path)
print("Layouts created:", len(layout_specs))
