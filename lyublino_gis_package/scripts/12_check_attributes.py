from qgis.core import QgsProject

project = QgsProject.instance()

for name in [
    "vegetation_polygon",
    "buildings_polygon",
    "water_polygon",
    "paths_polygon"
]:
    layers = [
        l for l in project.mapLayers().values()
        if name in l.source()
    ]

    for layer in layers:
        print("\n---", name, "---")
        print("Features:", layer.featureCount())
        print("Fields:", [f.name() for f in layer.fields()])

        for feature in layer.getFeatures():
            attrs = feature.attributes()
            print(dict(zip(
                [f.name() for f in layer.fields()],
                attrs
            )))
