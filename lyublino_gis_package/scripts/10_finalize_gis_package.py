#!/usr/bin/env python3
"""Step 10: consolidate GIS deliverables into a final report-ready folder."""
from pathlib import Path
import json, shutil, csv
import pandas as pd

ROOT=Path(__file__).resolve().parent
if (ROOT/'output').exists(): BASE=ROOT
else: BASE=ROOT.parent
OUT=BASE/'output'/'gis_step10_final'
MAPS=OUT/'maps'; MAPS.mkdir(parents=True,exist_ok=True)
steps={
 'step5': BASE/'output'/'gis_step5',
 'step6_ndvi': BASE/'output'/'gis_step6_ndvi',
 'step7_integrated': BASE/'output'/'gis_step7_integrated',
 'step8_constraints': BASE/'output'/'gis_step8_constraints_potential',
 'step9_zoning': BASE/'output'/'gis_step9_functional_zoning',
}
# Copy existing map images into a consistently named final map folder.
patterns={
 'step5': ['*.png'],
 'step6_ndvi': ['ndvi_map.png'],
 'step7_integrated': ['ndvi_by_grid.png','ndvi_valid_coverage.png'],
 'step8_constraints': ['*.png'],
 'step9_zoning': ['functional_zoning_step9.png'],
}
map_index=[]
for step, folder in steps.items():
    if not folder.exists():
        print('WARNING missing folder:',folder); continue
    for pat in patterns.get(step,[]):
        for src in folder.glob(pat):
            if src.is_file():
                dest=MAPS/f'{step}_{src.name}'
                shutil.copy2(src,dest)
                map_index.append({'step':step,'filename':dest.name,'source':str(src)})
# Copy key spatial datasets and tables into final deliverables (preserve originals).
files_to_copy=[
 ('step7_integrated','potential_grid_ndvi_integrated.gpkg'),
 ('step8_constraints','constraints_potential_step8.gpkg'),
 ('step9_zoning','functional_zoning_step9.gpkg'),
 ('step9_zoning','zoning_area_summary.csv'),
 ('step9_zoning','zoning_cell_attributes.csv'),
]
copy_index=[]
for step,name in files_to_copy:
    src=steps[step]/name
    if src.exists():
        dest=OUT/name
        shutil.copy2(src,dest); copy_index.append({'filename':name,'source':str(src)})
# Compile summaries that exist into one overview JSON.
summary_files=[('step5',steps['step5']/'analysis_summary.json'),('step6_ndvi',steps['step6_ndvi']/'ndvi_summary.json'),('step7_integrated',steps['step7_integrated']/'step7_summary.json'),('step8_constraints',steps['step8_constraints']/'step8_summary.json'),('step9_zoning',steps['step9_zoning']/'step9_summary.json')]
compiled={}
for key,p in summary_files:
    if p.exists():
        try: compiled[key]=json.loads(p.read_text(encoding='utf-8'))
        except Exception as e: compiled[key]={'read_error':str(e),'path':str(p)}
manifest={'project':'Lyublino — GIS analytical package','study_boundary':'Accepted provisional working boundary; not an official heritage contour','study_area_ha':41.0,'grid_resolution_m':10,'maps':map_index,'copied_datasets':copy_index,'summaries':compiled,'caveats':['Functional zoning is preliminary and automated; it is not an approved design plan.','Working boundary is provisional, approximately 41 ha, and must not be presented as the official heritage boundary.','Railway buffer was not validated in Step 8 due to lack of verified railway geometry in the loaded supporting layers.','Sentinel-2 NDVI is a spectral vegetation indicator, not a direct tree health or species inventory.','Event locations require site verification for heritage restrictions, tree canopy, access, surfaces, emergency logistics, sound and visitor capacity.']}
(OUT/'final_gis_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
# Write compact map index table.
pd.DataFrame(map_index).to_csv(OUT/'final_map_index.csv',index=False)
print('STEP 10 COMPLETE')
print('Final folder:',OUT)
print('Maps copied:',len(map_index))
print('Datasets/tables copied:',len(copy_index))
print('Files: maps/, final_gis_manifest.json, final_map_index.csv, copied GeoPackages/CSVs')
