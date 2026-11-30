-- Schema relazionale del database LatinAlps (v9.2)
-- Convenzioni: row_id = chiave della registrazione floristica; tutte le tabelle
-- collegate fanno riferimento a taxon(row_id) con cancellazione a cascata.

-- ===================== Gerarchia tassonomica =====================
CREATE TABLE family (
    family_id    INTEGER PRIMARY KEY,
    family_name  TEXT NOT NULL UNIQUE
);

CREATE TABLE genus (
    genus_id    INTEGER PRIMARY KEY,
    genus_name  TEXT NOT NULL,
    family_id   INTEGER NOT NULL REFERENCES family(family_id),
    UNIQUE (genus_name, family_id)
);

CREATE TABLE taxon (
    row_id                 INTEGER PRIMARY KEY,
    genus_id               INTEGER REFERENCES genus(genus_id),
    species_name           TEXT NOT NULL,          -- nome completo con autore
    infra_rank             TEXT NOT NULL,
    parsed_name            TEXT NOT NULL,
    parsed_author          TEXT,
    lifeform               TEXT,                   -- forma di crescita WCVP
    wcvp_id                TEXT,
    wfo_id                 TEXT,
    ipni_id                TEXT,
    wcvp_accepted_id       TEXT,
    accepted_name          TEXT,
    backbone_scelta        TEXT CHECK (backbone_scelta IN ('WCVP+WFO','WCVP','WFO','NESSUNA')),
    esito_riconciliazione  TEXT,
    nota_riconciliazione   TEXT,
    wcvp_accepted_status   TEXT,
    wfo_status             TEXT
);
CREATE INDEX ix_taxon_genus ON taxon(genus_id);
CREATE INDEX ix_taxon_parsed ON taxon(parsed_name);

-- ===================== Provenienza =====================
CREATE TABLE source_dataset (
    db_id        TEXT PRIMARY KEY,
    nome         TEXT NOT NULL,
    riferimento  TEXT
);

CREATE TABLE taxon_source (                         -- N:N taxon <-> dataset sorgente
    taxon_source_id    INTEGER PRIMARY KEY,
    row_id             INTEGER NOT NULL REFERENCES taxon(row_id) ON DELETE CASCADE,
    db_id              TEXT NOT NULL REFERENCES source_dataset(db_id),
    original_raw_name  TEXT                          -- stringa come scritta nella fonte
);
CREATE INDEX ix_taxon_source_row ON taxon_source(row_id);

-- ===================== Uso alimentare =====================
CREATE TABLE edible_source (
    source       TEXT PRIMARY KEY,                  -- Gori, AlimurgITA, Falla, IUCN, WCFP, Art_n
    tipo         TEXT NOT NULL,
    riferimento  TEXT
);

CREATE TABLE edible_evidence (
    evidence_id          INTEGER PRIMARY KEY,
    row_id               INTEGER REFERENCES taxon(row_id) ON DELETE CASCADE,  -- NULL = taxon non in checklist
    source               TEXT NOT NULL REFERENCES edible_source(source),
    nome_fonte           TEXT,
    author_fonte         TEXT,
    rank_fonte           TEXT,          -- compilati solo se row_id e' NULL
    name_parsed_fonte    TEXT,
    author_parsed_fonte  TEXT,
    categoria_wep        TEXT,          -- solo articoli: P/L/B/F/X inclusi; C/S/D/R/N esclusi
    esito_wep            TEXT,
    evidenza_wep         TEXT,
    nome_estrazione_wep  TEXT,
    nota_wcfp            TEXT           -- TOSSICA_DA_VERIFICARE, SINONIMO_WCVP
);
CREATE INDEX ix_evidence_row ON edible_evidence(row_id);
CREATE INDEX ix_evidence_source ON edible_evidence(source);

-- ===================== IUCN =====================
CREATE TABLE iucn_assessment (
    row_id           INTEGER NOT NULL REFERENCES taxon(row_id) ON DELETE CASCADE,
    scope            TEXT NOT NULL CHECK (scope IN ('Global','Europe','Mediterranean')),
    sis_id           INTEGER,
    assessment_id    INTEGER,           -- NULL per le categorie riportate da WCFP
    category         TEXT NOT NULL CHECK (category IN ('EX','EW','CR','EN','VU','NT','LC','DD','NA')),
    criteria         TEXT,
    assessment_date  TEXT,
    year_published   INTEGER,
    url              TEXT,
    citation         TEXT,
    PRIMARY KEY (row_id, scope)
);

-- domini dei codici IUCN (descrizione una sola volta per codice)
CREATE TABLE iucn_threat_class      (code TEXT PRIMARY KEY, description TEXT NOT NULL);
CREATE TABLE iucn_use_class         (code TEXT PRIMARY KEY, description TEXT NOT NULL);
CREATE TABLE iucn_habitat_class     (code TEXT PRIMARY KEY, description TEXT NOT NULL);
CREATE TABLE iucn_stress_class      (code TEXT PRIMARY KEY, description TEXT NOT NULL);
CREATE TABLE iucn_growth_form_class (code TEXT PRIMARY KEY, description TEXT NOT NULL);

CREATE TABLE iucn_threat (
    id INTEGER PRIMARY KEY,
    row_id INTEGER NOT NULL, scope TEXT NOT NULL,
    code TEXT NOT NULL REFERENCES iucn_threat_class(code),
    assessment_id INTEGER, nome_interrogato TEXT, data_chiamata_api TEXT,
    timing TEXT,
    FOREIGN KEY (row_id, scope) REFERENCES iucn_assessment(row_id, scope) ON DELETE CASCADE
);
CREATE TABLE iucn_use_trade (
    id INTEGER PRIMARY KEY,
    row_id INTEGER NOT NULL, scope TEXT NOT NULL,
    code TEXT NOT NULL REFERENCES iucn_use_class(code),
    assessment_id INTEGER, nome_interrogato TEXT, data_chiamata_api TEXT,
    subsistence INTEGER CHECK (subsistence IN (0,1)),
    national INTEGER CHECK (national IN (0,1)),
    international INTEGER CHECK (international IN (0,1)),
    other TEXT,
    FOREIGN KEY (row_id, scope) REFERENCES iucn_assessment(row_id, scope) ON DELETE CASCADE
);
CREATE TABLE iucn_habitat (
    id INTEGER PRIMARY KEY,
    row_id INTEGER NOT NULL, scope TEXT NOT NULL,
    code TEXT NOT NULL REFERENCES iucn_habitat_class(code),
    assessment_id INTEGER, nome_interrogato TEXT, data_chiamata_api TEXT,
    FOREIGN KEY (row_id, scope) REFERENCES iucn_assessment(row_id, scope) ON DELETE CASCADE
);
CREATE TABLE iucn_stress (
    id INTEGER PRIMARY KEY,
    row_id INTEGER NOT NULL, scope TEXT NOT NULL,
    code TEXT NOT NULL REFERENCES iucn_stress_class(code),
    assessment_id INTEGER, nome_interrogato TEXT, data_chiamata_api TEXT,
    FOREIGN KEY (row_id, scope) REFERENCES iucn_assessment(row_id, scope) ON DELETE CASCADE
);
CREATE TABLE iucn_growth_form (
    id INTEGER PRIMARY KEY,
    row_id INTEGER NOT NULL, scope TEXT NOT NULL,
    code TEXT NOT NULL REFERENCES iucn_growth_form_class(code),
    assessment_id INTEGER, nome_interrogato TEXT, data_chiamata_api TEXT,
    FOREIGN KEY (row_id, scope) REFERENCES iucn_assessment(row_id, scope) ON DELETE CASCADE
);
CREATE INDEX ix_threat_row ON iucn_threat(row_id);
CREATE INDEX ix_use_row ON iucn_use_trade(row_id);
CREATE INDEX ix_habitat_row ON iucn_habitat(row_id);
CREATE INDEX ix_stress_row ON iucn_stress(row_id);
CREATE INDEX ix_gf_row ON iucn_growth_form(row_id);

CREATE TABLE iucn_ecology (                        -- 1:1 con taxon (assessment usato per l'ecologia)
    row_id INTEGER PRIMARY KEY,
    scope TEXT NOT NULL,
    assessment_id INTEGER, nome_interrogato TEXT, data_chiamata_api TEXT,
    population_trend TEXT CHECK (population_trend IN ('Increasing','Stable','Decreasing','Unknown')),
    lower_elevation_limit INTEGER,
    upper_elevation_limit INTEGER,
    FOREIGN KEY (row_id, scope) REFERENCES iucn_assessment(row_id, scope) ON DELETE CASCADE
);

-- ===================== CITES =====================
CREATE TABLE cites (                               -- 1:1 con taxon
    row_id INTEGER PRIMARY KEY REFERENCES taxon(row_id) ON DELETE CASCADE,
    cites_appendice TEXT CHECK (cites_appendice IN ('I','II','III')),
    allegato_ue TEXT CHECK (allegato_ue IN ('A','B','C','D'))
);

-- ===================== WCFP =====================
CREATE TABLE wcfp_info (                           -- 1:1 con taxon
    row_id INTEGER PRIMARY KEY REFERENCES taxon(row_id) ON DELETE CASCADE,
    wcfp_id INTEGER NOT NULL,
    wcfp_match TEXT NOT NULL,
    uso_foraggio INTEGER, uso_medicinale INTEGER, uso_tossica INTEGER, uso_materiali INTEGER,
    uso_combustibile INTEGER, uso_sociale INTEGER, uso_ambientale INTEGER, uso_risorsa_genetica INTEGER,
    uso_cibo_invertebrati INTEGER, coltivata_grin INTEGER, cwr_grin INTEGER, in_genesys INTEGER, in_fao_wiews INTEGER,
    forma_wcfp_se_manca TEXT,
    n_aree_tdwg_mondo INTEGER,
    referenze_uso_alimentare TEXT
);
CREATE TABLE wcfp_distribution (                   -- N:N taxon <-> area (solo aree di presenza)
    row_id INTEGER NOT NULL REFERENCES wcfp_info(row_id) ON DELETE CASCADE,
    area TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('native','introduced','doubtful','extinct')),
    PRIMARY KEY (row_id, area)
);
CREATE TABLE wcfp_homonym (
    row_id INTEGER NOT NULL REFERENCES taxon(row_id) ON DELETE CASCADE,
    wcfp_id_omonimo INTEGER, autore_wcfp TEXT
);

-- ===================== Documentazione =====================
CREATE TABLE change_log (id INTEGER PRIMARY KEY, log_sheet TEXT NOT NULL, row_id INTEGER, dettaglio TEXT);
CREATE TABLE legenda (elemento TEXT PRIMARY KEY, spiegazione TEXT);
CREATE TABLE metadata (chiave TEXT PRIMARY KEY, valore TEXT);

-- ===================== Viste (campi calcolati) =====================
-- incluso: stessa regola della formula Excel
CREATE VIEW v_evidence AS
SELECT e.*,
       CASE WHEN e.source NOT LIKE 'Art\_%' ESCAPE '\' THEN 1
            WHEN e.categoria_wep IN ('P','L','B','F','X') THEN 1
            WHEN e.esito_wep LIKE 'PDF_NON_FORNITO%' THEN 1
            ELSE 0 END AS incluso
FROM edible_evidence e;

-- anagrafica completa con famiglia, genere e attributi derivati
CREATE VIEW v_taxon AS
SELECT t.*, g.genus_name AS genus, f.family_name AS family,
       EXISTS (SELECT 1 FROM v_evidence e WHERE e.row_id = t.row_id AND e.incluso = 1) AS is_edible,
       (SELECT COUNT(DISTINCT CASE WHEN e.source LIKE 'Art\_%' ESCAPE '\' THEN 'Articoli WoS' ELSE e.source END)
          FROM v_evidence e WHERE e.row_id = t.row_id AND e.incluso = 1) AS n_fonti_edibilita,
       EXISTS (SELECT 1 FROM iucn_assessment a WHERE a.row_id = t.row_id) AS has_iucn,
       EXISTS (SELECT 1 FROM cites c WHERE c.row_id = t.row_id AND c.cites_appendice IS NOT NULL) AS in_cites
FROM taxon t
LEFT JOIN genus g ON g.genus_id = t.genus_id
LEFT JOIN family f ON f.family_id = g.family_id;

-- riepilogo IUCN per registrazione (equivalente al foglio status_IUCN)
CREATE VIEW v_status_iucn AS
SELECT row_id,
       MAX(CASE WHEN scope = 'Europe' THEN category END)        AS status_iucn_europe,
       MAX(CASE WHEN scope = 'Global' THEN category END)        AS status_iucn_global,
       MAX(CASE WHEN scope = 'Mediterranean' THEN category END) AS status_iucn_mediterranean
FROM iucn_assessment GROUP BY row_id;
