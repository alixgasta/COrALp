"""
latinalps_query.py
Interrogazione del database LatinAlps (SQLite, v9.2) da riga di comando o da Python.

Esempi da terminale:
    python latinalps_query.py riepilogo
    python latinalps_query.py cerca "Allium"
    python latinalps_query.py scheda 4
    python latinalps_query.py famiglie --min 20 --csv famiglie.csv
    python latinalps_query.py edibili --famiglia Lamiaceae --min-fonti 2 --escludi-tossiche
    python latinalps_query.py minacciati
    python latinalps_query.py minacce --famiglia Orchidaceae
    python latinalps_query.py fonti
    python latinalps_query.py sql "SELECT family, COUNT(*) FROM v_taxon GROUP BY family ORDER BY 2 DESC LIMIT 5"

Da Python (ad esempio in un notebook):
    from latinalps_query import LatinAlpsDB
    db = LatinAlpsDB('LatinAlps_v9.2.sqlite')
    df = db.famiglie(min_record=20)       # restituisce un DataFrame pandas
"""
import argparse, sqlite3, sys
import pandas as pd

DEFAULT_DB = 'LatinAlps_v9.2.sqlite'


class LatinAlpsDB:
    def __init__(self, path=DEFAULT_DB):
        # apertura in sola lettura: gli script di interrogazione non modificano il database
        self.con = sqlite3.connect(f'file:{path}?mode=ro', uri=True)

    def q(self, sql, params=()):
        """Esegue una query e restituisce un DataFrame.
        Nella versione pubblica del database le tabelle IUCN di dettaglio non ci sono:
        in quel caso restituisce una tabella vuota invece di un errore."""
        try:
            return pd.read_sql_query(sql, self.con, params=params)
        except pd.errors.DatabaseError as e:
            if 'no such table' not in str(e): raise
            print(f'[nota] dato non presente in questa versione del database ({e})', file=sys.stderr)
            return pd.DataFrame()

    # ------------------------------------------------------------------ riepiloghi
    def riepilogo(self):
        sql = """
        SELECT 'Registrazioni' AS voce, COUNT(*) AS valore FROM taxon
        UNION ALL SELECT 'Famiglie', COUNT(*) FROM family
        UNION ALL SELECT 'Generi', COUNT(*) FROM genus
        UNION ALL SELECT 'Registrazioni edibili (is_edible)', SUM(is_edible) FROM v_taxon
        UNION ALL SELECT 'Registrazioni con valutazione IUCN', COUNT(DISTINCT row_id) FROM iucn_assessment
        UNION ALL SELECT '  di cui con assessment da API IUCN', COUNT(DISTINCT row_id) FROM iucn_assessment WHERE assessment_id IS NOT NULL
        UNION ALL SELECT 'Registrazioni in CITES', COUNT(*) FROM cites
        UNION ALL SELECT 'Registrazioni abbinate a WCFP', COUNT(*) FROM wcfp_info
        UNION ALL SELECT 'Evidenze di uso alimentare (tutte)', COUNT(*) FROM edible_evidence
        UNION ALL SELECT 'Evidenze collegate e incluse', COUNT(*) FROM v_evidence WHERE row_id IS NOT NULL AND incluso = 1
        """
        return self.q(sql)

    def fonti(self):
        """Contributo di ciascuna fonte di edibilita' (articoli WoS raggruppati)."""
        sql = """
        WITH ev AS (
          SELECT row_id, CASE WHEN source LIKE 'Art\\_%' ESCAPE '\\' THEN 'Articoli WoS' ELSE source END AS fonte
          FROM v_evidence WHERE incluso = 1 AND row_id IS NOT NULL),
        n AS (SELECT row_id, COUNT(DISTINCT fonte) AS k FROM ev GROUP BY row_id)
        SELECT fonte, COUNT(DISTINCT ev.row_id) AS registrazioni,
               SUM(CASE WHEN n.k = 1 THEN 1 ELSE 0 END) AS solo_questa_fonte
        FROM ev JOIN n USING (row_id) GROUP BY fonte ORDER BY registrazioni DESC
        """
        return self.q(sql)

    # ------------------------------------------------------------------ ricerca
    def cerca(self, testo):
        sql = """
        SELECT t.row_id, t.species_name, t.infra_rank, t.family, t.is_edible, t.n_fonti_edibilita,
               s.status_iucn_global, s.status_iucn_europe, c.cites_appendice
        FROM v_taxon t
        LEFT JOIN v_status_iucn s USING (row_id)
        LEFT JOIN cites c USING (row_id)
        WHERE t.species_name LIKE ? OR t.accepted_name LIKE ?
        ORDER BY t.species_name
        """
        like = f'%{testo}%'
        return self.q(sql, (like, like))

    def scheda(self, row_id):
        """Tutte le informazioni disponibili per una registrazione, tabella per tabella."""
        out = {
            'anagrafica': self.q('SELECT * FROM v_taxon WHERE row_id = ?', (row_id,)).T,
            'provenienza': self.q('SELECT s.db_id, d.nome, s.original_raw_name FROM taxon_source s '
                                  'JOIN source_dataset d USING (db_id) WHERE row_id = ?', (row_id,)),
            'uso_alimentare': self.q('SELECT source, nome_fonte, categoria_wep, incluso, nota_wcfp '
                                     'FROM v_evidence WHERE row_id = ?', (row_id,)),
            'iucn': self.q('SELECT scope, category, criteria, year_published, url FROM iucn_assessment '
                           'WHERE row_id = ?', (row_id,)),
            'ecologia_iucn': self.q('SELECT population_trend, lower_elevation_limit, upper_elevation_limit '
                                    'FROM iucn_ecology WHERE row_id = ?', (row_id,)),
            'minacce': self.q('SELECT t.scope, c.description AS minaccia, t.timing FROM iucn_threat t '
                              'JOIN iucn_threat_class c USING (code) WHERE row_id = ?', (row_id,)),
            'habitat': self.q('SELECT h.scope, c.description AS habitat FROM iucn_habitat h '
                              'JOIN iucn_habitat_class c USING (code) WHERE row_id = ?', (row_id,)),
            'cites': self.q('SELECT * FROM cites WHERE row_id = ?', (row_id,)),
            'wcfp': self.q('SELECT * FROM wcfp_info WHERE row_id = ?', (row_id,)).T,
            'distribuzione_wcfp': self.q('SELECT area, status FROM wcfp_distribution WHERE row_id = ?', (row_id,)),
        }
        return {k: v for k, v in out.items() if len(v)}

    # ------------------------------------------------------------------ analisi
    def famiglie(self, min_record=1):
        sql = """
        SELECT family AS famiglia, COUNT(*) AS registrazioni, SUM(is_edible) AS edibili,
               ROUND(100.0 * SUM(is_edible) / COUNT(*), 1) AS perc_edibili,
               SUM(has_iucn) AS con_iucn, SUM(in_cites) AS in_cites,
               COUNT(DISTINCT genus) AS generi
        FROM v_taxon GROUP BY family HAVING COUNT(*) >= ? ORDER BY registrazioni DESC
        """
        return self.q(sql, (min_record,))

    def edibili(self, famiglia=None, min_fonti=1, escludi_tossiche=False):
        sql = """
        SELECT t.row_id, t.species_name, t.family, t.lifeform, t.n_fonti_edibilita,
               GROUP_CONCAT(DISTINCT e.source) AS fonti,
               MAX(CASE WHEN e.nota_wcfp LIKE '%TOSSICA%' THEN 1 ELSE 0 END) AS tossica_da_verificare,
               s.status_iucn_global, c.cites_appendice
        FROM v_taxon t
        JOIN v_evidence e ON e.row_id = t.row_id AND e.incluso = 1
        LEFT JOIN v_status_iucn s ON s.row_id = t.row_id
        LEFT JOIN cites c ON c.row_id = t.row_id
        WHERE (? IS NULL OR t.family = ?)
        GROUP BY t.row_id
        HAVING t.n_fonti_edibilita >= ? AND (? = 0 OR tossica_da_verificare = 0)
        ORDER BY t.n_fonti_edibilita DESC, t.species_name
        """
        return self.q(sql, (famiglia, famiglia, min_fonti, int(escludi_tossiche)))

    def minacciati(self):
        """Registrazioni con categoria CR, EN o VU in almeno un ambito, con l'indicazione dell'uso alimentare."""
        sql = """
        SELECT t.row_id, t.species_name, t.family, a.scope, a.category, a.criteria, t.is_edible
        FROM iucn_assessment a JOIN v_taxon t USING (row_id)
        WHERE a.category IN ('CR','EN','VU')
        ORDER BY CASE a.category WHEN 'CR' THEN 1 WHEN 'EN' THEN 2 ELSE 3 END, t.species_name
        """
        return self.q(sql)

    def minacce(self, famiglia=None, top=20):
        sql = """
        SELECT c.description AS minaccia, COUNT(DISTINCT th.row_id) AS taxa,
               COUNT(DISTINCT CASE WHEN t.is_edible = 1 THEN th.row_id END) AS taxa_edibili
        FROM iucn_threat th
        JOIN iucn_threat_class c USING (code)
        JOIN v_taxon t ON t.row_id = th.row_id
        WHERE (? IS NULL OR t.family = ?)
        GROUP BY c.description ORDER BY taxa DESC LIMIT ?
        """
        return self.q(sql, (famiglia, famiglia, top))

    def sql(self, query):
        return self.q(query)


def main():
    p = argparse.ArgumentParser(description='Interrogazione del database LatinAlps (SQLite).')
    p.add_argument('--db', default=DEFAULT_DB, help='percorso del file .sqlite')
    p.add_argument('--csv', help='salva il risultato in un file CSV')
    sp = p.add_subparsers(dest='cmd', required=True)
    sp.add_parser('riepilogo'); sp.add_parser('fonti'); sp.add_parser('minacciati')
    s = sp.add_parser('cerca'); s.add_argument('testo')
    s = sp.add_parser('scheda'); s.add_argument('row_id', type=int)
    s = sp.add_parser('famiglie'); s.add_argument('--min', type=int, default=1)
    s = sp.add_parser('edibili'); s.add_argument('--famiglia'); s.add_argument('--min-fonti', type=int, default=1)
    s.add_argument('--escludi-tossiche', action='store_true')
    s = sp.add_parser('minacce'); s.add_argument('--famiglia'); s.add_argument('--top', type=int, default=20)
    s = sp.add_parser('sql'); s.add_argument('query')
    a = p.parse_args()

    db = LatinAlpsDB(a.db)
    pd.set_option('display.width', 200); pd.set_option('display.max_rows', 200); pd.set_option('display.max_colwidth', 70)
    if a.cmd == 'scheda':
        res = db.scheda(a.row_id)
        if not res:
            sys.exit(f'row_id {a.row_id} non trovato')
        for k, v in res.items():
            print(f'\n=== {k} ===\n{v.to_string()}')
        return
    res = {'riepilogo': db.riepilogo, 'fonti': db.fonti, 'minacciati': db.minacciati,
           'cerca': lambda: db.cerca(a.testo), 'famiglie': lambda: db.famiglie(a.min),
           'edibili': lambda: db.edibili(a.famiglia, a.min_fonti, a.escludi_tossiche),
           'minacce': lambda: db.minacce(a.famiglia, a.top), 'sql': lambda: db.sql(a.query)}[a.cmd]()
    print(res.to_string(index=False))
    print(f'\n({len(res)} righe)')
    if a.csv:
        res.to_csv(a.csv, index=False, encoding='utf-8-sig')
        print('Salvato in', a.csv)


if __name__ == '__main__':
    main()
