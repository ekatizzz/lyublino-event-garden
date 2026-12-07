#!/usr/bin/env python3
"""Download filtered Moscow cultural-heritage boundary candidates for Lyublino.
Uses the indexed ObjectNameOnDoc field to avoid downloading the entire table.
Candidates are NOT automatically asserted to be the 41-ha regional estate boundary.
"""
from pathlib import Path
import json, sys, time
import requests
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'output' / 'boundary_candidates'
OUT.mkdir(parents=True, exist_ok=True)
BASE = 'https://api.crftr.net/open/rawapi/v3/datamos/cultureboundary'
QUERIES = ['Усадьба Люблино', 'Люблино', 'Люблинская усадьба']

session = requests.Session()
session.headers.update({'User-Agent': 'Mozilla/5.0 (compatible; LyublinoGIS academic project)', 'Accept': 'application/json'})
all_items = {}
errors = []

for term in QUERIES:
    where = json.dumps({'ObjectNameOnDoc': term}, ensure_ascii=False, separators=(',', ':'))
    params = {'where': where}
    print(f'\nSearching indexed field ObjectNameOnDoc: {term!r}')
    success = False
    for attempt in range(1, 4):
        try:
            response = session.get(BASE, params=params, timeout=(20, 120))
            print(f'  HTTP {response.status_code}; attempt {attempt}/3')
            response.raise_for_status()
            payload = response.json()
            items = payload.get('_items', []) if isinstance(payload, dict) else payload
            if not isinstance(items, list):
                raise ValueError('Unexpected API response: _items is not a list')
            print(f'  Records returned: {len(items)}')
            for item in items:
                key = str(item.get('global_id') or item.get('globalId') or json.dumps(item, ensure_ascii=False, sort_keys=True))
                all_items[key] = item
            success = True
            break
        except Exception as exc:
            msg = f'{term} attempt {attempt}: {type(exc).__name__}: {exc}'
            print(' ', msg)
            errors.append(msg)
            if attempt < 3:
                time.sleep(3 * attempt)
    if not success:
        print('  This query did not complete; continuing with the next term.')

items = list(all_items.values())
(OUT / 'candidates_raw.json').write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding='utf-8')
(OUT / 'download_log.txt').write_text('\n'.join(errors) if errors else 'All filtered queries completed without request errors.', encoding='utf-8')

rows, features = [], []
for i, item in enumerate(items):
    name = item.get('ObjectNameOnDoc') or item.get('ObjectName') or item.get('Name') or ''
    geom = item.get('geoData') or item.get('geometry') or item.get('geo_data')
    rows.append({
        'candidate_id': i,
        'global_id': item.get('global_id', item.get('globalId', '')),
        'ObjectNameOnDoc': name,
        'geometry_present': isinstance(geom, dict) and bool(geom.get('coordinates')),
        'geometry_type': geom.get('type', '') if isinstance(geom, dict) else '',
        'properties_json': json.dumps({k:v for k,v in item.items() if k not in ('geoData','geometry','geo_data')}, ensure_ascii=False)
    })
    if isinstance(geom, dict) and geom.get('type') and geom.get('coordinates'):
        props = {k:v for k,v in item.items() if k not in ('geoData','geometry','geo_data')}
        props['candidate_id'] = i
        features.append({'type':'Feature','geometry':geom,'properties':props})

pd.DataFrame(rows).to_csv(OUT / 'candidate_list.csv', index=False, encoding='utf-8-sig')
if features:
    fc = {'type':'FeatureCollection','name':'Moscow heritage boundary candidates for Lyublino','features':features}
    (OUT / 'boundary_candidates.geojson').write_text(json.dumps(fc, ensure_ascii=False), encoding='utf-8')

print('\n=== RESULT ===')
print('Unique candidate records:', len(items))
print('Records with GeoJSON-like geometry:', len(features))
print('Output folder:', OUT)
if items:
    print('Open candidate_list.csv and boundary_candidates.geojson in QGIS; verify the exact object name and area before selecting.')
else:
    print('No candidate records retrieved. See download_log.txt; do not use the provisional square as the estate boundary.')
if errors:
    print('Some requests failed; details are in download_log.txt.')
