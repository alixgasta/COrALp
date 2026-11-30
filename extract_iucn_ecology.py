import sqlite3, json, sys
import pandas as pd

CACHE = sys.argv[1] if len(sys.argv) > 1 else 'cache_species_corretto_v3.sqlite'
conn = sqlite3.connect(CACHE)
rows = conn.execute(
    "SELECT nome, url, risposta_json, data_utc FROM risposte_api "
    "WHERE fonte = 'iucn' AND url LIKE '%/assessment/%' AND http_status = 200")

ecologia, minacce = [], []
for nome, url, testo, data in rows:
    a = json.loads(testo)
    aid = a.get('assessment_id')
    trend = (a.get('population_trend') or {}).get('description', {}).get('en')
    info = a.get('supplementary_info') or {}
    ecologia.append(dict(nome_interrogato=nome, assessment_id=aid, population_trend=trend,
                         lower_elevation_limit=info.get('lower_elevation_limit'),
                         upper_elevation_limit=info.get('upper_elevation_limit'),
                         data_chiamata_api=(data or '')[:10]))
    for t in a.get('threats') or []:
        minacce.append(dict(assessment_id=aid, code=t.get('code'),
                            threat=(t.get('description') or {}).get('en'), timing=t.get('timing')))

ecologia = pd.DataFrame(ecologia).drop_duplicates()
minacce = pd.DataFrame(minacce).drop_duplicates()
with pd.ExcelWriter('IUCN_ecologia.xlsx') as w:
    ecologia.to_excel(w, sheet_name='IUCN_ecologia', index=False)
    minacce.to_excel(w, sheet_name='IUCN_minacce_timing', index=False)
print(len(ecologia), 'valutazioni;', len(minacce), 'minacce')
