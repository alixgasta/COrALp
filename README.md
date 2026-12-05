# 🌿 COrALp: Database & Pipeline Computazionale
### di Alasia Maria Gastaudo

**Autore:** Alasia Maria Gastaudo 
**Progetto:** Interreg ALCOTRA COrALp, Università degli Studi di Torino, 2025/2026

Questa suite di script (in **R**, **Python** e **SQL**) accompagna la tesi triennale in Scienze Naturali (Università degli Studi di Torino, A.A. 2025/2026) e serve a costruire il database LatinAlps delle piante alimurgiche dell'area ALCOTRA. Gli script sono le versioni riportate nelle appendici della tesi:

1. **Riconciliazione tassonomica** della checklist su WCVP e WFO (Appendice B.1) e **audit** degli identificativi e della provenienza (Appendice B.2).
2. **Stato di conservazione e tratti ecologici** da IUCN Red List e Species+ (Appendice C.1).
3. **Estrazione di trend di popolazione, limiti altitudinali e timing delle minacce** dalle risposte IUCN salvate in cache (Appendice C.2).
4. **Migrazione in SQLite** del workbook finale, con schema e interrogazioni di esempio (Appendice E).

Lo script per le occorrenze GBIF e quello di normalizzazione restano nel repository ma non sono usati nella tesi (vedi sotto).

---

## Indice

1. [Flusso di lavoro e ordine di esecuzione](#flusso-di-lavoro-e-ordine-di-esecuzione)
2. [Prerequisiti e guida ai token API](#prerequisiti-e-guida-ai-token-api)
3. [Installazione e configurazione](#installazione-e-configurazione)
4. [Struttura dei file nel repository](#struttura-dei-file-nel-repository)
5. [Guida dettagliata agli script](#guida-dettagliata-agli-script)
6. [Note sulla sicurezza e `.gitignore`](#note-sulla-sicurezza-e-gitignore)
7. [Licenza](#licenza)
8. [Come citare](#come-citare)
9. [Autore e contatti](#autore-e-contatti)

---

## Flusso di lavoro e ordine di esecuzione

```text
Checklist floristica grezza (.xlsx)
        │
        ▼
[1] taxonomic_reconciliation_wcvp_wfo.R  → nomi accettati, ID WCVP / WFO / IPNI (priorità WCVP)
        │
        ▼
[2] taxonomic_audit_v6.R                 → verifica di nomi, autori e identificativi; conflitti a revisione manuale
        │
        ▼
[3] conservation_enrichment_complete.py  → categorie IUCN, minacce, usi, habitat, stress, CITES (solo specie)
        │
        ▼
[4] extract_iucn_ecology.py              → trend, quote e timing delle minacce dalla cache SQLite dello script 3
        │
        ▼
    workbook finale (revisione manuale, evidenze di uso alimentare, WCFP)
        │
        ▼
[5] database/build_sqlite.py + sql/      → database SQLite con viste calcolate
```

---

## Prerequisiti e guida ai token API

Per far funzionare gli script di data mining è necessario richiedere due **token API**. Un token è una chiave alfanumerica personale (simile a una password) che consente agli script di identificarsi e di interrogare i server ufficiali di IUCN e Species+.

### 1. IUCN Red List API Token (`IUCN_TOKEN`)

* **A cosa serve:** permette di interrogare l'API v4 della IUCN Red List per estrarre le categorie di rischio (Globale, Europeo, Mediterraneo), gli habitat, le minacce, i fattori di stress e le forme di crescita.
* **Come ottenerlo:**
  1. Registrati o accedi alla pagina [IUCN Red List API](https://api.iucnredlist.org/).
  2. Compila il modulo di richiesta indicando l'uso a fini di ricerca (es. "Research project COrALp").
  3. Una volta approvata la richiesta, riceverai un token (stringa alfanumerica).

### 2. Species+ / UNEP-WCMC API Token (`SPECIES_TOKEN`)

* **A cosa serve:** consente di accedere all'API v1 di Species+ per recuperare le Appendici CITES (I, II, III) e gli allegati del regolamento UE sul commercio di specie selvatiche.
* **Come ottenerlo:**
  1. Registrati sul portale [Species+ API](https://api.speciesplus.net/).
  2. Crea un account sviluppatore gratuito.
  3. Copia il tuo **API Token** personale mostrato nella dashboard del profilo.

> I portali cambiano talvolta indirizzo: se un link non funziona, cerca "IUCN Red List API" o "Species+ API" sul sito ufficiale.

---

## Installazione e configurazione

### A. Ambiente Python

Richiesto: **Python 3.10+**

1. **Clona il repository o scarica i file:**
   ```bash
   git clone https://github.com/alixgasta/COrALp.git
   cd COrALp
   ```

2. **Crea e attiva un ambiente virtuale (consigliato):**
   * **Linux / macOS:**
     ```bash
     python3 -m venv venv
     source venv/bin/activate
     ```
   * **Windows (PowerShell):**
     ```powershell
     python -m venv venv
     .\venv\Scripts\Activate.ps1
     ```

3. **Installa le librerie richieste:**
   ```bash
   pip install pandas requests openpyxl python-dotenv
   ```

4. **Crea il file `.env` per le credenziali:**
   crea un file di testo chiamato esattamente `.env` nella directory principale del progetto e inserisci i tuoi token:
   ```env
   IUCN_TOKEN="inserisci_qui_il_tuo_token_iucn"
   SPECIES_TOKEN="inserisci_qui_il_tuo_token_species_plus"
   ```

### B. Ambiente R

Richiesto: **R (v4.0+)** e **RStudio** (opzionale).

Apri la console R ed esegui:

```r
install.packages(c("dplyr", "stringr", "tibble", "readxl", "openxlsx", "readr", "remotes"))
remotes::install_github("matildabrown/rWCVP")
install.packages("WorldFlora")
```

---

## Struttura dei file nel repository

```text
├── taxonomic_reconciliation_wcvp_wfo.R  # [1] R: riconciliazione iniziale (Appendice B.1)
├── taxonomic_audit_v6.R                 # [2] R: audit degli identificativi (Appendice B.2)
├── conservation_enrichment_complete.py  # [3] Python: IUCN Red List e Species+ (Appendice C.1)
├── extract_iucn_ecology.py              # [4] Python: trend, quote, timing (Appendice C.2)
├── sql/
│   ├── schema.sql                       # schema del database (Appendice E.1)
│   └── query_esempi.sql                 # interrogazioni di esempio (Appendice E.2)
├── database/
│   ├── build_sqlite.py                  # migrazione del workbook in SQLite
│   ├── verifica_sqlite.py               # controlli di integrità del database
│   ├── latinalps_query.py               # interrogazione da terminale o da Python
│   └── er_diagram.py                    # disegno dello schema entità-relazione
├── data/LatinAlps_v9.2_pubblico.sqlite  # database LatinAlps (versione pubblica)
├── analysis/                            # analisi statistiche e figure della tesi
├── results/Analisi_statistiche_v9.2.xlsx# tabelle dei risultati statistici
├── docs/                                # schema ER e figure della tesi
├── gbif_alcotra_occurrences.py          # occorrenze GBIF (non usato nella tesi)
├── matrix_normalization_explode.py      # normalizzazione 1NF (sostituito dallo script 3)
├── .gitignore
├── LICENSE
└── README.md
```

File da creare **in locale** e **non** da versionare:

```text
├── .env                                 # token API
├── wcvp_names.csv                       # backbone WCVP (da scaricare)
└── classification.csv                   # backbone WFO (da scaricare)
```

---

## Guida dettagliata agli script

### 1. `taxonomic_reconciliation_wcvp_wfo.R`

Riconciliazione iniziale della checklist: ogni record è cercato per identificativo e, in sua assenza, per nome, con le funzioni di corrispondenza esatta e approssimata di **rWCVP** e **WorldFlora**. Nel consolidamento il nome accettato è preso da WCVP e, solo in sua assenza, da WFO.

* **Da modificare:** nella sezione `Parametri`, il percorso del file di input (`input_file`), il foglio (`sheet_name`) e i file dei backbone.
* **Esecuzione:** `Rscript taxonomic_reconciliation_wcvp_wfo.R`
* **Output:** file Excel con i fogli `Unique_Taxa`, `Source_Summary` e `FULL_Enriched`.

### 2. `taxonomic_audit_v6.R`

Verifica il risultato della riconciliazione. Confronta nome e autore con i backbone per corrispondenza esatta, controlla gli identificativi e, quando WCVP e WFO indicano nomi accettati incompatibili, non sceglie automaticamente ma lascia il caso alla revisione manuale.

* **Configurazione:** tramite variabili d'ambiente (`TAXON_BASE_DIR`, `TAXON_INPUT`, `TAXON_OUTPUT`, `TAXON_WCVP_RELEASE`, `TAXON_WFO_RELEASE`) oppure modificando i valori all'inizio dello script.
* **Esecuzione:** `Rscript taxonomic_audit_v6.R` (con `TAXON_TEST_ONLY=1` esegue solo i test interni).

### 3. `conservation_enrichment_complete.py`

Interroga le API **IUCN Red List v4** e **Species+ v1** per i soli record al rango di specie con binomio valido.

* **IUCN:** categorie Global, Europe e Mediterranean, forme di crescita, minacce, usi e commercio, habitat, stress.
* **Species+:** Appendici CITES e allegati UE sul commercio.
* **Cache SQLite:** ogni risposta delle API è salvata integralmente in `cache_species_corretto_v3.sqlite`; un'esecuzione interrotta riparte da dove si era fermata.
* **Esecuzione:**
  ```bash
  python conservation_enrichment_complete.py --controllo     # solo controlli, senza chiamate
  python conservation_enrichment_complete.py --limite 5      # prova su 5 nomi
  python conservation_enrichment_complete.py                 # esecuzione completa
  python conservation_enrichment_complete.py --ritenta-errori
  ```
* **Output:** `WCVP_species_corretto.xlsx` e `Database_Normalizzato_Species_Corretto.xlsx` (un foglio per entità, già in prima forma normale).

### 4. `extract_iucn_ecology.py`

Legge le risposte IUCN salvate nella cache dello script 3 ed estrae trend di popolazione, limiti altitudinali inferiore e superiore e timing delle minacce, senza nuove chiamate alle API.

* **Esecuzione:** `python extract_iucn_ecology.py cache_species_corretto_v3.sqlite`
* **Output:** `IUCN_ecologia.xlsx` con i fogli `IUCN_ecologia` e `IUCN_minacce_timing`.

### 5. `database/build_sqlite.py` e `sql/`

Converte il workbook finale in un database SQLite. Le colonne che nel foglio di calcolo erano formule (ad esempio l'inclusione delle evidenze e `is_edible`) non sono copiate ma ricalcolate da viste.

* **Esecuzione:** `python database/build_sqlite.py LatinAlps_SpeciesDB_v9.2.xlsx LatinAlps_v9.2.sqlite`
* `sql/schema.sql` descrive tabelle, chiavi e viste; `sql/query_esempi.sql` contiene interrogazioni di esempio (ad esempio le specie alimurgiche minacciate o in appendice CITES).

### 6. Strumenti per il database (`database/`)

* `verifica_sqlite.py` ripete in SQL i controlli del workbook (conteggi, chiavi esterne, coerenza delle viste): `python database/verifica_sqlite.py LatinAlps_v9.2.sqlite`
* `latinalps_query.py` interroga il database senza scrivere SQL, ad esempio:
  ```bash
  python database/latinalps_query.py riepilogo
  python database/latinalps_query.py cerca "Allium"
  python database/latinalps_query.py edibili --famiglia Lamiaceae --min-fonti 2 --escludi-tossiche
  python database/latinalps_query.py minacciati
  ```
  Si può usare anche da Python: `from latinalps_query import LatinAlpsDB`.
* `er_diagram.py` disegna lo schema entità-relazione (`docs/ER_LatinAlps.svg`).

### 7. Analisi statistiche e figure (`analysis/`)

Riproducono le analisi e le figure della tesi a partire dal database SQLite. Vanno lanciati nella stessa cartella del database, in quest'ordine:

```bash
pip install pandas numpy scipy statsmodels matplotlib seaborn shapely matplotlib-venn
mkdir fig
python load_sql.py LatinAlps_v9.2.sqlite   # carica le tabelle (d.pkl)
python an2.py                              # test chi-quadro, Fisher con correzione BH, residui
python an3.py                              # controlli aggiuntivi
python fig2.py                             # figure dei risultati
python fig1_pipeline.py                    # schema della pipeline
python fig_venn_imbuto.py LatinAlps_v9.2.sqlite  # imbuto della riconciliazione (Figura 2) e diagramma di Venn edible_summary/database (Figura 5)
python fig_mappa.py                        # mappa dei territori ALCOTRA
```

`fig_mappa.py` richiede i confini NUTS 3 e NUTS 0 (Nuts2json, versione 2021, scala 1:3 milioni) salvati come `geo/nuts3.json` e `geo/nuts0.json`. Le figure generate sono in `docs/figure/`, i risultati statistici in `results/Analisi_statistiche_v9.2.xlsx`.

### 8. Il database (`data/LatinAlps_v9.2_pubblico.sqlite`)

È il database LatinAlps v9.2 usato nella tesi: 5.457 registrazioni della checklist ALCOTRA, 7.264 evidenze di uso alimentare da sei fonti, informazioni del World Checklist of Food Plants e registro delle modifiche. Si apre con qualsiasi client SQLite (ad esempio DB Browser for SQLite) oppure con `database/latinalps_query.py`:

```bash
python database/latinalps_query.py --db data/LatinAlps_v9.2_pubblico.sqlite riepilogo
```

**Perché è una versione "pubblica".** I [Terms of Use della IUCN Red List](https://www.iucnredlist.org/terms/terms-of-use) vietano di ridistribuire i dati della Red List senza autorizzazione scritta (sez. 4), ma non pongono limiti all'uso delle categorie associate a ciascun taxon (sez. 3). Per questo il database contiene le categorie IUCN (Global, Europe, Mediterranean), con anno, identificativi e link alle valutazioni, ma non criteri, minacce, habitat, usi e commercio, stress, forme di crescita, trend e quote. Per lo stesso motivo la tabella `cites` è vuota: i [Terms of Use di Species+](https://speciesplus.net/terms-of-use) (clausola 3) vietano di ridistribuire i dati, anche in parte. Le appendici CITES restano consultabili su [speciesplus.net](https://speciesplus.net) e su cites.org. Queste tabelle si rigenerano con i propri token IUCN e Species+ eseguendo `conservation_enrichment_complete.py` ed `extract_iucn_ecology.py`. Gli script di analisi in `analysis/` richiedono il database completo.

Chi usa i dati deve citare le fonti originali (IUCN Red List, Species+/CITES, WCVP, WFO, World Checklist of Food Plants, AlimurgITA e gli articoli delle evidenze), come indicato nella tesi.

### Script non usati nella tesi

* `gbif_alcotra_occurrences.py` conta le occorrenze GBIF nei territori ALCOTRA; è mantenuto per sviluppi successivi.
* `matrix_normalization_explode.py` normalizzava l'output della versione precedente dello script 3; la versione attuale produce già le tabelle normalizzate.

---

## Note sulla sicurezza e `.gitignore`

Per evitare di caricare accidentalmente dati personali, token riservati o file pesanti su GitHub, assicurati che nella radice del progetto sia presente un file `.gitignore` con questo contenuto:

```gitignore
# Variabili d'ambiente e credenziali (MAI caricare i token)
.env

# Database di cache locale e log
*.db
*.log

# File di dati pesanti / Excel di output / cache
*.sqlite
*.xlsx
*.xls
*.csv
wcvp_backbone_csv.csv
wfo_backbone_csv.csv

# Eccezione: eventuale dataset dimostrativo di piccole dimensioni
!esempio_input.xlsx

# Ambienti virtuali Python
venv/
.venv/
__pycache__/
```

Se un token è stato caricato per errore, **revocalo e generane uno nuovo**: cancellare il file dal repository non basta, perché resta nella cronologia di Git.

---

## Licenza

Il codice è distribuito con licenza **MIT**. Vedi il file [`LICENSE`](LICENSE) per il testo completo.

I dati ottenuti tramite API e backbone esterni (IUCN, Species+, GBIF, WCVP, WFO, IPNI) restano soggetti alle condizioni d'uso dei rispettivi fornitori.

---

## Come citare

Se usi questa pipeline in un lavoro di ricerca, puoi citarla così:

> Gastaudo, A. M. (2026). *COrALp: Database & Pipeline Computazionale* (Progetto Interreg ALCOTRA COrALp, Università degli Studi di Torino). GitHub. https://github.com/alixgasta/COrALp


---

## Autore e contatti

**Alasia Maria Gastaudo**
Università degli Studi di Torino · Progetto Interreg ALCOTRA COrALp

* GitHub: [github.com/alixgasta](https://github.com/alixgasta)
* LinkedIn: [linkedin.com/in/alasia-maria-gastaudo-343419287](https://www.linkedin.com/in/alasia-maria-gastaudo-343419287)
* Email: alasia.gastaudo@edu.unito.it
