"""Arricchimento IUCN/Species+ delle sole Species e fogli di dettaglio.

Installare: pip install pandas openpyxl requests python-dotenv
Inserire accanto allo script un file .env con IUCN_TOKEN e SPECIES_TOKEN.
Iniziare con: python conservation_enrichment_complete.py --limite 5
Per l'esecuzione completa: python conservation_enrichment_complete.py
Per riprovare gli errori: python conservation_enrichment_complete.py --ritenta-errori
Per soli controlli, senza token né chiamate: python conservation_enrichment_complete.py --controllo
La cache è nuova e separata da quella dello script precedente.
"""
import argparse
import hashlib
import json
import logging
import os
import re
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv

BASE = Path(__file__).resolve().parent
INPUT = BASE / 'NEW_WCVP_taxonomic_enrichment.xlsx'
SHEET = 'clean_results'
OUTPUT = BASE / 'WCVP_species_corretto.xlsx'
NORMAL = BASE / 'Database_Normalizzato_Species_Corretto.xlsx'
CACHE = BASE / 'cache_species_corretto_v3.sqlite'
LOG = BASE / 'enrichment_species_corretto.log'
IUCN = 'https://api.iucnredlist.org/api/v4'
SPECIES = 'https://api.speciesplus.net/api/v1/taxon_concepts'
PAUSE = {'iucn': 1.5, 'species': 1.0}
RETRY = 3
COLUMNS = {'status_iucn_global':'Status_IUCN_Global', 'status_iucn_europe':'Status_IUCN_Europe', 'status_iucn_mediterranean':'Status_IUCN_Mediterranean', 'growth_forms':'Growth_Forms', 'threats':'Threats', 'uses_and_trade':'Uses_and_Trade', 'habitats':'Habitats', 'stresses':'Stresses'}
log = logging.getLogger('enrichment')

class ApiError(Exception): pass
class FatalApiError(ApiError): pass

RAW_CONTEXT = {}

def request(session, source, url, headers, params=None):
    for attempt in range(RETRY):
        time.sleep(PAUSE[source])
        try:
            r = session.get(url, headers=headers, params=params, timeout=30)
            if r.status_code in (401, 403):
                save_raw(source, url, params, r.status_code, None)
                raise FatalApiError(f'{source}: autenticazione/autorizzazione rifiutata HTTP {r.status_code}; verificare il token')
            if r.status_code == 404:
                save_raw(source, url, params, r.status_code, None)
                return None
            if r.status_code == 429 or r.status_code >= 500:
                if attempt + 1 < RETRY:
                    wait = min(60, max(5 * (2 ** attempt), int(r.headers.get('Retry-After', '0')) if r.headers.get('Retry-After', '').isdigit() else 0))
                    time.sleep(wait)
                    continue
            if r.status_code != 200:
                save_raw(source, url, params, r.status_code, None)
                raise ApiError(f'{source}: HTTP {r.status_code}')
            try:
                data = r.json()
                save_raw(source, url, params, r.status_code, data)
                return data
            except ValueError as exc:
                raise ApiError(f'{source}: JSON non valido') from exc
        except (requests.ConnectionError, requests.Timeout) as exc:
            if attempt + 1 == RETRY:
                raise ApiError(f'{source}: errore di rete o timeout') from exc
            time.sleep(5 * (2 ** attempt))
    raise ApiError(f'{source}: tentativi esauriti')

def save_raw(source, url, params, status, payload):
    if not RAW_CONTEXT: return
    conn = RAW_CONTEXT['conn']
    conn.execute('INSERT INTO risposte_api (run_id,nome,fonte,url,params,http_status,risposta_json,data_utc) VALUES (?,?,?,?,?,?,?,?)',
                 (RAW_CONTEXT['run_id'], RAW_CONTEXT['nome'], source, url,
                  json.dumps(params, ensure_ascii=False), status,
                  json.dumps(payload, ensure_ascii=False) if payload is not None else None, now()))
    conn.commit()

def choose_assessments(items, scope):
    matches = []
    for a in items:
        if not isinstance(a, dict):
            raise ApiError('IUCN: assessment di formato inatteso')
        scopes = a.get('scopes') or []
        if not isinstance(scopes, list):
            raise ApiError('IUCN: scopes di formato inatteso')
        codes = [str(s.get('code', s.get('scope_code', ''))) if isinstance(s, dict) else str(s) for s in scopes]
        if str(a.get('scope_code', '')) == scope or scope in codes:
            matches.append(a)
    latest = [a for a in matches if str(a.get('latest', '')).lower() == 'true']
    latest_uniche = []
    for a in latest:
        if a not in latest_uniche: latest_uniche.append(a)
    latest = latest_uniche
    if len(latest) > 1:
        return None, 'PIU_VALUTAZIONI_LATEST_DA_VERIFICARE'
    if latest:
        return latest[0], 'OK'
    if matches:
        return None, 'NESSUNA_LATEST_DA_VERIFICARE'
    return None, 'NESSUNA_VALUTAZIONE_SCOPE'

def text_value(v):
    if isinstance(v, dict):
        if 'en' in v and isinstance(v['en'], str): return v['en'].strip()
        return json.dumps(v, ensure_ascii=False, sort_keys=True)
    if isinstance(v, (int, float)): return str(v)
    return v.strip() if isinstance(v, str) else ''

def flatten_details(v, label):
    if v is None: return None
    if not isinstance(v, list): raise ApiError(f'IUCN: {label} non è una lista')
    result = []
    for entry in v:
        if isinstance(entry, dict):
            value = next((text_value(entry[k]) for k in ('description','name','title','code') if entry.get(k)), '')
        else:
            value = text_value(entry)
        if value and value not in result: result.append(value)
    return ' | '.join(result) or None

def iucn_query(session, name, token):
    genus, species = name.split()
    h = {'Authorization': f'Bearer {token}', 'Accept':'application/json'}
    data = request(session, 'iucn', IUCN + '/taxa/scientific_name', h, {'genus_name':genus, 'species_name':species})
    if data is None: return {'esito_iucn':'NOT_FOUND_NOME', 'data_iucn':now()}
    if not isinstance(data, dict) or not isinstance(data.get('assessments'), list) or not isinstance(data.get('taxon'), dict):
        raise ApiError('IUCN: risposta priva di taxon o assessments; schema da verificare')
    taxon = data['taxon']
    matched = taxon.get('scientific_name')
    if not isinstance(matched, str) or matched.casefold().strip() != name.casefold():
        return {'esito_iucn':'NOME_DIVERSO_DA_VERIFICARE', 'nome_iucn':matched, 'data_iucn':now()}
    out = {'esito_iucn':'OK', 'nome_iucn':matched, 'sis_id':taxon.get('sis_id'), 'data_iucn':now()}
    if not data['assessments']:
        out['esito_iucn'] = 'NESSUNA_VALUTAZIONE_RESTITUITA'
    selected = {}
    for scope, suffix in [('1','global'), ('2','europe'), ('4','mediterranean')]:
        a, state = choose_assessments(data['assessments'], scope)
        out['verifica_iucn_' + suffix] = state
        candidates = [a for a in data['assessments'] if any(str(v.get('code', v.get('scope_code',''))) == scope if isinstance(v, dict) else str(v) == scope for v in (a.get('scopes') or [])) or str(a.get('scope_code','')) == scope]
        out['n_valutazioni_' + suffix] = len(candidates)
        out['n_latest_' + suffix] = sum(str(a.get('latest','')).lower() == 'true' for a in candidates)
        if a:
            out['status_iucn_' + suffix] = a.get('red_list_category_code')
            out['assessment_id_' + suffix] = a.get('assessment_id')
            out['assessment_date_' + suffix] = a.get('assessment_date')
            out['year_published_' + suffix] = a.get('year_published')
            out['url_iucn_' + suffix] = a.get('url')
            selected[scope] = a
    a = next((selected[s] for s in ('1','2','4') if s in selected), None)
    if a:
        aid = a.get('assessment_id')
        if not aid: raise ApiError('IUCN: assessment selezionato privo di ID')
        detail = request(session, 'iucn', f'{IUCN}/assessment/{aid}', h)
        if detail is None: raise ApiError('IUCN: dettaglio assessment non disponibile (404)')
        if not isinstance(detail, dict): raise ApiError('IUCN: dettaglio assessment formato inatteso')
        if isinstance(detail.get('assessment'), dict): detail = detail['assessment']
        out['assessment_id_ecologia'] = aid
        out['scope_ecologia'] = next(s for s in ('1','2','4') if selected.get(s) is a)
        out['esito_dettagli_iucn'] = 'OK'
        for source, dest in [('growth_forms','growth_forms'),('threats','threats'),('use_and_trade','uses_and_trade'),('habitats','habitats'),('stresses','stresses')]:
            if source not in detail:
                out['esito_dettagli_iucn'] = 'CAMPI_ASSENTI_SCHEMA_DA_VERIFICARE'
                continue
            out[dest] = flatten_details(detail[source], source)
    else:
        out['esito_dettagli_iucn'] = 'NESSUN_ASSESSMENT_SELEZIONATO'
    return out

def species_query(session, name, token):
    h = {'X-Authentication-Token':token, 'Accept':'application/json'}
    all_items, page = [], 1
    while True:
        data = request(session, 'species', SPECIES, h, {'name':name, 'with_eu_listings':'true', 'per_page':500, 'page':page})
        if data is None: raise ApiError('Species+: endpoint ha restituito HTTP 404')
        if not isinstance(data, dict) or not isinstance(data.get('taxon_concepts'), list): raise ApiError('Species+: risposta di formato inatteso')
        items = data['taxon_concepts']; all_items.extend(items)
        pagination = data.get('pagination')
        if not isinstance(pagination, dict) or 'total_entries' not in pagination:
            raise ApiError('Species+: metadati di paginazione assenti')
        try: total = int(pagination['total_entries'])
        except (ValueError, TypeError): raise ApiError('Species+: paginazione non valida')
        if len(all_items) >= total: break
        if not items: raise ApiError('Species+: paginazione incompleta')
        page += 1
    exact = [t for t in all_items if isinstance(t, dict) and str(t.get('full_name','')).strip().casefold() == name.casefold() and t.get('active') is not False and str(t.get('rank','')).upper() == 'SPECIES']
    if not exact: return {'esito_species_plus':'NOT_FOUND_NOME', 'data_species_plus':now()}
    if len(exact) != 1: return {'esito_species_plus':'PIU_CORRISPONDENZE_DA_VERIFICARE', 'data_species_plus':now()}
    t = exact[0]
    out = {'nome_species_plus':t.get('full_name'), 'species_plus_id':t.get('id'), 'species_plus_name_status':t.get('name_status'), 'data_species_plus':now()}
    if t.get('name_status') != 'A':
        out.update(esito_species_plus='SINONIMO_DA_VERIFICARE', species_plus_accepted_names=json.dumps(t.get('accepted_names', []), ensure_ascii=False))
        return out
    out.update(esito_species_plus='OK', cites_appendice=t.get('cites_listing'), ue_commercio_allegato=t.get('eu_listing'), cites_annotazioni=json.dumps(t.get('cites_listings', []),ensure_ascii=False), ue_annotazioni=json.dumps(t.get('eu_listings', []),ensure_ascii=False))
    return out

def now(): return datetime.now(timezone.utc).isoformat(timespec='seconds')

def export(df, connection, run_id, valid):
    data = {}
    for name, source, state, payload, error in connection.execute('SELECT name, source, state, payload, error FROM cache WHERE run_id=?', (run_id,)):
        rec = data.setdefault(name, {})
        if payload: rec.update(json.loads(payload))
        rec['stato_' + source] = state
        rec['errore_' + source] = error
    enriched = df.copy()
    for col in list(COLUMNS) + ['cites_appendice','ue_commercio_allegato','stato_iucn','stato_species','errore_iucn','errore_species']:
        if col in enriched: raise ValueError(f'Colonna di output già presente: {col}; non viene sovrascritta')
    species_mask = enriched['infra_rank'].astype('string').str.strip().str.casefold().eq('species').fillna(False)
    enriched['stato_selezione'] = 'ESCLUSO_RANGO'
    enriched.loc[species_mask, 'stato_selezione'] = 'DA_VERIFICARE_NOME'
    enriched.loc[species_mask & enriched['parsed_name'].isin(valid), 'stato_selezione'] = 'SELEZIONATO'
    for col in sorted(set().union(*(v.keys() for v in data.values())) if data else set()):
        enriched[col] = None
        enriched.loc[species_mask, col] = enriched.loc[species_mask, 'parsed_name'].map(lambda n: data.get(n, {}).get(col))
    for c in COLUMNS:
        if c not in enriched: enriched[c] = None
    for c in ('stato_iucn','stato_species'):
        if c not in enriched: enriched[c] = None
        enriched.loc[enriched['stato_selezione'].eq('SELEZIONATO') & enriched[c].isna(), c] = 'NON_ELABORATO'
    enriched.to_excel(OUTPUT, sheet_name='clean_results_enriched', index=False)
    with pd.ExcelWriter(NORMAL, engine='openpyxl') as writer:
        for col, sheet in COLUMNS.items():
            rows = enriched.loc[species_mask, ['row_id','species_name','parsed_name','stato_selezione','stato_iucn',col]].copy()
            rows = rows.dropna(subset=[col])
            rows[col] = rows[col].astype(str).str.split(r'\s*\|\s*', regex=True)
            rows = rows.explode(col)
            rows[col] = rows[col].astype(str).str.strip()
            rows = rows[~rows[col].str.casefold().isin(['', 'nan', 'none', 'null', '<na>'])].drop_duplicates()
            rows.to_excel(writer, sheet_name=sheet, index=False)
        cols = [c for c in ['row_id','species_name','parsed_name','stato_selezione','stato_iucn','esito_iucn','verifica_iucn_global','verifica_iucn_europe','verifica_iucn_mediterranean','esito_dettagli_iucn','stato_species','esito_species_plus','errore_iucn','errore_species'] if c in enriched]
        enriched.loc[species_mask, cols].to_excel(writer, sheet_name='Esiti', index=False)
    log.info('Salvati: %s e %s', OUTPUT.name, NORMAL.name)
    for c in ('status_iucn_global','status_iucn_europe','status_iucn_mediterranean'):
        log.info('%s: %s righe con categoria', c, int(enriched[c].notna().sum()))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--controllo', action='store_true')
    parser.add_argument('--limite', type=int, default=None, help='Numero massimo di nomi in questa esecuzione')
    parser.add_argument('--ritenta-errori', action='store_true')
    args = parser.parse_args()
    if args.limite is not None and args.limite < 1: parser.error('--limite deve essere positivo')
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s', handlers=[logging.StreamHandler(), logging.FileHandler(LOG, encoding='utf-8')])
    df = pd.read_excel(INPUT, sheet_name=SHEET)
    required = {'row_id','species_name','infra_rank','parsed_name'}
    if required - set(df.columns): raise ValueError('Colonne mancanti: ' + ', '.join(sorted(required-set(df.columns))))
    if df['row_id'].isna().any() or df['row_id'].duplicated().any(): raise ValueError('row_id vuoto o duplicato: controllo richiesto')
    df['parsed_name'] = df['parsed_name'].astype('string').str.strip().str.replace(r'\s+', ' ', regex=True)
    mask = df['infra_rank'].astype('string').str.strip().str.casefold().eq('species').fillna(False)
    selected = df.loc[mask]
    good = selected['parsed_name'].fillna('').str.fullmatch(r'[^\s×]+\s+[^\s×]+')
    suspicious = selected.loc[~good, ['row_id','species_name','infra_rank','parsed_name']]
    valid = set(selected.loc[good, 'parsed_name'].dropna().tolist())
    log.info('Righe: %s; Species: %s; nomi distinti validi: %s; righe sospette: %s',len(df),len(selected),len(valid),len(suspicious))
    if not suspicious.empty: log.warning('Esclusi da interrogazione, da verificare:\n%s', suspicious.to_string(index=False))
    if args.controllo: return
    load_dotenv(BASE / '.env')
    tokens = {'iucn':os.getenv('IUCN_TOKEN'), 'species':os.getenv('SPECIES_TOKEN')}
    if not all(tokens.values()): raise ValueError('Mancano IUCN_TOKEN o SPECIES_TOKEN nel file .env')
    run_id = hashlib.sha256(INPUT.read_bytes()).hexdigest()
    conn = sqlite3.connect(CACHE)
    conn.execute('CREATE TABLE IF NOT EXISTS cache (run_id TEXT, name TEXT, source TEXT, state TEXT, payload TEXT, error TEXT, PRIMARY KEY(run_id,name,source))')
    conn.execute('CREATE TABLE IF NOT EXISTS risposte_api (id INTEGER PRIMARY KEY, run_id TEXT, nome TEXT, fonte TEXT, url TEXT, params TEXT, http_status INTEGER, risposta_json TEXT, data_utc TEXT)')
    todo = sorted(valid)
    if args.limite: todo = todo[:args.limite]
    session = requests.Session()
    try:
        for pos, name in enumerate(todo, 1):
            log.info('[%d/%d] %s', pos, len(todo), name)
            for source, func in [('iucn',iucn_query),('species',species_query)]:
                old = conn.execute('SELECT state FROM cache WHERE run_id=? AND name=? AND source=?',(run_id,name,source)).fetchone()
                if old and (old[0] == 'COMPLETATO' or not args.ritenta_errori): continue
                try:
                    RAW_CONTEXT.update(conn=conn, run_id=run_id, nome=name)
                    payload = func(session, name, tokens[source])
                    state, error = 'COMPLETATO', None
                except FatalApiError:
                    raise
                except Exception as exc:
                    payload, state, error = None, 'ERRORE', str(exc)
                    log.error('%s: %s', source, error)
                conn.execute('INSERT OR REPLACE INTO cache VALUES (?,?,?,?,?,?)',(run_id,name,source,state,json.dumps(payload,ensure_ascii=False) if payload is not None else None,error))
                conn.commit()
    except (KeyboardInterrupt, FatalApiError) as exc:
        log.warning('Interruzione: %s. I risultati in cache sono conservati.', exc)
    finally:
        export(df, conn, run_id, valid)
        conn.close(); session.close()

if __name__ == '__main__':
    try: main()
    except Exception as e:
        print(f'ERRORE: {e}', file=sys.stderr)
        sys.exit(1)
