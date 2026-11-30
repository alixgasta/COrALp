-- query_esempi.sql
-- Interrogazioni di esempio sul database LatinAlps (SQLite, v9.2).
-- Si possono eseguire con DB Browser for SQLite, con il comando sqlite3 oppure da Python
-- (python latinalps_query.py sql "...").

-- 1. Quante registrazioni, famiglie, generi e taxa edibili contiene il database?
SELECT COUNT(*) AS registrazioni,
       COUNT(DISTINCT family) AS famiglie,
       COUNT(DISTINCT genus) AS generi,
       SUM(is_edible) AS edibili
FROM v_taxon;

-- 2. Tasso di edibilita' per famiglia (solo famiglie con almeno 20 registrazioni)
SELECT family, COUNT(*) AS n, SUM(is_edible) AS edibili,
       ROUND(100.0 * SUM(is_edible) / COUNT(*), 1) AS perc
FROM v_taxon GROUP BY family HAVING n >= 20 ORDER BY perc DESC;

-- 3. Specie edibili supportate da almeno tre gruppi di fonti (non necessariamente indipendenti), escluse quelle segnalate come tossiche
SELECT t.species_name, t.family, t.n_fonti_edibilita
FROM v_taxon t
WHERE t.n_fonti_edibilita >= 3
  AND NOT EXISTS (SELECT 1 FROM edible_evidence e WHERE e.row_id = t.row_id AND e.nota_wcfp LIKE '%TOSSICA%')
ORDER BY t.n_fonti_edibilita DESC, t.species_name;

-- 4. Specie edibili protette (CITES) o minacciate (CR, EN, VU): da escludere dalla raccolta in natura
SELECT t.species_name, t.family, c.cites_appendice, c.allegato_ue,
       s.status_iucn_global, s.status_iucn_europe, s.status_iucn_mediterranean
FROM v_taxon t
LEFT JOIN cites c USING (row_id)
LEFT JOIN v_status_iucn s USING (row_id)
WHERE t.is_edible = 1
  AND (c.row_id IS NOT NULL
       OR s.status_iucn_global IN ('CR','EN','VU') OR s.status_iucn_europe IN ('CR','EN','VU')
       OR s.status_iucn_mediterranean IN ('CR','EN','VU'));

-- 5. Minacce IUCN piu' frequenti tra le specie edibili
SELECT c.description AS minaccia, COUNT(DISTINCT th.row_id) AS taxa
FROM iucn_threat th
JOIN iucn_threat_class c USING (code)
JOIN v_taxon t ON t.row_id = th.row_id AND t.is_edible = 1
GROUP BY c.description ORDER BY taxa DESC LIMIT 10;

-- 6. Habitat IUCN di primo livello: confronto tra specie edibili e non edibili
-- il primo livello e' ricavato dal codice gerarchico (es. 4_4 -> 4), non dal testo
SELECT CAST(substr(h.code, 1, instr(h.code || '_', '_') - 1) AS INTEGER) AS livello_1,
       MIN(substr(c.description, 1, instr(c.description || ' -', ' -') - 1)) AS habitat,
       COUNT(DISTINCT CASE WHEN t.is_edible = 1 THEN h.row_id END) AS edibili,
       COUNT(DISTINCT CASE WHEN t.is_edible = 0 THEN h.row_id END) AS non_edibili
FROM iucn_habitat h
JOIN iucn_habitat_class c USING (code)
JOIN v_taxon t ON t.row_id = h.row_id
GROUP BY livello_1 ORDER BY edibili + non_edibili DESC;

-- 7. Specie edibili autoctone in Italia secondo WCFP e coltivate o parenti selvatici di colture (GRIN)
SELECT t.species_name, w.coltivata_grin, w.cwr_grin
FROM wcfp_info w
JOIN wcfp_distribution d ON d.row_id = w.row_id AND d.area = 'Italia' AND d.status = 'native'
JOIN v_taxon t ON t.row_id = w.row_id
WHERE w.cwr_grin = 1
ORDER BY t.species_name;

-- 8. Tracciabilita': stringhe originali da cui deriva una registrazione
SELECT s.db_id, d.nome, s.original_raw_name
FROM taxon_source s JOIN source_dataset d USING (db_id)
WHERE s.row_id = (SELECT row_id FROM taxon WHERE parsed_name = 'Silene acaulis' LIMIT 1);
