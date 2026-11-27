"""Riscontro GBIF della checklist COrALp nelle nove aree ALCOTRA.

Python >=3.10; pandas, requests, openpyxl. Leggere LEGGIMI.md prima dell'uso.
I conteggi sono record indicizzati, non individui o presenze validate.
Le segnalazioni per gli esperti non eliminano automaticamente i taxa.

v2.1: i conteggi per area si leggono dalle facet GADM di due sole query
(ampia e selezionata) invece di 18 query separate: numeri i dentici, circa
7 volte meno chiamate. Corretto il riconoscimento del rango: il "f." degli
autori (L.f., Rchb.f., F.W.Schultz) non viene piu' letto come forma.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import time
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import pandas as pd
import requests

VERSIONE = "2.1.0"
API = "https://api.gbif.org/v1"
# /v1/species/match e /v1/species/{key} usano queste chiavi numeriche.
# Specificarla anche nelle occorrenze evita di mescolare backbone e COL XR.
CHECKLIST_KEY = "d7dddbf4-2cf0-4f39-9b2a-bb099caae36c"
AREE_ALCOTRA = {
    "Torino": ("ITA", 2, "Torino"),
    "Cuneo": ("ITA", 2, "Cuneo"),
    "Imperia": ("ITA", 2, "Imperia"),
    "Valle d'Aosta": ("ITA", 1, "Valle d'Aosta"),
    "Haute-Savoie": ("FRA", 2, "Haute-Savoie"),
    "Savoie": ("FRA", 2, "Savoie"),
    "Hautes-Alpes": ("FRA", 2, "Hautes-Alpes"),
    "Alpes-de-Haute-Provence": ("FRA", 2, "Alpes-de-Haute-Provence"),
    "Alpes-Maritimes": ("FRA", 2, "Alpes-Maritimes"),
}
RANGHI = {"SPECIES", "SUBSPECIES", "VARIETY", "FORM", "SUBVARIETY", "SUBFORM"}
BASI = ["PRESERVED_SPECIMEN", "HUMAN_OBSERVATION"]
FACET_CAMPI = {"basisOfRecord": "BASIS_OF_RECORD", "year": "YEAR",
                "datasetKey": "DATASET_KEY", "issue": "nonTaxonomicIssues",
                "taxonomicIssue": "TAXONOMIC_ISSUE",
                "gadmLevel1Gid": "GADM_LEVEL_1_GID", "gadmLevel2Gid": "GADM_LEVEL_2_GID"}
FACET_GADM = ["gadmLevel1Gid", "gadmLevel2Gid"]


def adesso():
    return datetime.now(timezone.utc).isoformat()


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def testo(value):
    return "" if pd.isna(value) else str(value).strip()


def normalizza_nome(value):
    # Non cancella autori, ranghi o segni di ibridazione.
    return " ".join(unicodedata.normalize("NFC", str(value)).casefold().split())


def normalizza_geo(value):
    value = unicodedata.normalize("NFD", value)
    return "".join(c.lower() for c in value if c.isalnum()
                   and unicodedata.category(c) != "Mn")


def scrivi_json(path, obj):
    path = Path(path)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def salva_csv(righe, path, colonne=None):
    path = Path(path)
    tmp = path.with_suffix(path.suffix + ".tmp")
    # dtype=object evita che celle mancanti trasformino chiavi/conteggi interi in .0.
    pd.DataFrame(righe, columns=colonne, dtype=object).to_csv(tmp, sep=";", index=False,
                                             encoding="utf-8-sig")
    tmp.replace(path)


def secondi_retry(header, fallback):
    if header:
        try:
            return max(0.0, float(header))
        except ValueError:
            try:
                return max(0.0, (parsedate_to_datetime(header)
                                - datetime.now(timezone.utc)).total_seconds())
            except (ValueError, TypeError, OverflowError):
                pass
    return fallback


class ClientGBIF:
    """Cache delle sole risposte valide. Ogni query e data sono documentate.

    La cache appartiene a una singola esecuzione; --riprendi la riutilizza.
    Non rende immutabile l'indice GBIF: per una fotografia citabile serve un
    download GBIF con DOI, come spiegato nella relazione.
    """
    def __init__(self, cartella, pausa=0.5, tentativi=6):
        self.cartella = Path(cartella)
        self.pausa = pausa
        self.tentativi = tentativi
        self.session = requests.Session()
        self.session.headers["User-Agent"] = "COrALp-GBIF-checklist/2.1 (research)"
        self.db = sqlite3.connect(self.cartella / "cache.sqlite")
        self.db.execute("CREATE TABLE IF NOT EXISTS risposte "
                        "(url TEXT PRIMARY KEY, data_utc TEXT, body TEXT)")
        self.db.commit()
        self.ultimo_get = 0.0

    def get(self, path, params=None):
        req = requests.Request("GET", API + path, params=params).prepare()
        url = req.url
        cached = self.db.execute("SELECT data_utc, body FROM risposte WHERE url=?",
                                 (url,)).fetchone()
        if cached:
            body = json.loads(cached[1])
            self.log(url, cached[0], True)
            return body
        for n in range(self.tentativi):
            time.sleep(max(0, self.pausa - (time.monotonic() - self.ultimo_get)))
            try:
                self.ultimo_get = time.monotonic()
                response = self.session.get(url, timeout=(15, 60))
                if response.status_code in {429, 500, 502, 503, 504}:
                    if n == self.tentativi - 1:
                        response.raise_for_status()
                    time.sleep(secondi_retry(response.headers.get("Retry-After"),
                                             min(2 ** (n + 1), 60)))
                    continue
                response.raise_for_status()
                body = response.json()
                if not isinstance(body, dict):
                    raise ValueError("Risposta JSON non costituita da un oggetto")
                # Non salvare risposte strutturalmente invalide nella cache.
                if path == "/occurrence/search":
                    leggi_count(body)
                if path == "/geocode/gadm/search" and not isinstance(body.get("results"), list):
                    raise ValueError("Risposta GADM priva di results")
                if path == "/species/match" and body.get("matchType") not in {
                        "EXACT", "FUZZY", "HIGHERRANK", "NONE"}:
                    raise ValueError("Risposta match priva di un matchType valido")
                when = adesso()
                self.db.execute("INSERT OR REPLACE INTO risposte VALUES (?, ?, ?)",
                                (url, when, json.dumps(body, ensure_ascii=False)))
                self.db.commit()
                self.log(url, when, False)
                return body
            except (requests.Timeout, requests.ConnectionError):
                if n == self.tentativi - 1:
                    raise
                time.sleep(min(2 ** (n + 1), 60))
        raise RuntimeError("Nessuna risposta dopo i tentativi previsti")

    def log(self, url, when, cached):
        with (self.cartella / "query.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps({"url": url, "risposta_utc": when,
                                "riuso_cache": cached, "accesso_utc": adesso()}) + "\n")

    def close(self):
        self.db.close()
        self.session.close()


def colonna_nome(df, richiesta=None):
    nomi = {str(c).strip().lower(): c for c in df.columns}
    if richiesta:
        if richiesta not in df.columns:
            raise ValueError(f"Colonna {richiesta!r} non trovata: {list(df.columns)}")
        return richiesta
    if "parsed_name" in nomi:
        return nomi["parsed_name"]
    possibili = [c for c in df.columns if "specie" in str(c).lower()]
    if len(possibili) == 1:
        return possibili[0]
    raise ValueError("Specificare --colonna o usare una colonna parsed_name")


def carica_input(path, foglio=None, colonna=None):
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"Input non trovato: {path.resolve()}")
    if path.suffix.lower() in {".xlsx", ".xls"}:
        with pd.ExcelFile(path) as excel:
            selezionati = []
            for nome in ([foglio] if foglio is not None else excel.sheet_names):
                df = pd.read_excel(excel, sheet_name=nome, dtype=object,
                                   keep_default_na=False)
                df.columns = [str(c).strip() for c in df.columns]
                try:
                    col = colonna_nome(df, colonna)
                except ValueError:
                    if foglio is not None:
                        raise
                    continue
                selezionati.append((df, col, str(nome)))
            if len(selezionati) != 1:
                raise ValueError("Foglio non univoco: specificare --foglio e --colonna. "
                                 f"Fogli compatibili: {[s[2] for s in selezionati]}")
            return selezionati[0]
    if path.suffix.lower() != ".csv":
        raise ValueError("Usare .xlsx o .csv (.xls richiede anche xlrd)")
    compatibili = []
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            raw = path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
        import io
        for sep in (";", ",", "\t"):
            try:
                df = pd.read_csv(io.StringIO(raw), sep=sep, dtype=object,
                                 keep_default_na=False)
                df.columns = [str(c).strip() for c in df.columns]
                col = colonna_nome(df, colonna)
                compatibili.append((len(df.columns), df, col))
            except (ValueError, pd.errors.ParserError):
                continue
        if compatibili:
            _, df, col = max(compatibili, key=lambda x: x[0])
            return df, col, "CSV"
    raise ValueError("CSV non leggibile o colonna dei nomi non riconoscibile")


def risolvi_codici_gid(client):
    """Usa l'indice amministrativo di GBIF: nomi, paese, rango e dettaglio.

    Non scarica separatamente confini di una possibile versione diversa.
    I GID restituiti sono poi registrati in aree.json.
    """
    gids = {}
    for area, (iso, livello, nome) in AREE_ALCOTRA.items():
        trovati, offset = {}, 0
        while True:
            body = client.get("/geocode/gadm/search", {"q": nome, "limit": 100,
                                                     "offset": offset})
            records = body.get("results", [])
            if not isinstance(records, list):
                raise ValueError(f"Risposta GADM non valida per {area}")
            for item in records:
                if (str(item.get("id", "")).startswith(iso + ".")
                    and item.get("gadmLevel") == livello
                    and normalizza_geo(item.get("name", "")) == normalizza_geo(nome)):
                    trovati[item["id"]] = item
            if body.get("endOfRecords") is True:
                break
            if not records:
                raise ValueError(f"Paginazione GADM incompleta per {area}")
            offset += len(records)
            if offset >= 10000:
                raise ValueError(f"Troppi risultati GADM per {area}")
        if len(trovati) != 1:
            raise ValueError(f"GADM: {area}, atteso un risultato, trovati {len(trovati)}")
        gid = next(iter(trovati))
        dettaglio = client.get("/geocode/gadm/" + gid)
        # Il dettaglio dell'API usa gid/name, la ricerca id/name.
        returned_id = dettaglio.get("gid", dettaglio.get("id"))
        returned_name = dettaglio.get("name")
        if returned_id != gid or normalizza_geo(returned_name or "") != normalizza_geo(nome):
            raise ValueError(f"Dettaglio GADM incoerente per {area}: {dettaglio}")
        gids[area] = gid
        print(f"  {area}: {gid}", flush=True)
    if len(set(gids.values())) != len(gids):
        raise ValueError("Due aree risolte nello stesso GID")
    return gids


def rango_esplicito(nome):
    # Sigla isolata, minuscola e seguita da un epiteto minuscolo (non "ex"):
    # esclude autori come "L.f.", "Haller f. ex", "F.W.Schultz".
    for sigla, rank in [(r"subsp\.|ssp\.", "SUBSPECIES"),
                        (r"subvar\.", "SUBVARIETY"), (r"var\.", "VARIETY"),
                        (r"subf\.", "SUBFORM"), (r"f\.", "FORM")]:
        if re.search(rf"(?<!\S)(?:{sigla})\s+(?!ex\b)[a-z×]", nome):
            return rank
    return None


def match_specie_gbif(client, nome):
    data = client.get("/species/match", {"name": nome, "kingdom": "Plantae",
                                         "strict": "true", "verbose": "true"})
    result = {"v2_nome_query": nome, "v2_usage_key": data.get("usageKey", ""),
              "v2_nome_matched": data.get("scientificName", ""),
              "v2_match_type": data.get("matchType", "NONE"),
              "v2_confidence": data.get("confidence", ""),
              "v2_status_nome": data.get("status", ""),
              "v2_rank_matched": data.get("rank", ""),
              "v2_taxon_key_query": "", "v2_nome_accettato": "",
              "v2_canonical_accettato": "", "v2_rank_accettato": ""}
    flags = []
    if not data.get("usageKey") or data.get("matchType") != "EXACT":
        return result, ["MATCH_NON_ESATTO"], False
    if data.get("kingdom") != "Plantae" or data.get("rank") not in RANGHI:
        return result, ["REGNO_O_RANGO_NON_AMMESSO"], False
    rank_input = rango_esplicito(nome)
    if rank_input and rank_input != data.get("rank"):
        return result, ["RANGO_INPUT_NON_COINCIDENTE"], False
    status = data.get("status", "")
    synonym = "SYNONYM" in status
    if not synonym and status != "ACCEPTED":
        return result, ["STATUS_TASSONOMICO_DA_RIVEDERE"], False
    if synonym:
        key = data.get("acceptedUsageKey")
        if not key:
            return result, ["SINONIMO_SENZA_CHIAVE_ACCETTATA"], False
        accepted = client.get(f"/species/{key}")
        flags.append("SINONIMO_GBIF_VERIFICARE_CONCETTO")
    else:
        key, accepted = data["usageKey"], data
    result.update({"v2_nome_accettato": accepted.get("scientificName", ""),
                   "v2_canonical_accettato": accepted.get("canonicalName", ""),
                   "v2_rank_accettato": accepted.get("rank", "")})
    if (accepted.get("rank") != data["rank"] or accepted.get("rank") not in RANGHI
        or accepted.get("status", accepted.get("taxonomicStatus")) != "ACCEPTED"
        or accepted.get("kingdom") != "Plantae"):
        return result, flags + ["CONCETTO_ACCETTATO_NON_COMPATIBILE"], False
    if synonym and accepted.get("key") != key:
        return result, flags + ["CHIAVE_ACCETTATA_INCOERENTE"], False
    if data.get("confidence") != 100:
        flags.append("CONFIDENCE_INFERIORE_A_100")
    result["v2_taxon_key_query"] = key
    result["v2_ambito_conteggio"] = (
        "SPECIE_INCLUSI_TAXA_SUBORDINATI" if accepted["rank"] == "SPECIES"
        else "TAXON_INCLUSI_SUBORDINATI")
    return result, flags, True


def leggi_count(body):
    count = body.get("count")
    if isinstance(count, bool) or not isinstance(count, int) or count < 0:
        raise ValueError(f"Count mancante o non valido: {count!r}")
    return count


def parametri_base(key, gids):
    return {"taxonKey": key, "checklistKey": CHECKLIST_KEY,
            "gadmGid": list(gids), "hasCoordinate": "true",
            "hasGeospatialIssue": "false", "occurrenceStatus": "PRESENT", "limit": 0}


def seleziona(base, incertezza=None, solo_immagini=False):
    params = dict(base, basisOfRecord=BASI)
    if incertezza is not None:
        # La query esclude necessariamente i valori mancanti: non sono zero.
        params["coordinateUncertaintyInMeters"] = f"0,{incertezza:g}"
    if solo_immagini:
        params["mediaType"] = "StillImage"
    return params


def estrai_facet(body, campo):
    nome = FACET_CAMPI[campo]
    aliases = {nome, "ISSUE"} if campo == "issue" else {nome}
    facets = [x for x in body.get("facets", []) if x.get("field") in aliases]
    if len(facets) != 1:
        raise ValueError(f"Facet {nome} mancante o non univoca")
    values = facets[0].get("counts")
    if not isinstance(values, list):
        raise ValueError(f"Facet {nome} priva di counts")
    output = {}
    for item in values:
        n = item.get("count")
        if isinstance(n, bool) or not isinstance(n, int) or n < 0:
            raise ValueError(f"Conteggio facet non valido: {item}")
        name = str(item["name"])
        if name in output:
            raise ValueError(f"Categoria facet duplicata: {name}")
        output[name] = n
    return output


def leggi_facets(client, params, primo=None):
    """Completa ciascuna facet se supera la pagina; mai presume 100=totale."""
    campi, size = list(FACET_CAMPI), 1000
    body = primo if primo is not None else client.get(
        "/occurrence/search", dict(params, facet=campi, facetLimit=size))
    totale = leggi_count(body)
    risultato = {}
    for campo in campi:
        values = estrai_facet(body, campo)
        last_size, offset = len(values), len(values)
        while last_size == size:
            next_body = client.get("/occurrence/search", dict(
                params, facet=campo, facetLimit=size, facetOffset=offset))
            if leggi_count(next_body) != totale:
                raise ValueError("Indice cambiato durante la paginazione delle facet")
            batch = estrai_facet(next_body, campo)
            if set(batch) & set(values):
                raise ValueError("Facet duplicate tra pagine: paginazione non affidabile")
            values.update(batch)
            last_size = len(batch)
            offset += last_size
            if offset > 100000:
                raise ValueError("Facet troppo estesa: usare download GBIF")
        risultato[campo] = values
    # Questi campi hanno al massimo un valore per record. issue e' multivalore.
    for campo in ("basisOfRecord", "year", "datasetKey"):
        if sum(risultato[campo].values()) > totale:
            raise ValueError(f"Facet {campo} incoerente col totale")
    if sum(risultato["basisOfRecord"].values()) != totale:
        raise ValueError("Facet basisOfRecord incompleta")
    if sum(risultato["datasetKey"].values()) != totale:
        raise ValueError("Facet datasetKey incompleta")
    return totale, risultato


def flags_evidenza(n, facets, anno, soglia_pochi=5, anni_storici=60,
                   min_dataset=None):
    if n == 0:
        return ["NESSUN_RECORD_SELEZIONATO"]
    flags = []
    if n <= soglia_pochi:
        flags.append("POCHI_RECORD")
    if facets["basisOfRecord"].get("HUMAN_OBSERVATION", 0) == n:
        flags.append("SOLO_OSSERVAZIONI_UMANE")
    years = {int(y): v for y, v in facets["year"].items()}
    validi = [y for y in years if y <= anno]
    mancanti = n - sum(years.values())
    if any(y > anno for y in years):
        flags.append("ANNO_FUTURO")
    if mancanti > 0:
        flags.append("ANNO_MANCANTE")
    if not validi:
        flags.append("NESSUN_ANNO_VALIDO")
    elif max(validi) < anno - anni_storici:
        # Riguarda l'anno dell'evento, non la data di pubblicazione del record.
        flags.append("NESSUN_EVENTO_RECENTE_DATATO")
    if min_dataset is not None and len(facets["datasetKey"]) < min_dataset:
        flags.append("POCHI_DATASET")
    issues = facets["taxonomicIssue"]
    if any(issues.get(x, 0) for x in (
        "TAXON_MATCH_FUZZY", "TAXON_MATCH_HIGHERRANK", "TAXON_MATCH_AGGREGATE",
        "SCIENTIFIC_NAME_AND_ID_INCONSISTENT", "TAXON_MATCH_NAME_AND_ID_AMBIGUOUS")):
        flags.append("ISSUE_TASSONOMICHE_NEI_RECORD")
    return flags


def conteggi_per_area(facets, gids, totale):
    """Conteggio di ogni area dalla facet GADM del suo livello (1 o 2)."""
    out = {area: facets[f"gadmLevel{AREE_ALCOTRA[area][1]}Gid"].get(gid, 0)
           for area, gid in gids.items()}
    # Le aree non si sovrappongono: ogni record dell'unione cade in una sola area.
    if sum(out.values()) != totale:
        raise ValueError(f"Somma aree {sum(out.values())} diversa dal totale {totale}")
    return out


def analizza_taxon(client, key, gids, args, anno):
    result, errori, per_area = {}, [], {}
    base = parametri_base(key, gids.values())
    sel = seleziona(base, args.incertezza_max, args.solo_immagini)
    try:
        body = client.get("/occurrence/search", dict(base, facet=FACET_GADM, facetLimit=1000))
        gadm = {c: estrai_facet(body, c) for c in FACET_GADM}
        if any(len(v) >= 1000 for v in gadm.values()):
            raise ValueError("Facet GADM troppo estesa")
        per_area["ampio"] = conteggi_per_area(gadm, gids, leggi_count(body))
    except (requests.RequestException, ValueError, KeyError) as exc:
        errori.append(f"ampio: {exc}")
    facets, flags, n = {}, [], None
    try:
        n, facets = leggi_facets(client, sel)
        per_area["selezionato"] = conteggi_per_area(facets, gids, n)
    except (requests.RequestException, ValueError, KeyError) as exc:
        errori.append(f"selezionato/facet: {exc}")
        n = None
    # Stesse colonne, nello stesso ordine, della v2.0.
    for area in gids:
        for tipo in ("ampio", "selezionato"):
            ok = tipo in per_area
            result[f"v2_n_{tipo}_{area}"] = per_area[tipo][area] if ok else ""
            result[f"v2_stato_{tipo}_{area}"] = "OK" if ok else "ERROR"
    if n is not None:
        years = [int(y) for y in facets["year"] if int(y) <= anno]
        result.update({"v2_n_selezionato_unione": n,
                       "v2_riscontro": "RECORD_TROVATI" if n else "NESSUN_RECORD",
                       "v2_n_erbario": facets["basisOfRecord"].get("PRESERVED_SPECIMEN", 0),
                       "v2_n_osservazioni_umane": facets["basisOfRecord"].get("HUMAN_OBSERVATION", 0),
                       "v2_n_dataset": len(facets["datasetKey"]),
                       "v2_ultimo_anno_evento_valido": max(years) if years else "",
                       "v2_n_anno_mancante": n - sum(facets["year"].values()),
                       "v2_dataset_keys": " | ".join(sorted(facets["datasetKey"])),
                       "v2_issue_conteggi": json.dumps(facets["issue"], sort_keys=True),
                       "v2_issue_tassonomiche_conteggi": json.dumps(facets["taxonomicIssue"], sort_keys=True)})
        flags = flags_evidenza(n, facets, anno, args.soglia_pochi, args.anni_storici,
                              args.min_dataset)
    else:
        result["v2_riscontro"] = "ERROR"
    result["v2_query_status"] = "ERROR_PARZIALE" if errori else "OK"
    result["v2_errori"] = " | ".join(errori)
    if errori:
        flags.append("ERRORE_QUERY")
    return result, flags


def aggiungi_flag(row, flag):
    flags = set(filter(None, row.get("v2_flag_revisione", "").split(" | ")))
    flags.add(flag)
    row["v2_flag_revisione"] = " | ".join(sorted(flags))


def annota_collisioni(rows):
    counts = Counter(r.get("v2_taxon_key_query") for r in rows
                     if r.get("v2_taxon_key_query"))
    for row in rows:
        key = row.get("v2_taxon_key_query")
        if key and counts[key] > 1:
            aggiungi_flag(row, "PIU_RIGHE_STESSO_TAXON_GBIF")


def salva_outputs(rows, cartella):
    annota_collisioni(rows)
    salva_csv(rows, cartella / "risultati.csv")
    review = []
    campi_esperto = ["esperto", "data_revisione", "decisione", "fonte_o_record", "note_revisione"]
    vecchie_note = {}
    note_path = cartella / "note_esperti.json"
    if note_path.exists():
        vecchie_note = json.loads(note_path.read_text(encoding="utf-8"))
    review_path = cartella / "revisione_esperti.csv"
    if review_path.exists():
        precedente = pd.read_csv(review_path, sep=";", dtype=str, keep_default_na=False)
        if "v2_riga_input" in precedente:
            vecchie_note.update({str(r["v2_riga_input"]): {c: r.get(c, "") for c in campi_esperto}
                                for r in precedente.to_dict("records")})
    # Conserva anche le note delle righe non ancora rielaborate durante la ripresa.
    scrivi_json(note_path, vecchie_note)
    for row in rows:
        if row.get("v2_flag_revisione"):
            note = dict.fromkeys(campi_esperto, "")
            note.update(vecchie_note.get(str(row["v2_riga_input"]), {}))
            review.append(dict(row, **note))
    columns = list(dict.fromkeys(c for row in rows for c in row)) + campi_esperto
    salva_csv(review, review_path, columns)


def esegui(args):
    path = Path(args.input).resolve()
    df, col, foglio = carica_input(path, args.foglio, args.colonna)
    if df.empty:
        raise ValueError("Input senza righe")
    if any(str(c).startswith("v2_") for c in df.columns):
        raise ValueError("Input con colonne v2_: usare la checklist originale")
    if args.prime is not None:
        df = df.head(args.prime)
    cartella = Path(args.output).resolve() if args.output else (
        Path(__file__).resolve().parent / ("risultati_" +
        datetime.now().strftime("%Y%m%d_%H%M%S")))
    configurazione = {"script_version": VERSIONE, "script_sha256": sha256_file(__file__),
                      "input_sha256": sha256_file(path), "foglio": foglio, "colonna": col,
                      "incertezza_max": args.incertezza_max,
                      "solo_immagini": args.solo_immagini, "soglia_pochi": args.soglia_pochi,
                      "anni_storici": args.anni_storici, "min_dataset": args.min_dataset,
                      "prime": args.prime, "checklistKey": CHECKLIST_KEY,
                      "aree": AREE_ALCOTRA, "basi_selezionate": BASI}
    # JSON round-trip rende le tuple confrontabili con il manifest riaperto.
    configurazione = json.loads(json.dumps(configurazione))
    manifest_path = cartella / "manifest.json"
    if manifest_path.exists():
        if not args.riprendi:
            raise ValueError("Output gia' esistente: usare --riprendi o un'altra cartella")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest["configurazione"] != configurazione:
            raise ValueError("Ripresa rifiutata: input, script o parametri diversi")
        if manifest["stato"] == "COMPLETATO":
            print(f"Esecuzione gia' completata: {cartella}")
            return cartella
    else:
        if cartella.exists() and any(cartella.iterdir()):
            raise ValueError("Cartella non vuota senza manifest: scegliere una nuova cartella")
        cartella.mkdir(parents=True, exist_ok=True)
        manifest = {"inizio_utc": adesso(), "anno_riferimento": datetime.now(timezone.utc).year,
                    "configurazione": configurazione, "stato": "IN_CORSO"}
    manifest["stato"] = "IN_CORSO"
    scrivi_json(manifest_path, manifest)
    client = ClientGBIF(cartella, args.pausa)
    rows = []
    try:
        gids = risolvi_codici_gid(client)
        scrivi_json(cartella / "aree.json", gids)
        for pos, (_, row) in enumerate(df.iterrows(), 1):
            nome = testo(row[col])
            dati = row.to_dict()
            dati["v2_riga_input"] = pos + 1  # riga Excel/CSV, inclusa intestazione
            flags = []
            if not nome:
                dati.update(v2_riscontro="NOME_VUOTO", v2_query_status="NON_ESEGUITA")
                flags.append("NOME_VUOTO")
            else:
                try:
                    matched, flags, ok = match_specie_gbif(client, nome)
                    dati.update(matched)
                    if ok:
                        evidence, altri = analizza_taxon(client, matched["v2_taxon_key_query"],
                                                        gids, args, manifest["anno_riferimento"])
                        dati.update(evidence)
                        flags.extend(altri)
                    else:
                        dati.update(v2_riscontro="MATCH_DA_RIVEDERE",
                                    v2_query_status="NON_ESEGUITA")
                except (requests.RequestException, ValueError, KeyError) as exc:
                    dati.update(v2_riscontro="ERROR", v2_query_status="ERROR",
                                v2_errori=str(exc))
                    flags.append("ERRORE_MATCH")
            dati["v2_flag_revisione"] = " | ".join(sorted(set(flags)))
            rows.append(dati)
            print(f"[{pos}/{len(df)}] {nome[:48]} -> {dati['v2_riscontro']}", flush=True)
            if pos % 20 == 0:
                salva_outputs(rows, cartella)
        salva_outputs(rows, cartella)
        has_errors = any("ERROR" in r.get("v2_query_status", "") for r in rows)
        manifest.update(stato="CON_ERRORI" if has_errors else "COMPLETATO", fine_utc=adesso(),
                        righe=len(rows), righe_revisione=sum(bool(r["v2_flag_revisione"]) for r in rows))
        scrivi_json(manifest_path, manifest)
    except BaseException:
        if rows:
            salva_outputs(rows, cartella)
        manifest.update(stato="INTERROTTO", ultima_interruzione_utc=adesso(),
                        righe_salvate=len(rows))
        scrivi_json(manifest_path, manifest)
        raise
    finally:
        client.close()
    print(f"Esito: {manifest['stato']}. File in {cartella}")
    return cartella


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", default="checklist.xlsx")
    parser.add_argument("--output", help="Cartella risultati; default: nuova cartella datata")
    parser.add_argument("--foglio", help="Nome del foglio Excel")
    parser.add_argument("--colonna", help="Colonna del nome completo; default: parsed_name")
    parser.add_argument("--riprendi", action="store_true", help="Riusa le risposte valide della stessa esecuzione")
    parser.add_argument("--incertezza-max", type=float, help="Metri; esclude anche incertezze mancanti")
    parser.add_argument("--solo-immagini", action="store_true", help="Richiede mediaType=StillImage")
    parser.add_argument("--soglia-pochi", type=int, default=5, help="Flag se record <= soglia, default 5")
    parser.add_argument("--anni-storici", type=int, default=60, help="Flag basato sull'anno dell'evento, default 60")
    parser.add_argument("--min-dataset", type=int, help="Soglia facoltativa per i dataset; non le istituzioni")
    parser.add_argument("--prime", type=int, help="Prova sulle prime N righe")
    parser.add_argument("--pausa", type=float, default=0.5, help="Intervallo minimo tra GET non in cache")
    args = parser.parse_args()
    if (args.pausa < 0 or args.soglia_pochi < 0 or args.anni_storici < 0
        or (args.prime is not None and args.prime < 1)
        or (args.min_dataset is not None and args.min_dataset < 1)
        or (args.incertezza_max is not None and not 0 < args.incertezza_max <= 1000000)):
        parser.error("Parametri numerici fuori intervallo")
    if args.riprendi and not args.output:
        parser.error("--riprendi richiede --output con la cartella da riprendere")
    esegui(args)


if __name__ == "__main__":
    main()
