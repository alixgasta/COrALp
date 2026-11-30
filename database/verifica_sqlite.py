"""
verifica_sqlite.py
Ripete in SQL i controlli del foglio "Controlli" del workbook v9.2 e confronta
il database SQLite con i valori attesi. Uso: python verifica_sqlite.py LatinAlps_v9.2.sqlite
"""
import sys, sqlite3

DB = sys.argv[1] if len(sys.argv) > 1 else 'LatinAlps_v9.2.sqlite'
con = sqlite3.connect(DB)
con.execute('PRAGMA foreign_keys = ON')

CHECKS = [
    ('Record in anagrafica', 'SELECT COUNT(*) FROM taxon', 5457),
    ('Record edibili (is_edible)', 'SELECT SUM(is_edible) FROM v_taxon', 2199),
    ('edible_summary: righe senza row_id', 'SELECT COUNT(*) FROM edible_evidence WHERE row_id IS NULL', 1868),
    ('Evidenze articoli incluse', "SELECT COUNT(*) FROM v_evidence WHERE source LIKE 'Art\\_%' ESCAPE '\\' AND incluso = 1", 587),
    ('Evidenze WCFP', "SELECT COUNT(*) FROM edible_evidence WHERE source = 'WCFP'", 1773),
    ('Evidenze WCFP TOSSICA_DA_VERIFICARE', "SELECT COUNT(*) FROM edible_evidence WHERE nota_wcfp LIKE '%TOSSICA_DA_VERIFICARE%'", 67),
    ('Evidenze WCFP SINONIMO_WCVP', "SELECT COUNT(*) FROM edible_evidence WHERE nota_wcfp LIKE '%SINONIMO_WCVP%'", 5),
    ('Evidenze WCFP senza riga in wcfp_info', "SELECT COUNT(*) FROM edible_evidence e WHERE source='WCFP' AND NOT EXISTS (SELECT 1 FROM wcfp_info w WHERE w.row_id=e.row_id)", 0),
    ('Assessment IUCN da WCFP', "SELECT COUNT(*) FROM iucn_assessment WHERE citation LIKE '%WCFP%'", 270),
    ('IUCN Food - human senza evidenza IUCN', "SELECT COUNT(*) FROM iucn_use_trade u JOIN iucn_use_class c USING(code) WHERE c.description='Food - human' AND NOT EXISTS (SELECT 1 FROM edible_evidence e WHERE e.row_id=u.row_id AND e.source='IUCN')", 0),
    ('Evidenze articoli senza esito WEP', "SELECT COUNT(*) FROM edible_evidence WHERE source LIKE 'Art\\_%' ESCAPE '\\' AND esito_wep IS NULL", 0),
    ('Backbone WCVP ma con WFO_ID', "SELECT COUNT(*) FROM taxon WHERE backbone_scelta='WCVP' AND wfo_id IS NOT NULL", 0),
    ('Backbone WFO ma con WCVP_ID', "SELECT COUNT(*) FROM taxon WHERE backbone_scelta='WFO' AND wcvp_id IS NOT NULL", 0),
    ('Backbone NESSUNA con ID compilati', "SELECT COUNT(*) FROM taxon WHERE backbone_scelta='NESSUNA' AND (wcvp_id IS NOT NULL OR wfo_id IS NOT NULL)", 0),
    ('wcvp_accepted_status non Accepted ma CONFERMATO', "SELECT COUNT(*) FROM taxon WHERE wcvp_accepted_status<>'Accepted' AND esito_riconciliazione='CONFERMATO'", 0),
    ('Record senza provenienza in db_source (informativo)', 'SELECT COUNT(*) FROM taxon t WHERE NOT EXISTS (SELECT 1 FROM taxon_source s WHERE s.row_id=t.row_id)', 9),
    ('Ecologia senza assessment da API', 'SELECT COUNT(*) FROM iucn_ecology WHERE assessment_id IS NULL', 0),
    ('Assessment da API senza ecologia', "SELECT COUNT(DISTINCT row_id) FROM iucn_assessment a WHERE assessment_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM iucn_ecology e WHERE e.row_id=a.row_id)", 0),
    ('Violazioni di chiave esterna', None, 0),
]

ok = True
for label, sql, expected in CHECKS:
    try:
        val = len(con.execute('PRAGMA foreign_key_check').fetchall()) if sql is None else con.execute(sql).fetchone()[0]
    except sqlite3.OperationalError as e:
        if 'no such table' not in str(e): raise
        print(f'SALTATO {label}: tabella assente (versione pubblica senza dati IUCN di dettaglio)')
        continue
    esito = 'OK' if val == expected else 'ERRORE'
    ok &= esito == 'OK'
    print(f'{esito:7} {label}: {val} (atteso {expected})')
print('\nTUTTI I CONTROLLI SUPERATI' if ok else '\nATTENZIONE: alcuni controlli non sono superati')
