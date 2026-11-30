"""
build_sqlite.py
Migrazione del database LatinAlps dal workbook Excel (v9.2) a SQLite.

Uso:  python build_sqlite.py LatinAlps_SpeciesDB_v9.2_2026-11-28.xlsx LatinAlps_v9.2.sqlite

Principi:
- le colonne calcolate da formule nel workbook (species_name nelle tabelle
  collegate, check, incluso, is_edible, status_IUCN) NON sono copiate:
  in SQLite sono ricalcolate da viste, cosi' non possono divergere dai dati;
- famiglia e genere diventano tabelle proprie (gerarchia normalizzata);
- le descrizioni dei codici IUCN diventano tabelle di dominio;
- la distribuzione WCFP (una colonna per area) diventa una tabella lunga;
- ogni tabella collegata ha row_id come chiave esterna verso taxon.
"""
import sys, sqlite3, openpyxl, os

XLSX = sys.argv[1] if len(sys.argv) > 1 else 'LatinAlps_SpeciesDB_v9.2_2026-11-28.xlsx'
OUT = sys.argv[2] if len(sys.argv) > 2 else 'LatinAlps_v9.2.sqlite'

wb = openpyxl.load_workbook(XLSX, read_only=True)  # valori grezzi: le formule restano stringhe


def sheet(name):
    """Restituisce le righe del foglio come dizionari, saltando le righe vuote."""
    rows = wb[name].iter_rows(values_only=True)
    head = [h for h in next(rows)]
    out = []
    for r in rows:
        if all(v is None or v == '' for v in r):
            continue
        d = {}
        for h, v in zip(head, r):
            if h is None:
                continue
            if isinstance(v, str):
                v = v.strip()
                if v == '':
                    v = None
            d[h] = v
        out.append(d)
    return out


def is_formula(v):
    return isinstance(v, str) and v.startswith('=')


def boolcell(v):
    """'=TRUE()' o True -> 1, vuoto -> None."""
    if v in (True, 1, '=TRUE()', 'TRUE'):
        return 1
    if v in (False, 0, '=FALSE()', 'FALSE'):
        return 0
    return None


def num(v):
    if v is None or is_formula(v):
        return None
    try:
        f = float(v)
        return int(f) if f.is_integer() else f
    except (TypeError, ValueError):
        return v


def txt(v):
    if v is None or is_formula(v):
        return None
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v)


if os.path.exists(OUT):
    os.remove(OUT)
con = sqlite3.connect(OUT)
con.execute('PRAGMA foreign_keys = ON')
here = os.path.dirname(os.path.abspath(__file__))
con.executescript(open(os.path.join(here, 'schema.sql'), encoding='utf-8').read())
cur = con.cursor()

# --- gerarchia tassonomica ------------------------------------------------
A = sheet('LatinAlps_SpeciesDB_v3')
fams = sorted({r['family'] for r in A if r['family']})
fam_id = {f: i + 1 for i, f in enumerate(fams)}
cur.executemany('INSERT INTO family(family_id, family_name) VALUES (?,?)', [(i, f) for f, i in fam_id.items()])
gens = sorted({(r['genus'], r['family']) for r in A if r['genus']})
gen_id = {}
for i, (g, f) in enumerate(gens, 1):
    gen_id[(g, f)] = i
cur.executemany('INSERT INTO genus(genus_id, genus_name, family_id) VALUES (?,?,?)',
                [(i, g, fam_id[f]) for (g, f), i in gen_id.items()])

cols = ['row_id', 'species_name', 'infra_rank', 'parsed_name', 'parsed_author', 'lifeform', 'WCVP_ID', 'WFO_ID',
        'IPNI_ID', 'wcvp_accepted_id', 'accepted_name', 'backbone_scelta', 'esito_riconciliazione',
        'nota_riconciliazione', 'wcvp_accepted_status', 'wfo_status']
cur.executemany(
    'INSERT INTO taxon(row_id, genus_id, species_name, infra_rank, parsed_name, parsed_author, lifeform, wcvp_id, wfo_id,'
    ' ipni_id, wcvp_accepted_id, accepted_name, backbone_scelta, esito_riconciliazione, nota_riconciliazione,'
    ' wcvp_accepted_status, wfo_status) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
    [(int(r['row_id']), gen_id.get((r['genus'], r['family'])), *[txt(r[c]) for c in cols[1:]]) for r in A])

# --- provenienza ----------------------------------------------------------
cur.executemany('INSERT INTO source_dataset(db_id, nome, riferimento) VALUES (?,?,?)', [
    ('A', "'Mediterranean Alps' checklist of vascular plants", 'Casalino et al. 2025 [13]'),
    ('B', 'Database delle piante selvatiche commestibili del Piemonte', 'Falla et al. 2025 [26]'),
    ('C', 'Flora endemica del Nord Italia', 'Bertolli (Ed.) 2024 [27]'),
    ('D', 'Baseflor', 'Julve 2026 [25]')])
S = sheet('db_source')
cur.executemany('INSERT INTO taxon_source(row_id, db_id, original_raw_name) VALUES (?,?,?)',
                [(int(r['row_id']), r['db_id'], txt(r['original_raw_name'])) for r in S])

# --- evidenze di uso alimentare ------------------------------------------
E = sheet('edible_summary')
srcs = sorted({r['source'] for r in E})
def src_type(s):
    if s.startswith('Art_'): return 'articolo WoS'
    return {'IUCN': 'IUCN Red List (Food - human)', 'WCFP': 'World Checklist of Food Plants'}.get(s, 'banca dati')
refs = {'Gori': 'Gori et al. 2025 [20]', 'AlimurgITA': 'Paura et al. 2021 [29]', 'Falla': 'Falla et al. 2025 [26]',
        'IUCN': 'IUCN Red List [23]', 'WCFP': 'Diazgranados et al. 2026'}
cur.executemany('INSERT INTO edible_source(source, tipo, riferimento) VALUES (?,?,?)',
                [(s, src_type(s), refs.get(s)) for s in srcs])
ev = []
for i, r in enumerate(E, 1):
    rid = r['row_id']
    linked = rid is not None and not is_formula(rid)
    # per le evidenze non collegate si conservano nome/rango/autore della fonte;
    # per quelle collegate questi campi sono letti da taxon (niente ridondanza)
    ev.append((i, int(rid) if linked else None, r['source'], txt(r['nome_fonte']), txt(r['author_fonte']),
               None if linked else txt(r['rank']), None if linked else txt(r['name_parsed']),
               None if linked else txt(r['author_parsed']),
               txt(r['categoria_WEP']), txt(r['esito_WEP']), txt(r['evidenza_WEP']), txt(r['nome_estrazione_WEP']),
               txt(r.get('nota_WCFP'))))
cur.executemany('INSERT INTO edible_evidence(evidence_id, row_id, source, nome_fonte, author_fonte, rank_fonte,'
                ' name_parsed_fonte, author_parsed_fonte, categoria_wep, esito_wep, evidenza_wep, nome_estrazione_wep,'
                ' nota_wcfp) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)', ev)

# --- IUCN -------------------------------------------------------------------
IA = sheet('IUCN_assessments')
cur.executemany('INSERT INTO iucn_assessment(row_id, scope, sis_id, assessment_id, category, criteria, assessment_date,'
                ' year_published, url, citation) VALUES (?,?,?,?,?,?,?,?,?,?)',
                [(int(r['row_id']), r['scope'], num(r['sis_id']), num(r['assessment_id']), txt(r['category']),
                  txt(r['criteria']), txt(r['assessment_date']), num(r['year_published']), txt(r['url']),
                  txt(r['citation'])) for r in IA])

traits = {'threats_iucn': ('iucn_threat', 'iucn_threat_class', 'threats'),
          'uses_and_trade_iucn': ('iucn_use_trade', 'iucn_use_class', 'uses_and_trade'),
          'habitats_iucn': ('iucn_habitat', 'iucn_habitat_class', 'habitats'),
          'stresses_iucn': ('iucn_stress', 'iucn_stress_class', 'stresses'),
          'growth_forms_iucn': ('iucn_growth_form', 'iucn_growth_form_class', 'growth_forms')}
for sh, (tab, dom, desc) in traits.items():
    R = sheet(sh)
    dct = {}
    for r in R:
        dct[txt(r['code'])] = txt(r[desc])
    cur.executemany(f'INSERT INTO {dom}(code, description) VALUES (?,?)', sorted(dct.items()))
    base = ['row_id', 'code', 'assessment_id', 'scope_assessment', 'nome_interrogato', 'data_chiamata_api']
    extra = {'threats_iucn': ['timing'], 'uses_and_trade_iucn': ['subsistence', 'national', 'international', 'other']}.get(sh, [])
    rows = []
    for r in R:
        v = [int(r['row_id']), txt(r['code']), num(r['assessment_id']), r['scope_assessment'], txt(r['nome_interrogato']),
             txt(r['data_chiamata_api'])]
        for c in extra:
            v.append(boolcell(r[c]) if c in ('subsistence', 'national', 'international') else txt(r[c]))
        rows.append(v)
    names = ['row_id', 'code', 'assessment_id', 'scope', 'nome_interrogato', 'data_chiamata_api'] + extra
    cur.executemany(f'INSERT INTO {tab}({",".join(names)}) VALUES ({",".join("?" * len(names))})', rows)

EC = sheet('ecologia_iucn')
cur.executemany('INSERT INTO iucn_ecology(row_id, assessment_id, scope, nome_interrogato, data_chiamata_api,'
                ' population_trend, lower_elevation_limit, upper_elevation_limit) VALUES (?,?,?,?,?,?,?,?)',
                [(int(r['row_id']), num(r['assessment_id']), r['scope_assessment'], txt(r['nome_interrogato']),
                  txt(r['data_chiamata_api']), txt(r['population_trend']), num(r['lower_elevation_limit']),
                  num(r['upper_elevation_limit'])) for r in EC])

C = sheet('CITES')
cur.executemany('INSERT INTO cites(row_id, cites_appendice, allegato_ue) VALUES (?,?,?)',
                [(int(r['row_id']), txt(r['cites_appendice']), txt(r['allegato_UE'])) for r in C])

# --- WCFP -------------------------------------------------------------------
W = sheet('WCFP_info')
flags = ['uso_foraggio', 'uso_medicinale', 'uso_tossica', 'uso_materiali', 'uso_combustibile', 'uso_sociale',
         'uso_ambientale', 'uso_risorsa_genetica', 'uso_cibo_invertebrati', 'coltivata_GRIN', 'CWR_GRIN', 'in_Genesys',
         'in_FAO_WIEWS']
cur.executemany(
    f'INSERT INTO wcfp_info(row_id, wcfp_id, wcfp_match, {",".join(f.lower() for f in flags)}, forma_wcfp_se_manca,'
    f' n_aree_tdwg_mondo, referenze_uso_alimentare) VALUES ({",".join("?" * (len(flags) + 6))})',
    [(int(r['row_id']), num(r['WCFP_ID']), txt(r['WCFP_match']), *[num(r[f]) for f in flags],
      txt(r['forma_WCFP_se_manca']), num(r['n_aree_TDWG_mondo']), txt(r['referenze_uso_alimentare'])) for r in W])
areas = [c for c in W[0] if c.startswith('distr_')]
cur.executemany('INSERT INTO wcfp_distribution(row_id, area, status) VALUES (?,?,?)',
                [(int(r['row_id']), a[6:], txt(r[a])) for r in W for a in areas if r[a] not in (None, 'assente')])
H = sheet('WCFP_omonimi')
cur.executemany('INSERT INTO wcfp_homonym(row_id, wcfp_id_omonimo, autore_wcfp) VALUES (?,?,?)',
                [(int(r['row_id']), num(r['WCFP_ID_omonimo']), txt(r['autore_WCFP'])) for r in H])

# --- registri delle modifiche e legenda ------------------------------------
for sh in ['Log_WEP', 'Log_db_source', 'Log_v7', 'Log_v8', 'Log_v9']:
    for r in sheet(sh):
        cur.execute('INSERT INTO change_log(log_sheet, row_id, dettaglio) VALUES (?,?,?)',
                    (sh, num(r.get('row_id')), ' | '.join(f'{k}={v}' for k, v in r.items() if v is not None and k != 'row_id')))
for r in sheet('Legenda'):
    cur.execute('INSERT INTO legenda(elemento, spiegazione) VALUES (?,?)', (r['Elemento'], r['Spiegazione']))
cur.execute("INSERT INTO metadata(chiave, valore) VALUES ('versione','v9.2 (2026-11-28)'), ('fonte_xlsx', ?)",
            (os.path.basename(XLSX),))
con.commit()

bad = con.execute('PRAGMA foreign_key_check').fetchall()
print('Violazioni di chiave esterna:', len(bad))
print('Integrita:', con.execute('PRAGMA integrity_check').fetchone()[0])
con.execute('VACUUM')
con.close()
print('Creato', OUT)
