from qgis.core import *
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor, QFont
import os

ROOT = os.path.expanduser("~/Downloads/lyublino_gis_package")
PROJECT_PATH = ROOT + "/output/gis_visualization/Lyublino_GIS_Visualization.qgz"
OUT = ROOT + "/output/final_maps"
PNG = OUT + "/PNG"

os.makedirs(PNG, exist_ok=True)

project = QgsProject.instance()

if not project.read(PROJECT_PATH):
    raise Exception("Не удалось открыть сохранённый проект: " + PROJECT_PATH)

print("PROJECT OPENED:", project.title())

# Получаем слои по названиям из существующего проекта
def layer(name):
    found = project.mapLayersByName(name)
    if not found:
        print("WARNING: layer not found:", name)
        return None
    return found[0]

boundary = layer("Рабочая граница территории")
buildings = layer("Здания и сооружения")
paths = layer("Существующие дорожки")
water = layer("Люблинский пруд")
vegetation = layer("Растительность OSM")
poi = layer("Точки интереса")
zones = layer("Предварительное функциональное зонирование")
grid = layer("Аналитическая сетка 10 м — Step 8")
ndvi = layer("NDVI Sentinel-2 — 17.07.2026")
satellite = layer("ESRI World Imagery")

if boundary is None:
    raise Exception("Не найдена рабочая граница территории")

extent = boundary.extent()
extent.scale(1.12)

# Карты: название, подзаголовок, слои, пояснение
maps = [
    (
        "01_Опорный_план",
        "ОПОРНЫЙ ПЛАН ТЕРРИТОРИИ",
        "Существующая пространственная структура усадьбы Люблино",
        [satellite, vegetation, water, buildings, paths, poi, boundary],
        "Здания и сооружения\nСуществующие дорожки\nЛюблинский пруд\nРастительность по данным OSM\nТочки интереса\nРабочая граница исследования"
    ),
    (
        "02_Пространственная_структура",
        "ПРОСТРАНСТВЕННАЯ СТРУКТУРА",
        "Существующие объекты и элементы ландшафта",
        [vegetation, water, buildings, paths, poi, boundary],
        "Здания и сооружения\nДорожная сеть\nВодоём\nРастительность OSM\nТочки интереса\n\nКарта отражает современную структуру.\nИсторические границы и утраченные\nэлементы отдельно не установлены."
    ),
    (
        "03_Анализ_растительности",
        "АНАЛИЗ РАСТИТЕЛЬНОСТИ",
        "Спутниковый индекс NDVI и существующие зелёные массивы",
        [ndvi, vegetation, water, buildings, paths, boundary],
        "NDVI Sentinel-2\nРастительность OSM\nВодоём\nЗдания\nДорожки\n\nNDVI характеризует состояние\nрастительного покрова на дату съёмки,\nно не определяет породы и возраст деревьев."
    ),
    (
        "04_Инфраструктура",
        "ИНФРАСТРУКТУРА И ДОСТУПНОСТЬ",
        "Существующие здания, дорожки и точки интереса",
        [vegetation, water, buildings, paths, poi, boundary],
        "Здания и сооружения\nСуществующие дорожки\nТочки интереса\nВодоём\nРастительность OSM\n\nСхема показывает расположение объектов,\nно не заменяет полевую оценку доступности."
    ),
    (
        "05_Ограничения_и_потенциал",
        "ОГРАНИЧЕНИЯ И ПОТЕНЦИАЛ",
        "Результаты пространственной аналитики, шаг 8",
        [vegetation, water, buildings, paths, grid, boundary],
        "Аналитическая сетка 10 × 10 м\nЗдания и сооружения\nДорожки\nВодоём\nРастительность OSM\n\nРасчётные показатели являются\nаналитической оценкой и требуют\nпроверки на местности."
    ),
    (
        "06_Функциональное_зонирование",
        "ФУНКЦИОНАЛЬНОЕ ЗОНИРОВАНИЕ",
        "Результат алгоритмической классификации, шаг 9",
        [vegetation, water, buildings, paths, zones, boundary],
        "Предварительные функциональные зоны:\n\nТихая рекреация\nОбщий парковый ландшафт\nПотенциальная событийная зона\nПриоритет сохранения ландшафта\nВлияние путей движения\nЗастройка и жёсткие ограничения\n\nЗонирование требует экспертной проверки."
    )
]

def add_label(layout, text, x, y, w, h, size=10,
              bold=False, color="#493B42", align=Qt.AlignLeft):
    item = QgsLayoutItemLabel(layout)
    item.setText(text)
    font = QFont("Arial", size)
    font.setBold(bold)
    item.setFont(font)
    item.setFontColor(QColor(color))
    item.setHAlign(align)
    item.setVAlign(Qt.AlignVCenter)
    layout.addLayoutItem(item)
    item.attemptMove(QgsLayoutPoint(x, y))
    item.attemptResize(QgsLayoutSize(w, h))
    return item

def make_layout(filename, title, subtitle, layers, notes):
    layout = QgsPrintLayout(project)
    layout.initializeDefaults()
    layout.setName(filename)

    page = layout.pageCollection().pages()[0]
    page.setPageSize(QgsLayoutSize(420, 297))

    # Белый фон листа
    page.setBackgroundColor(QColor("#FFFFFF"))

    add_label(layout, "ЛЮБЛИНСКИЙ СОБЫТИЙНЫЙ САД",
              12, 7, 300, 8, 11, True, "#5C2A45")
    add_label(layout, title,
              12, 17, 320, 12, 18, True, "#493B42")
    add_label(layout, subtitle,
              12, 29, 320, 8, 9, False, "#756A70")

    # Основная карта
    map_item = QgsLayoutItemMap(layout)
    layout.addLayoutItem(map_item)
    map_item.attemptMove(QgsLayoutPoint(12, 43))
    map_item.attemptResize(QgsLayoutSize(320, 235))
    map_item.setCrs(project.crs())
    map_item.setLayers([l for l in layers if l is not None])
    map_item.setKeepLayerSet(True)
    map_item.setKeepLayerStyles(False)
    map_item.zoomToExtent(extent)
    map_item.setFrameEnabled(True)
    map_item.setFrameStrokeColor(QColor("#C9C1C4"))
    map_item.setFrameStrokeWidth(QgsLayoutMeasurement(0.25))

    # Правая информационная колонка
    add_label(layout, "УСЛОВНЫЕ ОБОЗНАЧЕНИЯ",
              340, 46, 68, 12, 10, True, "#5C2A45")
    add_label(layout, notes,
              340, 62, 68, 130, 8, False, "#493B42")

    add_label(layout, "СЕВЕР",
              355, 210, 38, 7, 9, True, "#5C2A45", Qt.AlignCenter)
    add_label(layout, "↑",
              355, 217, 38, 17, 22, True, "#5C2A45", Qt.AlignCenter)

    # Масштабная линейка
    scale = QgsLayoutItemScaleBar(layout)
    scale.setStyle("Single Box")
    scale.setLinkedMap(map_item)
    scale.setUnits(Qgis.DistanceUnit.Meters)
    scale.setUnitsPerSegment(50)
    scale.setNumberOfSegments(2)
    scale.setNumberOfSegmentsLeft(0)
    scale.setUnitLabel("м")
    scale.setFont(QFont("Arial", 8))
    scale.setHeight(2)
    layout.addLayoutItem(scale)
    scale.attemptMove(QgsLayoutPoint(340, 245))

    add_label(layout, "ИСТОЧНИКИ: подготовленные GIS-слои проекта, OSM, Sentinel-2.",
              12, 282, 300, 6, 7, False, "#756A70")
    add_label(layout, "R&K  |  GIS ANALYSIS",
              340, 282, 68, 6, 8, True, "#5C2A45", Qt.AlignRight)

    project.layoutManager().addLayout(layout)

    # Экспорт PDF
    pdf_path = OUT + "/" + filename + ".pdf"
    pdf = QgsLayoutExporter(layout)
    settings = QgsLayoutExporter.PdfExportSettings()
    settings.dpi = 300
    result_pdf = pdf.exportToPdf(pdf_path, settings)

    if result_pdf != QgsLayoutExporter.Success:
        print("PDF EXPORT ERROR:", filename, result_pdf)
    else:
        print("PDF OK:", pdf_path)

    # Экспорт PNG
    png_path = PNG + "/" + filename + ".png"
    image_settings = QgsLayoutExporter.ImageExportSettings()
    image_settings.dpi = 200
    result_png = pdf.exportToImage(png_path, image_settings)

    if result_png != QgsLayoutExporter.Success:
        print("PNG EXPORT ERROR:", filename, result_png)
    else:
        print("PNG OK:", png_path)

    return layout

for data in maps:
    make_layout(*data)

# Сохраняем проект с шестью макетами
project.setFileName(PROJECT_PATH)
saved = project.write()

print("\n===================================")
print("FINAL MAP EXPORT FINISHED")
print("PROJECT SAVED:", saved)
print("PDF FOLDER:", OUT)
print("PNG FOLDER:", PNG)
print("===================================")
