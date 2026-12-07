from qgis.core import QgsProject

project = QgsProject.instance()

for layer in project.mapLayers().values():
    if any(x in layer.source() for x in [
        "constraints_potential_step8",
        "functional_zoning_step9",
        "potential_grid_ndvi_integrated"
    ]):
        print("\n==========", layer.name(), "==========")
        print("Features:", layer.featureCount())
        print("CRS:", layer.crs().authid())
        print("Fields:")
        for field in layer.fields():
            print(" -", field.name(), "|", field.typeName())

        if layer.featureCount():
            feature = next(layer.getFeatures())
            print("Example attributes:")
            print(feature.attributes())
